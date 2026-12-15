"""Expert-labelled ground truth: the English part of the CLAUDETTE multilingual corpus.

Source: Hugging Face dataset `joelniklaus/online_terms_of_service` (Drawzeski et al., 2021).
One row per sentence, with the company it comes from, its position in the document,
a fairness level (clearly_fair / potentially_unfair / clearly_unfair / untagged) and one
boolean column per category (a, ch, cr, j, law, ltd, ter, use, pinc).

Because every sentence carries its company and line number, the original documents can
be rebuilt in order, and every gold sentence gets an exact character range. That makes it
possible to ask "did retrieval bring back the sentence the lawyers flagged?" (Objective 1)
and later "did the Scanner flag it, and in the right category?" (Objective 2).

The text is used as-is (no cleaning) so that gold offsets stay exact.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from core.models import Document, PageSpan
from core.taxonomy import MEASURED_IDS

DATASET_NAME = "joelniklaus/online_terms_of_service"
UNFAIR_LEVELS = ("potentially_unfair", "clearly_unfair")


@dataclass
class GoldSentence:
    start: int
    end: int
    categories: set[str]
    level: str


@dataclass
class EvalDoc:
    company: str
    split: str
    document: Document
    sentences: list[GoldSentence] = field(default_factory=list)

    def gold(self, category: str, levels: tuple[str, ...] = UNFAIR_LEVELS) -> list[GoldSentence]:
        return [s for s in self.sentences if category in s.categories and s.level in levels]


def build_eval_docs(records: list[dict]) -> list[EvalDoc]:
    """Rebuild documents from sentence rows. Each record needs: company, split, line_number,
    sentence, unfairness_level and the boolean category columns."""
    grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in records:
        grouped[(r["split"], r["company"])].append(r)

    docs = []
    for (split, company), rows in sorted(grouped.items()):
        rows.sort(key=lambda r: int(r["line_number"]))
        parts, sentences, offset = [], [], 0
        for r in rows:
            sentence = " ".join(str(r["sentence"]).split())
            if not sentence:
                continue
            if parts:
                parts.append("\n")
                offset += 1
            parts.append(sentence)
            categories = {c for c in MEASURED_IDS if bool(r.get(c))}
            sentences.append(GoldSentence(offset, offset + len(sentence), categories, str(r.get("unfairness_level", "untagged"))))
            offset += len(sentence)
        text = "".join(parts)
        doc_id = "claudette_" + "".join(ch if ch.isalnum() else "_" for ch in company.lower())
        document = Document(doc_id, f"{DATASET_NAME}:{split}:{company}", text, [PageSpan(1, 0, len(text))], company)
        docs.append(EvalDoc(company, split, document, sentences))
    return docs


def load_claudette_english(splits: tuple[str, ...] = ("train", "validation", "test")) -> list[EvalDoc]:
    from datasets import load_dataset  # pip install datasets

    try:
        dataset = load_dataset(DATASET_NAME)
    except Exception as error:  # newer `datasets` versions refuse script-based datasets
        print(f"[claudette] direct load failed ({type(error).__name__}); trying the auto-converted Parquet copy")
        dataset = load_dataset(DATASET_NAME, revision="refs/convert/parquet")
    records, languages = [], set()
    for split in splits:
        for row in dataset[split]:
            language = str(row.get("language", "")).lower()
            languages.add(language)
            if language in {"en", "english"}:
                records.append({**row, "split": split})
    if not records:
        raise RuntimeError(f"No English rows found. Language values seen: {sorted(languages)}")
    return build_eval_docs(records)
