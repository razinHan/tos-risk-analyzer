"""The exact answer format each agent must return (sent to Gemini as a JSON schema).

Fixed formats make each agent testable on its own and feed the three XAI blocks on the
results screen directly. Field descriptions are part of the schema Gemini sees.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from .taxonomy import BY_ID

CategoryId = Literal[tuple(BY_ID)]  # type: ignore[valid-type]
Level = Literal["High", "Medium", "Low"]


# ---------- Scanner ----------
class ScanFinding(BaseModel):
    chunk_id: str = Field(description="The id of the passage the sentence was copied from, e.g. P3.")
    category: CategoryId = Field(description="The category id this sentence belongs to.")
    quote: str = Field(description="The sentence copied character for character from the passage. Never paraphrase.")
    why: str = Field(description="One short sentence: what the clause lets the company do.")


class ScanResult(BaseModel):
    findings: list[ScanFinding] = Field(description="Every matching sentence; an empty list if none match.")


# ---------- Auditor ----------
class AuditItem(BaseModel):
    finding_id: str
    risk_level: Level
    rule_id: str = Field(description="The rubric rule applied, e.g. ter.high.")
    reason: str = Field(description="At most 60 words, based only on the clause's own wording.")
    precedent_ids: list[str] = Field(description="Ids of the expert examples that informed the decision.")


class AuditResult(BaseModel):
    audits: list[AuditItem]


# ---------- Translator ----------
class TranslationItem(BaseModel):
    finding_id: str
    plain_warning: str = Field(description="At most 25 words, plain English, saying what could happen to the user.")
    what_it_means: str = Field(description="At most 50 words, plain English, explaining the clause.")
    what_you_can_do: str = Field(description="At most 40 words: a practical step, not legal advice.")


class TranslationResult(BaseModel):
    translations: list[TranslationItem]


# ---------- 2-agent mode: Auditor + Translator in one call ----------
class CombinedItem(BaseModel):
    finding_id: str
    risk_level: Level
    rule_id: str
    reason: str
    precedent_ids: list[str]
    plain_warning: str
    what_it_means: str
    what_you_can_do: str


class CombinedResult(BaseModel):
    items: list[CombinedItem]


# ---------- Single-prompt baseline (comparison) ----------
class BaselineFinding(BaseModel):
    category: CategoryId
    quote: str
    risk_level: Level
    reason: str
    plain_warning: str


class BaselineResult(BaseModel):
    findings: list[BaselineFinding]
