"""Text -> vector. Three interchangeable embedders behind one interface.

  gemini  : Gemini embedding API. Best quality; costs API calls (cached on disk).
  local   : sentence-transformers model run on your laptop. Free and offline.
  lexical : hashed word counts, no model. A keyword-matching baseline for the ablation
            ("does semantic retrieval beat keyword matching?") and for fast tests.

Every embedder returns L2-normalised float32 rows, so a dot product is cosine similarity.
"""
from __future__ import annotations

import hashlib
import sqlite3
import time
from pathlib import Path
from typing import Protocol

import numpy as np


class Embedder(Protocol):
    name: str

    def embed_documents(self, texts: list[str]) -> np.ndarray: ...

    def embed_queries(self, texts: list[str]) -> np.ndarray: ...


def _normalise(matrix: np.ndarray) -> np.ndarray:
    matrix = np.asarray(matrix, dtype=np.float32)
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return matrix / norms


class LexicalEmbedder:
    """Keyword baseline: hashed unigram+bigram counts. Stateless, so it works with a saved index."""

    def __init__(self, n_features: int = 2**13):
        from sklearn.feature_extraction.text import HashingVectorizer

        self.name = f"lexical-{n_features}"
        self._vectorizer = HashingVectorizer(
            n_features=n_features, ngram_range=(1, 2), stop_words="english", alternate_sign=False, norm=None
        )

    def _embed(self, texts: list[str]) -> np.ndarray:
        counts = self._vectorizer.transform(texts)
        counts.data = 1.0 + np.log(counts.data)  # sublinear term frequency
        return _normalise(counts.toarray())

    embed_documents = _embed
    embed_queries = _embed


class LocalEmbedder:
    """sentence-transformers model, e.g. BAAI/bge-small-en-v1.5 (about 130 MB, runs on CPU)."""

    _BGE_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "

    def __init__(self, model_name: str):
        from sentence_transformers import SentenceTransformer  # pip install sentence-transformers

        self.name = f"local-{model_name}"
        self._model = SentenceTransformer(model_name)
        self._query_prefix = self._BGE_QUERY_PREFIX if "bge" in model_name.lower() else ""

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        return _normalise(self._model.encode(texts, batch_size=32, normalize_embeddings=True))

    def embed_queries(self, texts: list[str]) -> np.ndarray:
        return self.embed_documents([self._query_prefix + t for t in texts])


class TokenPacer:
    """Keeps requests under a tokens-per-minute budget by waiting before a request would exceed it.
    Lowers the budget by 30% each time the API still answers "rate limit" (429), so it settles
    at whatever limit your project really has."""

    def __init__(self, tokens_per_minute: int, clock=time.monotonic, sleep=time.sleep):
        self.budget = max(1000, tokens_per_minute)
        self._sent: list[tuple[float, int]] = []
        self._clock, self._sleep = clock, sleep

    def wait_for(self, tokens: int) -> None:
        while True:
            now = self._clock()
            self._sent = [(t, n) for t, n in self._sent if now - t < 60]
            used = sum(n for _, n in self._sent)
            if not self._sent or used + tokens <= self.budget:
                self._sent.append((now, tokens))
                return
            self._sleep(max(0.5, 60 - (now - self._sent[0][0]) + 0.1))

    def slow_down(self) -> None:
        self.budget = max(1000, int(self.budget * 0.7))


_NOT_RETRYABLE = {
    400: "the request was rejected. Check TOS_GEMINI_EMBED_MODEL in .env (default gemini-embedding-001).",
    401: "the API key was not accepted. Check GEMINI_API_KEY in .env (no spaces or quotes).",
    403: "the API key has no access to this model, or the Gemini API is not enabled for its project.",
    404: "the embedding model name was not found. Check TOS_GEMINI_EMBED_MODEL in .env.",
}


def _retry_delay(error: Exception) -> float | None:
    """The API often says how long to wait, e.g. 'retryDelay': '33s'."""
    import re

    match = re.search(r"retry(?:Delay|\s+in)['\"]?\s*[:=]?\s*['\"]?(\d+(?:\.\d+)?)s", str(error), re.IGNORECASE)
    return float(match.group(1)) if match else None


class QuotaExhausted(RuntimeError):
    """The daily free quota is used up. Everything embedded so far is cached."""


def _next_quota_reset() -> str:
    """Daily quotas reset at midnight Pacific time; say when that is on this computer's clock."""
    from datetime import datetime, timedelta

    try:
        from zoneinfo import ZoneInfo

        pacific = datetime.now(ZoneInfo("America/Los_Angeles"))
        reset = (pacific + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        return reset.astimezone().strftime("%A %d %B, %I:%M %p (your time)")
    except Exception:  # no time zone database: give the rule instead
        return "midnight Pacific time (4 pm in Malaysia)"


MAX_TEXTS_PER_REQUEST = 100  # API limit per request
MAX_TOKENS_PER_REQUEST = 15000  # stay well under the per-request token cap


def _batches(texts: list[str], max_texts: int, max_tokens: int):
    """Pack texts into as few requests as allowed: fewer requests = less of the daily quota used."""
    from .text_utils import estimate_tokens

    batch, tokens = [], 0
    for text in texts:
        t = estimate_tokens(text)
        if batch and (len(batch) >= max_texts or tokens + t > max_tokens):
            yield batch, tokens
            batch, tokens = [], 0
        batch.append(text)
        tokens += t
    if batch:
        yield batch, tokens


class GeminiEmbedder:
    """Gemini embedding API through the google-genai SDK. Reads GEMINI_API_KEY from the environment.

    The free tier limits tokens per minute, so requests are paced (TOS_GEMINI_EMBED_TPM) and
    progress is printed. Combined with CachedEmbedder, an interrupted run resumes where it stopped."""

    def __init__(self, model: str, dimensions: int = 768, batch_size: int = MAX_TEXTS_PER_REQUEST, tokens_per_minute: int = 30000):
        from google import genai  # pip install google-genai

        self.name = f"gemini-{model}-{dimensions}"
        self._client = genai.Client()
        self._model = model
        self._dimensions = dimensions
        self._batch_size = batch_size
        self.pacer = TokenPacer(tokens_per_minute)

    def _call(self, batch: list[str], task_type: str) -> list[list[float]]:
        from google.genai import types

        return [
            e.values
            for e in self._client.models.embed_content(
                model=self._model,
                contents=batch,
                config=types.EmbedContentConfig(task_type=task_type, output_dimensionality=self._dimensions),
            ).embeddings
        ]

    def _embed(self, texts: list[str], task_type: str) -> np.ndarray:
        rows: list[list[float]] = []
        done = 0
        for batch, tokens in _batches(texts, self._batch_size, MAX_TOKENS_PER_REQUEST):
            for attempt in range(1, 9):
                self.pacer.wait_for(tokens)
                try:
                    rows.extend(self._call(batch, task_type))
                    break
                except Exception as error:
                    code = getattr(error, "code", None)
                    message = " ".join(str(getattr(error, "message", "") or error).split())[:200]
                    if code in _NOT_RETRYABLE:
                        raise RuntimeError(f"Gemini embedding error {code}: {_NOT_RETRYABLE[code]}\n  API said: {message}") from error
                    delay = _retry_delay(error)
                    if code == 429 and delay and delay > 300:
                        raise QuotaExhausted(
                            "The free daily Gemini embedding quota is used up.\n"
                            f"  It resets {_next_quota_reset()}.\n"
                            "  Everything embedded so far is saved: run the same command again after that and it continues.\n"
                            "  Your usage: https://aistudio.google.com/rate-limit"
                        ) from error
                    if attempt == 8:
                        raise
                    if code == 429:
                        self.pacer.slow_down()
                        wait = (delay or 60) + 2
                        print(f"[embeddings] rate limit (429), waiting {wait:.0f}s; pacing lowered to "
                              f"{self.pacer.budget} tokens/min.")
                    else:
                        wait = 10 * attempt
                        print(f"[embeddings] error {code or type(error).__name__}, retry {attempt}/7 in {wait}s: {message[:120]}")
                    time.sleep(wait)
            done += len(batch)
            if len(texts) > len(batch) or done < len(texts):
                print(f"[embeddings] {done}/{len(texts)} texts", flush=True)
        return _normalise(np.array(rows))

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        return self._embed(texts, "RETRIEVAL_DOCUMENT")

    def embed_queries(self, texts: list[str]) -> np.ndarray:
        return self._embed(texts, "RETRIEVAL_QUERY")


class CachedEmbedder:
    """Wraps any embedder with an on-disk cache, so re-running an evaluation costs no new API calls."""

    def __init__(self, inner: Embedder, cache_dir: Path):
        self.inner = inner
        self.name = inner.name
        cache_dir.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(cache_dir / "embeddings.sqlite")
        self._db.execute("CREATE TABLE IF NOT EXISTS vectors (key TEXT PRIMARY KEY, vec BLOB)")

    def _key(self, kind: str, text: str) -> str:
        return hashlib.sha1(f"{self.name}|{kind}|{text}".encode()).hexdigest()

    def _cached(self, texts: list[str], kind: str, compute) -> np.ndarray:
        keys = [self._key(kind, t) for t in texts]
        found: dict[str, np.ndarray] = {}
        for i in range(0, len(keys), 500):
            part = keys[i : i + 500]
            marks = ",".join("?" * len(part))
            for key, blob in self._db.execute(f"SELECT key, vec FROM vectors WHERE key IN ({marks})", part):
                found[key] = np.frombuffer(blob, dtype=np.float32)
        missing = [i for i, k in enumerate(keys) if k not in found]
        if missing:
            new = compute([texts[i] for i in missing])
            self._db.executemany(
                "INSERT OR REPLACE INTO vectors VALUES (?, ?)",
                [(keys[i], new[j].astype(np.float32).tobytes()) for j, i in enumerate(missing)],
            )
            self._db.commit()
            for j, i in enumerate(missing):
                found[keys[i]] = new[j]
        return np.vstack([found[k] for k in keys]) if keys else np.zeros((0, 0), dtype=np.float32)

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        return self._cached(texts, "doc", self.inner.embed_documents)

    def embed_queries(self, texts: list[str]) -> np.ndarray:
        return self._cached(texts, "query", self.inner.embed_queries)


def get_embedder(kind: str | None = None, settings=None) -> Embedder:
    from config import get_settings

    settings = settings or get_settings()
    kind = kind or settings.embedder
    if kind == "lexical":
        return LexicalEmbedder()  # cheap to recompute, no cache needed
    if kind == "local":
        inner: Embedder = LocalEmbedder(settings.local_embedding_model)
    elif kind == "gemini":
        inner = GeminiEmbedder(
            settings.gemini_embedding_model,
            settings.gemini_embedding_dim,
            tokens_per_minute=settings.gemini_embedding_tpm,
        )
    else:
        raise ValueError(f"Unknown embedder '{kind}'. Use gemini, local or lexical.")
    return CachedEmbedder(inner, settings.cache_path)
