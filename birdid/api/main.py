"""FastAPI application exposing the bird identification engine over HTTP.

Web and WeChat mini-program clients share this single service.
"""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .. import __version__
from ..dialogue import Engine, State, Reranker
from ..extraction import rules
from ..extraction.llm_extractor import LLMExtractor
from ..knowledge import load_species
from ..limits import WindowLimit
from ..llm import DeepSeekClient
from ..llm.client import load_env
from .schemas import (
    CandidateOut,
    ChatRequest,
    ChatResponse,
    GuideEntry,
    GuideFeatures,
    HealthResponse,
    SessionDetail,
    SessionResponse,
)
from .store import SessionStore

# Load .env before reading local limits. One budget covers both model stages.
load_env()
SPECIES = load_species()
NEW_LIMIT = WindowLimit(int(os.getenv("BIRDID_NEW_PER_MIN", "12")))
IP_LIMIT = WindowLimit(int(os.getenv("BIRDID_CHAT_PER_MIN", "60")))
SESSION_LIMIT = WindowLimit(int(os.getenv("BIRDID_SESSION_PER_MIN", "15")))
MODEL_LIMIT = WindowLimit(int(os.getenv("BIRDID_MODEL_PER_MIN", "120")))
_client = DeepSeekClient(budget=MODEL_LIMIT)
_llm = LLMExtractor(_client)
EXTRACTOR = _llm if _llm.available else rules
RERANKER = Reranker(_client)
STORE = SessionStore(os.getenv("BIRDID_DB", "sessions.sqlite3"))


# Guide display only. Keep ranking priors frozen until independent evaluation.
_CAMPUS_COMMON = {"Aix galericulata", "Dendrocopos major", "Poecile palustris"}


# Search variants from the 2026 BirdReport list with identical scientific names.
# Keep reviewed names and identification logic unchanged.
_GUIDE_VARIANTS = {
    "Butastur indicus": "灰脸鵟鹰",
    "Buteo japonicus": "普通鵟",
    "Turdus naumanni": "红尾斑鸫",
}


def _guide_entry(s) -> GuideEntry:
    f = s.features
    aliases = list(s.aliases)
    variant = _GUIDE_VARIANTS.get(s.name_sci)
    if variant and variant != s.name_cn and variant not in aliases:
        aliases.append(variant)
    return GuideEntry(
        aliases=aliases,
        id=s.id,
        name_cn=s.name_cn,
        name_en=s.name_en,
        name_sci=s.name_sci,
        group=s.group,
        nfga=s.nfga,
        iucn=s.iucn,
        residency=s.residency,
        commonness="常见" if s.name_sci in _CAMPUS_COMMON else s.commonness,
        features=GuideFeatures(
            size=f.size,
            colors=f.colors,
            behavior=f.behavior,
            habitat=f.habitat,
            diet=f.diet,
            voice=f.voice,
            marks=f.marks,
        ),
        similar_species=s.similar_species,
    )


def _make_engine(state: State | None = None) -> Engine:
    return Engine(
        SPECIES,
        extractor=EXTRACTOR,
        reranker=RERANKER,
        state=state,
    )


app = FastAPI(title="THUWhatBird API", version=__version__)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[x.strip() for x in os.getenv("BIRDID_ORIGINS", "").split(",") if x.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Retry-After"],
)


def _check_limit(limit, key):
    wait = limit.retry_after(key)
    if wait:
        raise HTTPException(429, "请求过于频繁，请稍后再试", headers={"Retry-After": str(wait)})


@app.post("/session/new", response_model=SessionResponse)
def new_session(request: Request):
    _check_limit(NEW_LIMIT, request.client.host if request.client else "unknown")
    return SessionResponse(session_id=STORE.create())


@app.get("/session/{session_id}", response_model=SessionDetail)
def get_session(session_id: str):
    data = STORE.get(session_id)
    if data is None:
        raise HTTPException(404, "会话不存在或已过期")
    return SessionDetail(
        session_id=session_id,
        turn=data.get("turn", 0),
        history=data.get("history", []),
    )


@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest, request: Request):
    _check_limit(IP_LIMIT, request.client.host if request.client else "unknown")
    data = STORE.get(req.session_id)
    if data is None:
        raise HTTPException(404, "会话不存在或已过期")
    _check_limit(SESSION_LIMIT, req.session_id)
    state = State.from_dict(data)

    engine = _make_engine(state=state)
    resp = engine.respond(req.message)

    engine.state.record_turn(req.message, resp.message)
    if not STORE.set(req.session_id, engine.state.to_dict(), data["revision"]):
        raise HTTPException(409, "会话已更新或过期，请重试")

    candidates = [
        CandidateOut(
            id=c.species.id,
            name_cn=c.species.name_cn,
            name_sci=c.species.name_sci,
            probability=c.probability,
            reasons=c.reasons,
            protected=c.species.protected,
            iucn=c.species.iucn,
        )
        for c in resp.candidates
    ]

    return ChatResponse(
        phase=resp.phase,
        message=resp.message,
        reason=resp.reason,
        candidates=candidates,
        question=resp.question,
        confidence=resp.confidence,
    )


@app.get("/species", response_model=list[GuideEntry])
def list_species():
    return [_guide_entry(s) for s in SPECIES]


@app.get("/health", response_model=HealthResponse)
def health():
    return HealthResponse(
        status="ok",
        llm_available=_llm.available,
        species_count=len(SPECIES),
    )


# Serve the static web frontend at the root (mounted last so API routes win).
_WEB_DIR = Path(__file__).resolve().parents[2] / "web"
if _WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=str(_WEB_DIR), html=True), name="web")
