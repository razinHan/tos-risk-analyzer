"""Project settings.

Every value can be overridden with an environment variable (or a line in .env),
so evaluation runs can be repeated with exactly the same settings.
Record the values used for every reported run.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

try:  # optional: load GEMINI_API_KEY etc. from .env
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover
    pass

ROOT = Path(__file__).resolve().parent


def _env(name: str, default):
    value = os.getenv(name)
    if value is None:
        return default
    if isinstance(default, bool):
        return value.lower() in {"1", "true", "yes"}
    if isinstance(default, int):
        return int(value)
    if isinstance(default, float):
        return float(value)
    return value


@dataclass(frozen=True)
class Settings:
    # --- LLM (used from Objective 2 onwards) ---
    # gemini-3.8-flash is the stable Flash model (Dec 2026). Temperature is left at Google's default,
    # as Google recommends for Gemini 3.x; runs are made repeatable by caching every response instead.
    llm_model: str = field(default_factory=lambda: _env("TOS_LLM_MODEL", "gemini-3.8-flash"))
    llm_thinking: str = field(default_factory=lambda: _env("TOS_LLM_THINKING", ""))  # "", minimal, low, medium, high
    llm_min_interval: float = field(default_factory=lambda: _env("TOS_LLM_MIN_INTERVAL", 4.0))  # seconds between calls

    # --- Agents (Objective 2) ---
    agent_mode: int = field(default_factory=lambda: _env("TOS_AGENT_MODE", 3))  # 3 agents, or 2 (Auditor+Translator merged)
    scanner_batch_tokens: int = field(default_factory=lambda: _env("TOS_SCANNER_BATCH_TOKENS", 6000))  # smaller batches: fewer missed clauses
    auditor_batch: int = field(default_factory=lambda: _env("TOS_AUDITOR_BATCH", 15))  # findings per call
    precedents_per_finding: int = field(default_factory=lambda: _env("TOS_PRECEDENTS", 3))

    # --- Embeddings ---
    # "gemini"  : Gemini embedding API (needs GEMINI_API_KEY)
    # "local"   : sentence-transformers model on your laptop (free, offline)
    # "lexical" : word-hashing baseline, no model at all (for tests and ablation)
    embedder: str = field(default_factory=lambda: _env("TOS_EMBEDDER", "gemini"))
    gemini_embedding_model: str = field(
        default_factory=lambda: _env("TOS_GEMINI_EMBED_MODEL", "gemini-embedding-001")
    )
    gemini_embedding_dim: int = field(default_factory=lambda: _env("TOS_GEMINI_EMBED_DIM", 768))
    # Free-tier limit is per minute in tokens. Lower this if you keep seeing "rate limit (429)";
    # your real limit is shown at https://aistudio.google.com/rate-limit
    gemini_embedding_tpm: int = field(default_factory=lambda: _env("TOS_GEMINI_EMBED_TPM", 30000))
    local_embedding_model: str = field(
        default_factory=lambda: _env("TOS_LOCAL_EMBED_MODEL", "BAAI/bge-small-en-v1.5")
    )

    # --- Chunking (Objective 1 tuning knobs) ---
    chunk_max_tokens: int = field(default_factory=lambda: _env("TOS_CHUNK_MAX_TOKENS", 300))
    chunk_overlap_ratio: float = field(default_factory=lambda: _env("TOS_CHUNK_OVERLAP", 0.15))
    chunk_min_tokens: int = field(default_factory=lambda: _env("TOS_CHUNK_MIN_TOKENS", 40))

    # --- Retrieval ---
    top_k: int = field(default_factory=lambda: _env("TOS_TOP_K", 5))

    # --- Storage ---
    chroma_path: Path = field(default_factory=lambda: Path(_env("TOS_CHROMA_PATH", str(ROOT / ".chroma"))))
    cache_path: Path = field(default_factory=lambda: Path(_env("TOS_CACHE_PATH", str(ROOT / ".cache"))))
    reference_path: Path = field(
        default_factory=lambda: Path(_env("TOS_REFERENCE_PATH", str(ROOT / "data" / "reference_examples.json")))
    )
    reports_path: Path = field(default_factory=lambda: Path(_env("TOS_REPORTS_PATH", str(ROOT / "reports"))))
    processed_path: Path = field(
        default_factory=lambda: Path(_env("TOS_PROCESSED_PATH", str(ROOT / "data" / "processed")))
    )


def get_settings() -> Settings:
    return Settings()
