"""
Searching Max's knowledge (07-rag.md Part 6 + Decision 2):
question -> PRIVACY FILTER FIRST (only places the asker is a member of) -> keyword search (exact words, names,
numbers, file names) + meaning search (embeddings) -> weighted merge -> best pieces.
(The AI re-rank of the best 40 is part of answering: max/agent/tools.py.)

  hits = await search(conn, "memory price rise", user_id, llm=llm, top=8)
  hit = {"piece": {...}, "score": 0.03, "keyword_rank": 1, "meaning_rank": 4}
"""

from __future__ import annotations

import logging
import re

import numpy as np

from max.store import knowledge as kn

log = logging.getLogger("max.knowledge")

POOL = 50              # candidates from each kind of search
RRF_K = 60             # reciprocal rank fusion: the usual constant
KEYWORD_WEIGHT = 1.0
MEANING_WEIGHT = 1.0
STOPWORDS = set("""a an and are as at be by did do does for from had has have how i in is it its me my of on or our
so that the their them there these this to was we were what when where which who whom why will with would you your
about after before can could much many any some all into than then too very just also please tell show""".split())

_query_vectors: dict[tuple[str, str], np.ndarray] = {}  # the same question asked again costs nothing


def fts_query(question: str) -> str:
    """The question as an FTS5 query: its meaningful words, any of them (bm25 ranks pieces with more of them first)."""
    text = re.sub(r"['’]s(?![a-z])", "", kn.plain_numbers(question).lower())  # "Northwind's" -> "northwind"
    words = re.findall(r"[^\W_]+(?:[-.'][^\W_]+)*", text)
    keep = [w for w in dict.fromkeys(words) if w not in STOPWORDS and (len(w) > 1 or w.isdigit())]
    return " OR ".join('"' + w.replace('"', "") + '"' for w in keep)


QUERY_CACHE = 500           # questions whose vectors are remembered


async def _query_vector(llm, question: str) -> np.ndarray:
    key = (llm.embed_model, question)
    if key not in _query_vectors:
        if len(_query_vectors) >= QUERY_CACHE:
            _query_vectors.pop(next(iter(_query_vectors)))  # the oldest goes
        _query_vectors[key] = np.asarray((await llm.embed([question], kind="embed", query=True))[0], dtype=np.float32)
    return _query_vectors[key]


async def meaning_search(conn, question: str, places: set[str], llm, limit: int,
                         min_similarity: float = 0.0, hide: set[int] = frozenset()) -> list[tuple[int, float]]:
    ids, mat = kn.vectors(conn, llm.embed_model, places, hide)
    if not ids:
        return []
    q = await _query_vector(llm, question)
    sims = (mat @ q) / (np.linalg.norm(mat, axis=1) * np.linalg.norm(q) + 1e-9)
    best = np.argsort(-sims)[:limit]
    return [(ids[i], float(sims[i])) for i in best if sims[i] >= min_similarity]  # too weak = not related


async def search(conn, question: str, user_id: str | None = None, *, places: set[str] | None = None,
                 audience=None, llm=None, top: int = 8, min_similarity: float = 0.0) -> list[dict]:
    """`places`: only these places (the answer's audience, set by code); else the places `user_id` may see.
    `audience` (else `user_id`): who will see the result: pieces from before one of them joined a place without its
    history are left out (Step 11)."""
    if places is None:
        places = kn.visible_places(conn, user_id) if user_id else set()   # privacy first: nothing else is looked at
        audience = audience if audience is not None else ({user_id} if user_id else None)
    if not places or not question.strip():
        return []
    hide = kn.pieces_before(conn, kn.history_cutoffs(conn, places, audience)) if audience else set()
    keyword = kn.keyword_search(conn, fts_query(question), places, POOL, hide)
    meaning = []
    if llm is not None and llm.embed_model:
        try:
            meaning = await meaning_search(conn, question, places, llm, POOL, min_similarity, hide)
        except Exception as e:  # e.g. the AI budget is used up or the provider is down: keywords still work
            log.warning("meaning search unavailable, keywords only: %s", e)
    scores: dict[int, float] = {}
    ranks: dict[int, dict] = {}
    for weight, name, results in ((KEYWORD_WEIGHT, "keyword_rank", keyword), (MEANING_WEIGHT, "meaning_rank", meaning)):
        for rank, (pid, _) in enumerate(results, start=1):
            scores[pid] = scores.get(pid, 0.0) + weight / (RRF_K + rank)
            ranks.setdefault(pid, {})[name] = rank
    best = sorted(scores, key=lambda pid: -scores[pid])[:top]
    return [{"piece": p, "score": round(scores[p["id"]], 5), **ranks[p["id"]]} for p in kn.get_pieces(conn, best)]
