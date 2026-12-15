"""One place where every agent talks to Gemini.

What it adds on top of the google-genai SDK:
  * Structured output: each call names a Pydantic model; Gemini is asked for JSON matching its
    schema and the answer is validated with model_validate_json (Google notes the JSON is
    syntactically valid but not semantically checked, so the application must validate it).
  * A response cache on disk: the same prompt to the same model returns the saved answer.
    Re-running an evaluation costs no quota, and results are exactly repeatable even though
    temperature is left at Google's default (as recommended for Gemini 3.x).
  * Pacing and clear errors, like the embedder: waits between calls, retries short rate
    limits, stops cleanly when the daily quota is used up (QuotaExhausted), and explains
    wrong keys or model names in plain words.
  * Counters (calls made, answers from cache, tokens) for the time-and-cost results.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, TypeVar

from pydantic import BaseModel, ValidationError

from .embeddings import QuotaExhausted, _next_quota_reset, _retry_delay

T = TypeVar("T", bound=BaseModel)

_NOT_RETRYABLE = {
    400: "the request was rejected. If the message mentions the model or thinking level, check TOS_LLM_MODEL / TOS_LLM_THINKING in .env.",
    401: "the API key was not accepted. Check GEMINI_API_KEY in .env (no spaces or quotes).",
    403: "the API key has no access to this model, or the Gemini API is not enabled for its project.",
    404: "the model name was not found. Check TOS_LLM_MODEL in .env (default gemini-3.8-flash).",
}


def inline_schema(model: type[BaseModel]) -> dict:
    """Pydantic's JSON schema with every $ref replaced by its definition and titles removed.
    Gemini ignores JSON-schema keywords it does not support, and $ref is not on its list, so a
    nested model would otherwise lose its structure."""
    schema = model.model_json_schema()
    defs = schema.pop("$defs", {})

    def resolve(node):
        if isinstance(node, dict):
            if "$ref" in node:
                return resolve(defs[node["$ref"].split("/")[-1]])
            return {k: resolve(v) for k, v in node.items() if k != "title"}
        if isinstance(node, list):
            return [resolve(v) for v in node]
        return node

    return resolve(schema)


def _strip_fences(text: str) -> str:
    text = text.strip()
    match = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.DOTALL)
    return match.group(1) if match else text


@dataclass
class Usage:
    calls: int = 0
    cached: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    seconds: float = 0.0
    by_label: dict = field(default_factory=dict)

    def add(self, label: str, cached: bool, tokens_in: int, tokens_out: int, seconds: float) -> None:
        if cached:
            self.cached += 1
        else:
            self.calls += 1
            self.input_tokens += tokens_in
            self.output_tokens += tokens_out
            self.seconds += seconds
        entry = self.by_label.setdefault(label, {"calls": 0, "cached": 0})
        entry["cached" if cached else "calls"] += 1


class LLM:
    """Gemini text model with structured JSON answers. `client` is injectable for tests."""

    def __init__(self, model: str, cache_dir: Path, thinking: str = "", min_interval: float = 4.0, client=None):
        self.model = model
        self.thinking = thinking
        self.min_interval = min_interval
        self.usage = Usage()
        self._client = client
        self._style = 0  # which structured-output config style this SDK version accepts
        self._last_call = 0.0
        cache_dir.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(cache_dir / "llm_responses.sqlite")
        self._db.execute("CREATE TABLE IF NOT EXISTS responses (key TEXT PRIMARY KEY, text TEXT, tokens_in INT, tokens_out INT)")

    @property
    def client(self):
        if self._client is None:
            from google import genai  # pip install google-genai

            self._client = genai.Client()
        return self._client

    # ---------- public ----------
    def generate(self, system: str, prompt: str, schema: type[T], label: str = "llm") -> T:
        """Ask Gemini for an answer matching `schema`. Cached; validated; retried on bad JSON once."""
        json_schema = inline_schema(schema)
        key = hashlib.sha256(
            json.dumps([self.model, self.thinking, system, prompt, json_schema], sort_keys=True).encode()
        ).hexdigest()
        row = self._db.execute("SELECT text FROM responses WHERE key = ?", (key,)).fetchone()
        if row:
            try:
                result = schema.model_validate_json(_strip_fences(row[0]))
                self.usage.add(label, True, 0, 0, 0)
                return result
            except ValidationError:
                pass  # schema changed since it was cached: ask again

        for attempt in (1, 2):
            started = time.time()
            text, tokens_in, tokens_out = self._call_with_retries(system, prompt, json_schema, schema)
            self.usage.add(label, False, tokens_in, tokens_out, time.time() - started)
            try:
                result = schema.model_validate_json(_strip_fences(text))
            except ValidationError as error:
                if attempt == 2:
                    raise RuntimeError(f"{label}: Gemini's answer did not match the expected format twice: {error}") from error
                prompt = prompt + "\n\nYour previous answer was not valid JSON for the schema. Return only valid JSON."
                continue
            self._db.execute("INSERT OR REPLACE INTO responses VALUES (?, ?, ?, ?)", (key, text, tokens_in, tokens_out))
            self._db.commit()
            return result
        raise AssertionError("unreachable")

    # ---------- internals ----------
    def _config(self, system: str, json_schema: dict, schema: type[BaseModel]) -> dict:
        styles: list[dict] = [
            {"response_format": {"text": {"mime_type": "application/json", "schema": json_schema}}},  # current docs
            {"response_mime_type": "application/json", "response_json_schema": json_schema},  # older SDKs
            {"response_mime_type": "application/json", "response_schema": schema},  # oldest SDKs
        ]
        config = dict(styles[self._style])
        config["system_instruction"] = system
        if self.thinking:
            config["thinking_config"] = {"thinking_level": self.thinking}
        return config

    def _call_once(self, system: str, prompt: str, json_schema: dict, schema: type[BaseModel]):
        wait = self.min_interval - (time.time() - self._last_call)
        if wait > 0:
            time.sleep(wait)
        self._last_call = time.time()
        response = self.client.models.generate_content(
            model=self.model, contents=prompt, config=self._config(system, json_schema, schema)
        )
        meta = getattr(response, "usage_metadata", None)
        tokens_in = getattr(meta, "prompt_token_count", 0) or 0
        tokens_out = getattr(meta, "candidates_token_count", 0) or 0
        text = response.text or ""
        if not text.strip():
            raise RuntimeError("Gemini returned an empty answer (possibly blocked by a safety filter).")
        return text, tokens_in, tokens_out

    BUSY = {500, 502, 503, 504}  # Google's side is overloaded: wait and try again
    MAX_RETRIES = 10

    def _call_with_retries(self, system: str, prompt: str, json_schema: dict, schema: type[BaseModel]):
        retries = 0
        while True:
            try:
                return self._call_once(system, prompt, json_schema, schema)
            except Exception as error:
                code = getattr(error, "code", None)
                if code is None and isinstance(error, (TypeError, ValueError)) and self._style < 2:
                    self._style += 1  # this SDK version does not know that config style; try the next (not a retry)
                    continue
                message = " ".join(str(getattr(error, "message", "") or error).split())[:200]
                if code in _NOT_RETRYABLE:
                    raise RuntimeError(f"Gemini error {code}: {_NOT_RETRYABLE[code]}\n  API said: {message}") from error
                delay = _retry_delay(error)
                if code == 429 and delay and delay > 300:
                    raise QuotaExhausted(
                        f"The free daily quota for {self.model} is used up.\n"
                        f"  It resets {_next_quota_reset()}.\n"
                        "  Every answer received so far is saved: run the same command again after that and it continues.\n"
                        "  Your usage: https://aistudio.google.com/rate-limit"
                    ) from error
                retries += 1
                if retries > self.MAX_RETRIES:
                    raise RuntimeError(
                        f"Gemini kept failing ({code or type(error).__name__}) after {self.MAX_RETRIES} retries: {message}\n"
                        "  Answers received so far are saved. Run the same command again later, or try another\n"
                        "  model with --model gemini-3.6-flash (or gemini-3.5-flash-lite)."
                    ) from error
                if code == 429:
                    wait, why = (delay or 30) + 2, "rate limit (429): too many requests this minute"
                elif code in self.BUSY:
                    wait, why = min(15 * retries, 60), f"Gemini is busy ({code}) on Google's side, not yours"
                else:
                    wait, why = min(10 * retries, 60), f"error {code or type(error).__name__}: {message[:100]}"
                print(f"[llm] {why}. Waiting {wait:.0f}s (retry {retries}/{self.MAX_RETRIES}).", flush=True)
                time.sleep(wait)


class FakeLLM:
    """Stands in for Gemini in tests: `responder(label, system, prompt, schema)` returns a dict."""

    def __init__(self, responder: Callable[[str, str, str, type[BaseModel]], dict]):
        self.responder = responder
        self.model = "fake-llm"
        self.usage = Usage()
        self.prompts: list[tuple[str, str]] = []

    def generate(self, system: str, prompt: str, schema: type[T], label: str = "llm") -> T:
        self.prompts.append((label, prompt))
        self.usage.add(label, False, len(prompt) // 4, 50, 0)
        return schema.model_validate(self.responder(label, system, prompt, schema))


def make_llm(settings=None) -> LLM:
    from config import get_settings

    settings = settings or get_settings()
    return LLM(settings.llm_model, settings.cache_path, settings.llm_thinking, settings.llm_min_interval)
