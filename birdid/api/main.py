"""FastAPI application exposing the bird identification engine over HTTP.

Web and WeChat mini-program clients share this single service.
"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from ..dialogue import Engine, State, Reranker
from ..extraction import rules
from ..extraction.llm_extractor import LLMExtractor
from ..knowledge import load_species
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

# Shared, process-wide resources (loaded once).
SPECIES = load_species()
_llm = LLMExtractor()
EXTRACTOR = _llm if _llm.available else rules
RERANKER = Reranker()
STORE = SessionStore()


def _guide_entry(s) -> GuideEntry:
    f = s.features
    return GuideEntry(
        id=s.id,
        name_cn=s.name_cn,
        name_en=s.name_en,
        name_sci=s.name_sci,
        group=s.group,
        nfga=s.nfga,
        iucn=s.iucn,
        residency=s.residency,
        commonness=s.commonness,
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


app = FastAPI(title="THUWhatBird API", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.post("/session/new", response_model=SessionResponse)
def new_session():
    return SessionResponse(session_id=STORE.create())


@app.get("/session/{session_id}", response_model=SessionDetail)
def get_session(session_id: str):
    data = STORE.get(session_id)
    if data is None:
        data = STORE.get(STORE.create())
    return SessionDetail(
        session_id=session_id,
        turn=data.get("turn", 0),
        history=data.get("history", []),
    )


@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    data = STORE.get(req.session_id)
    state = State.from_dict(data) if data is not None else State()

    engine = _make_engine(state=state)
    resp = engine.respond(req.message)

    assistant = resp.question or ("识别结果" if resp.phase == "result" else "")
    engine.state.record_turn(req.message, assistant)
    STORE.set(req.session_id, engine.state.to_dict())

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
