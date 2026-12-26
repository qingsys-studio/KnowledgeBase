"""SearchProvider 协议与默认 TF-IDF 实现。"""

from __future__ import annotations

import hashlib
import math
import pickle
import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol

from kb.config import NATURES, cache_dir, load_settings, vault_cache_dir
from kb.workspace import iter_files, relative_posix

_TOKEN = re.compile(r"[\w\u4e00-\u9fff]+", re.UNICODE)
SKIP_NAMES = frozenset({"README.md", "PROFILE.md", "INDEX.md"})
SKIP_PREFIXES = ("99-archive/", "00-clip-buffer/")


@dataclass(frozen=True)
class SearchHit:
    path: str
    score: float
    snippet: str
    partition: str


class SearchProvider(Protocol):
    def search(self, root: Path, query: str, limit: int = 8) -> list[SearchHit]: ...


def _tokens(text: str) -> list[str]:
    return [token.lower() for token in _TOKEN.findall(text)]


def _skip(relative: str) -> bool:
    name = relative.rsplit("/", 1)[-1]
    if name in SKIP_NAMES:
        return True
    return any(relative == prefix.rstrip("/") or relative.startswith(prefix) for prefix in SKIP_PREFIXES)


def _partition_rank(path: str) -> int:
    top = path.split("/", 1)[0]
    if top in NATURES:
        return NATURES.index(top)
    return len(NATURES) + 1


def _snippet(text: str, query: str, width: int = 160) -> str:
    compact = re.sub(r"\s+", " ", text).strip()
    lowered = compact.lower()
    needle = query.lower().strip()
    index = lowered.find(needle) if needle else -1
    if index < 0:
        return compact[:width]
    start = max(0, index - 40)
    return compact[start : start + width]


@dataclass
class _Corpus:
    documents: list[tuple[str, str, Counter[str]]]
    df: Counter[str]
    stamp: str


class TfidfSearchProvider:
    def search(self, root: Path, query: str, limit: int = 8) -> list[SearchHit]:
        query_tokens = _tokens(query)
        if not query_tokens:
            return []
        corpus = _load_corpus(root)
        if not corpus.documents:
            return []
        query_tf = Counter(query_tokens)
        total_docs = len(corpus.documents)
        scores: list[SearchHit] = []
        for path, text, tf in corpus.documents:
            score = 0.0
            for token, qtf in query_tf.items():
                df = corpus.df.get(token, 0)
                if df == 0:
                    continue
                idf = math.log((1 + total_docs) / (1 + df)) + 1.0
                score += (tf.get(token, 0) / max(sum(tf.values()), 1)) * idf * qtf
            if score <= 0:
                continue
            scores.append(SearchHit(path, score, _snippet(text, query), path.split("/", 1)[0]))
        scores.sort(key=lambda hit: (_partition_rank(hit.path), -hit.score, hit.path))
        return scores[: max(1, min(limit, 20))]


def _stamp(root: Path) -> str:
    parts: list[str] = []
    for path in iter_files(root):
        if path.suffix.lower() not in {".md", ".txt"}:
            continue
        relative = relative_posix(root, path)
        if _skip(relative):
            continue
        stat = path.stat()
        parts.append(f"{relative}:{stat.st_mtime_ns}:{stat.st_size}")
    digest = hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()
    return digest


def _build_corpus(root: Path) -> _Corpus:
    documents: list[tuple[str, str, Counter[str]]] = []
    df: Counter[str] = Counter()
    for path in iter_files(root):
        if path.suffix.lower() not in {".md", ".txt"}:
            continue
        relative = relative_posix(root, path)
        if _skip(relative):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        tf = Counter(_tokens(text))
        documents.append((relative, text, tf))
        df.update(set(tf))
    return _Corpus(documents, df, _stamp(root))


def _cache_file(root: Path) -> Path:
    settings = load_settings()
    directory = vault_cache_dir(root) if settings.vaults else cache_dir()
    directory.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(str(root.resolve()).encode("utf-8")).hexdigest()[:16]
    return directory / f"tfidf-{digest}.pkl"


def _load_corpus(root: Path) -> _Corpus:
    stamp = _stamp(root)
    cache = _cache_file(root)
    if cache.exists():
        try:
            payload = pickle.loads(cache.read_bytes())
            if isinstance(payload, _Corpus) and payload.stamp == stamp:
                return payload
        except Exception:
            pass
    corpus = _build_corpus(root)
    try:
        cache.write_bytes(pickle.dumps(corpus))
    except OSError:
        pass
    return corpus
