"""FastAPI application exposing the bird identification engine over HTTP.

Web and WeChat mini-program clients share this single service.
"""
from __future__ import annotations

import os
from pathlib import Path
from copy import deepcopy

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool
from .. import annual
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
from ..domain import fieldmarks
from ..dialogue.evidence import NAMES as PART_NAMES, explain, chinese, ACTIVITY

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


REPORT_LIMIT = WindowLimit(12)
REPORT_NAMES = annual.catalog([_guide_entry(b) for b in SPECIES])


@app.post("/annual/import")
async def annual_import(request: Request):
    from fastapi.responses import JSONResponse

    _check_limit(REPORT_LIMIT, request.client.host if request.client else "unknown")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > annual.MAX_BYTES:
            raise HTTPException(413, "文件不能超过 5 MB。")
        data.extend(chunk)
    try:
        result = await run_in_threadpool(annual.analyze, bytes(data), REPORT_NAMES)
    except (UnicodeError, ValueError) as exc:
        if type(exc) is ValueError and str(exc).startswith(("工作表", "最多", "前 10", "暂不")):
            raise HTTPException(422, str(exc)) from None
        raise HTTPException(422, "无法解析文件，请检查日期、编码或另存为 CSV。") from None
    except Exception:
        raise HTTPException(422, "文件损坏或格式不支持，请使用未加密的 XLS 或 CSV。") from None
    return JSONResponse(result, headers={"Cache-Control": "no-store"})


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
        revision=data["revision"],
        can_undo=bool(data.get("undo")),
        latest=data.get("latest"),
        turn=data.get("turn", 0),
        history=data.get("history", []),
    )


def _checked(sid, revision):
    data = STORE.get(sid)
    if data is None:
        raise HTTPException(404, "会话已过期或被清除")
    if revision is not None and revision != data["revision"]:
        raise HTTPException(409, "会话已更新，请同步")
    return data


@app.delete("/session/{session_id}")
def clear(session_id: str, revision: int):
    _checked(session_id, revision)
    if not STORE.delete(session_id, revision):
        raise HTTPException(409, "会话已更新，请同步")
    return {"cleared": True}


@app.post("/session/{session_id}/undo", response_model=SessionDetail)
def undo(session_id: str, revision: int):
    data = _checked(session_id, revision)
    stack = data.get("undo", [])
    if not stack:
        raise HTTPException(400, "没有可回退的记录")
    previous = stack.pop()
    previous["history"] = data["history"][:-1]
    previous["undo"] = stack
    if previous.get("latest"):
        previous["latest"]["revision"] = revision + 1
    if not STORE.set(session_id, previous, revision):
        raise HTTPException(409, "会话已更新，请同步")
    return get_session(session_id)


def _choices(resp):
    if not resp.question:
        return []
    if resp.question_dim == "size":
        options = ["比麻雀还小", "麻雀大小", "鸽子大小", "乌鸦大小"]
    elif resp.question_dim.startswith("part:"):
        options = ["黑色", "白色", "灰色", "黄色", "红色", "褐色"]
    else:
        options = resp.question.split("（")[-1].rstrip("）").split(" / ")
    return ["没看清"] + list(dict.fromkeys(x for x in options if x != "没看清"))


def _observations(state):
    for key, value in state.observed.items():
        if isinstance(value, dict):
            for part, color in value.items():
                yield f"{key}:{part}", PART_NAMES.get(part, "局部") + str(color)
        elif isinstance(value, list):
            for i, item in enumerate(value):
                labels = ACTIVITY
                yield f"{key}:{i}", labels.get(item, str(item)) if key == "behavior" else ("未见" if key == "denied" else "") + chinese(item)
        else:
            yield key, "体型偏小" if key == "size" and value == "偏小" else str(value)
    for i, place in enumerate(state.places):
        yield f"places:{i}", place


def _remove(state, token):
    labels = dict(_observations(state))
    if token not in labels:
        raise HTTPException(400, "这条观察已不存在")
    key, _, index = token.partition(":")
    if key == "places":
        state.places.pop(int(index))
    else:
        value = state.observed[key]
        if isinstance(value, list):
            removed = value.pop(int(index))
            if key == "cues":
                fieldmarks.remove_related_marks(state.observed, [removed])
        elif isinstance(value, dict):
            value.pop(index)
        if not index or not value:
            del state.observed[key]
        state.asked.discard(key)
    state.context_start = len(state.history) + 1
    return "移除观察：" + labels[token]


@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest, request: Request):
    _check_limit(IP_LIMIT, request.client.host if request.client else "unknown")
    data = _checked(req.session_id, req.revision)
    _check_limit(SESSION_LIMIT, req.session_id)
    stack = data.pop("undo", [])
    snapshot = deepcopy({k: v for k, v in data.items() if k not in ("history", "revision")})
    state = State.from_dict(data)
    engine = _make_engine(state=state)
    if req.remove is not None:
        if req.revision is None:
            raise HTTPException(400, "请提供会话版本")
        message = _remove(state, req.remove)
        state.preference = {}
        resp = engine.respond("")
    else:
        message = req.message
        resp = engine.respond(message)
    engine.state.record_turn(message, resp.message)
    candidates = [
        CandidateOut(
            id=c.species.id,
            name_cn=c.species.name_cn,
            name_sci=c.species.name_sci,
            probability=c.probability,
            reasons=c.reasons,
            evidence=explain(c.species.features, engine.state.observed, c.species),
            protected=c.species.protected,
            iucn=c.species.iucn,
        )
        for c in resp.candidates
    ]

    result = ChatResponse(
        revision=data["revision"] + 1,
        choices=_choices(resp),
        tips=resp.tips,
        observations=dict(_observations(engine.state)),
        phase=resp.phase,
        message=resp.message,
        reason=resp.reason,
        candidates=candidates,
        question=resp.question,
        confidence=resp.confidence,
    )
    updated = engine.state.to_dict()
    updated.update(latest=result.model_dump(), undo=stack[-19:] + [snapshot])
    if not STORE.set(req.session_id, updated, data["revision"]):
        raise HTTPException(409, "会话已更新或过期，请同步")
    return result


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
