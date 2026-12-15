"""Objective 2 evaluation: do the agents find and rate the clauses legal experts flagged?

Runs the full system on CLAUDETTE documents the system has never seen (the expert-example
index is built from the training split only) and compares every finding with the experts'
sentence labels.

Which documents
  validation (Tumblr, Uber)          use while you still change prompts or settings
  test (Weebly, Yelp, Zynga)         run ONCE at the end, with everything frozen; these are
                                     the reported numbers. Looking at test results and then
                                     changing prompts would make them optimistic.

What is compared (each is a row of the results)
  3-agent        Scanner -> Auditor -> Translator, with retrieval        (the proposed system)
  2-agent        Scanner -> Auditor+Translator in one call, with retrieval
  1-prompt       one prompt reads the whole document, no retrieval, no rubric, no examples
  3-agent-full   3 agents, but the Scanner reads every passage (no retrieval): shows what
                 retrieval costs in missed clauses and saves in reading

How a finding is matched to the experts' labels
  A finding covers a CLAUDETTE sentence when it contains at least half of that sentence.
  Each (sentence, category) pair is one decision, because CLAUDETTE is multi-label: one
  sentence can be both "Unilateral change" and "Contract by using".

Measures
  Scanner detection   all findings vs every sentence the experts tagged with that category
                      (any fairness level): precision, recall, F1
  Unfair detection    findings rated Medium/High vs sentences the experts called potentially or
                      clearly unfair (the main result; same gold as Objective 1)
  Risk-level agreement  on sentences both found: High~clearly unfair, Medium~potentially unfair,
                      Low~clearly fair. Accuracy, Cohen's kappa, linear weighted kappa
  Category level      highest level per category per document, system vs experts (none/Low/
                      Medium/High): what the grade is built from
  Grade               the frozen A-E formula applied to the system's levels and to the experts'
                      levels, on the 9 CLAUDETTE categories only
  Why clauses were missed   retrieval miss / Scanner miss / wrong category / rated Low
  Evidence            share of model quotes rejected by the verifier
  Readability         Flesch Reading Ease and grade level, clause vs plain-English explanation
  Cost                Gemini calls per document, share of the document read

Usage (from the project folder):
  python -m eval.run_agents                               # validation, all four set-ups
  python -m eval.run_agents --configs 3-agent 1-prompt    # only some set-ups
  python -m eval.run_agents --split test                  # final run, once
Every Gemini answer is cached: if the daily quota stops a run, run the same command again
after the reset and it continues where it stopped, without paying for finished calls.
Results: eval/results/agents_<split>_<time>.md (results tables) and .csv files;
each document's report is kept in eval/results/agents/<split>/<set-up>/ to read.
"""
from __future__ import annotations

import argparse
import csv
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config import get_settings  # noqa: E402
from core import scoring  # noqa: E402
from core.embeddings import QuotaExhausted  # noqa: E402
from core.references import ReferenceIndex  # noqa: E402
from core.taxonomy import BY_ID, MEASURED_IDS  # noqa: E402
from eval.claudette import UNFAIR_LEVELS, EvalDoc  # noqa: E402
from eval.readability import grade_level, reading_ease  # noqa: E402

CONFIGS = {
    "3-agent": {"mode": 3, "full_scan": False},
    "2-agent": {"mode": 2, "full_scan": False},
    "1-prompt": {"mode": 1, "full_scan": False},
    "3-agent-full": {"mode": 3, "full_scan": True},
}
GOLD_TO_LEVEL = {"clearly_unfair": "High", "potentially_unfair": "Medium", "clearly_fair": "Low"}
LEVELS = ["Low", "Medium", "High"]
CATEGORY_LEVELS = ["none", "Low", "Medium", "High"]
RANK = {"": 0, "none": 0, "Low": 1, "Medium": 2, "High": 3}
MISS_REASONS = ["retrieval miss", "Scanner miss", "wrong category", "rated Low"]

Pair = tuple[int, str]  # (sentence number, category)


# ====================================================================== one document
@dataclass
class DocResult:
    company: str
    config: str
    tagged: dict[Pair, str]       # every expert-tagged pair -> expert level (High/Medium/Low)
    predicted: dict[Pair, str]    # every pair a finding covers -> system level ("" = not assessed)
    flagged_sentences: set[int]   # sentences covered by any finding, any category (also the extras)
    sent_sentences: set[int] | None  # sentences inside a passage sent to the Scanner; None = whole document
    expert_levels: dict[str, str]  # category -> highest expert level
    system_levels: dict[str, str]  # category -> highest system level (CLAUDETTE categories only)
    stats: dict
    readability: list[tuple[float, float, float, float]] = field(default_factory=list)  # quote FRE, plain FRE, quote FK, plain FK
    texts: list[str] = field(default_factory=list)  # the document's sentences, for the error lists

    @property
    def unfair_gold(self) -> set[Pair]:
        return {p for p, lvl in self.tagged.items() if lvl in ("Medium", "High")}

    @property
    def unfair_predicted(self) -> set[Pair]:
        return {p for p, lvl in self.predicted.items() if lvl in ("Medium", "High")}


def _covers(start: int, end: int, s_start: int, s_end: int) -> bool:
    """At least half of the sentence lies inside [start, end)."""
    return min(end, s_end) - max(start, s_start) >= 0.5 * max(1, s_end - s_start)


def score_document(doc: EvalDoc, report, passages: list[tuple[int, int]] | None, config: str = "") -> DocResult:
    """Compare one report with the experts' labels. `passages` = (start, end) of every passage
    sent to the Scanner, or None when the whole document was read (single prompt)."""
    sentences = doc.sentences
    tagged: dict[Pair, str] = {}
    for i, s in enumerate(sentences):
        for c in s.categories:
            if s.level in GOLD_TO_LEVEL:
                tagged[(i, c)] = GOLD_TO_LEVEL[s.level]

    predicted: dict[Pair, str] = {}
    flagged: set[int] = set()
    for f in report.findings:
        for i, s in enumerate(sentences):
            if not _covers(f.start, f.end, s.start, s.end):
                continue
            flagged.add(i)
            if f.category in MEASURED_IDS:
                old = predicted.get((i, f.category))
                if old is None or RANK[f.risk_level] > RANK[old]:
                    predicted[(i, f.category)] = f.risk_level

    sent = None
    if passages is not None:
        sent = {i for i, s in enumerate(sentences) if any(_covers(a, b, s.start, s.end) for a, b in passages)}

    expert_levels: dict[str, str] = {}
    for (i, c), lvl in tagged.items():
        if RANK[lvl] > RANK[expert_levels.get(c, "")]:
            expert_levels[c] = lvl
    system_levels = {c: lvl for c, lvl in report.category_levels.items() if c in MEASURED_IDS}

    readability = []
    for f in report.findings:
        plain = " ".join(x for x in (f.plain_warning, f.what_it_means) if x)
        if plain:
            values = (reading_ease(f.quote), reading_ease(plain), grade_level(f.quote), grade_level(plain))
            if None not in values:
                readability.append(values)
    texts = [doc.document.text[s.start : s.end] for s in sentences]
    return DocResult(doc.company, config, tagged, predicted, flagged, sent, expert_levels, system_levels,
                     dict(report.stats), readability, texts)


def miss_details(r: DocResult) -> list[tuple[Pair, str]]:
    """Each expert-flagged unfair pair not reported as Medium/High, with why it was missed."""
    out = []
    for pair in sorted(r.unfair_gold - r.unfair_predicted):
        i, _ = pair
        if pair in r.predicted:
            reason = "rated Low"  # found, in the right category, but the Auditor rated it Low (or left it)
        elif i in r.flagged_sentences:
            reason = "wrong category"  # the sentence was flagged, under another category
        elif r.sent_sentences is None or i in r.sent_sentences:
            reason = "Scanner miss"  # the model read it and did not flag it
        else:
            reason = "retrieval miss"  # never sent to the Scanner
        out.append((pair, reason))
    return out


def miss_reasons(r: DocResult) -> Counter:
    return Counter(reason for _, reason in miss_details(r))


def error_list(results: list[DocResult], name: str) -> str:
    """Every missed and every wrongly flagged sentence, to read before changing a prompt.
    Written for the validation split only: reading test errors would bias the final result."""
    def short(text: str) -> str:
        text = " ".join(text.split())
        return text if len(text) <= 300 else text[:297] + "..."

    lines = [f"# Errors of {name} on the validation documents", ""]
    for r in results:
        lines += [f"## {r.company}", "", "### Missed (experts: unfair; system: not reported as Medium/High)", ""]
        misses = miss_details(r)
        for (i, c), reason in sorted(misses, key=lambda m: (m[0][1], m[0][0])):
            others = sorted(cc for (ii, cc) in r.predicted if ii == i and cc != c)
            where = f"; system put it under {', '.join(BY_ID[o].name for o in others)}" if others else ""
            lines.append(f"- **{BY_ID[c].name}**, experts {r.tagged[(i, c)]}, {reason}{where}: {short(r.texts[i])}")
        if not misses:
            lines.append("- none")
        lines += ["", "### Flagged but not unfair according to the experts", ""]
        wrong = sorted(r.unfair_predicted - r.unfair_gold, key=lambda p: (p[1], p[0]))
        for i, c in wrong:
            expert = r.tagged.get((i, c))
            view = f"experts: {expert} (fair)" if expert else "experts: not labelled in this category"
            lines.append(f"- **{BY_ID[c].name}**, system {r.predicted[(i, c)]}, {view}: {short(r.texts[i])}")
        if not wrong:
            lines.append("- none")
        lines.append("")
    return "\n".join(lines)


# ====================================================================== statistics
def prf(predicted: set, gold: set) -> dict:
    tp, fp, fn = len(predicted & gold), len(predicted - gold), len(gold - predicted)
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": round(p, 3), "recall": round(r, 3), "f1": round(f1, 3)}


def kappa(pairs: list[tuple[str, str]], labels: list[str], weighted: bool = False) -> float | None:
    """Cohen's kappa between (expert, system) labels; linear weights when `weighted` (ordinal levels)."""
    n, k = len(pairs), len(labels)
    if n == 0:
        return None
    index = {label: i for i, label in enumerate(labels)}
    observed = [[0] * k for _ in range(k)]
    for a, b in pairs:
        observed[index[a]][index[b]] += 1
    rows = [sum(observed[i]) for i in range(k)]
    cols = [sum(observed[i][j] for i in range(k)) for j in range(k)]

    def w(i: int, j: int) -> float:
        return 0.0 if i == j else (abs(i - j) / (k - 1) if weighted else 1.0)

    disagree_observed = sum(w(i, j) * observed[i][j] for i in range(k) for j in range(k)) / n
    disagree_expected = sum(w(i, j) * rows[i] * cols[j] for i in range(k) for j in range(k)) / (n * n)
    if disagree_expected == 0:
        return 1.0 if disagree_observed == 0 else 0.0
    return round(1 - disagree_observed / disagree_expected, 3)


def confusion(pairs: list[tuple[str, str]], labels: list[str]) -> list[list[int]]:
    counts = Counter(pairs)
    return [[counts[(a, b)] for b in labels] for a in labels]


def _tag(results: list[DocResult], sets) -> tuple[set, set]:
    """Make pairs unique across documents: (company, sentence, category)."""
    predicted, gold = set(), set()
    for r in results:
        p, g = sets(r)
        predicted |= {(r.company, *x) for x in p}
        gold |= {(r.company, *x) for x in g}
    return predicted, gold


def summarise(results: list[DocResult]) -> dict:
    """All measures for one set-up (a list of documents)."""
    out: dict = {"documents": len(results)}
    out["scanner"] = prf(*_tag(results, lambda r: (set(r.predicted), set(r.tagged))))
    out["unfair"] = prf(*_tag(results, lambda r: (r.unfair_predicted, r.unfair_gold)))

    per_category = {}
    for c in MEASURED_IDS:
        pred, gold = _tag(results, lambda r: ({p for p in r.unfair_predicted if p[1] == c}, {p for p in r.unfair_gold if p[1] == c}))
        if gold or pred:
            per_category[c] = prf(pred, gold)
    out["per_category"] = per_category
    with_gold = [v for c, v in per_category.items() if v["tp"] + v["fn"]]
    out["unfair"]["macro_f1"] = round(sum(v["f1"] for v in with_gold) / len(with_gold), 3) if with_gold else 0.0

    level_pairs = [(r.tagged[p], lvl) for r in results for p, lvl in r.predicted.items() if p in r.tagged and lvl in LEVELS]
    out["levels"] = {
        "pairs": len(level_pairs),
        "accuracy": round(sum(a == b for a, b in level_pairs) / len(level_pairs), 3) if level_pairs else None,
        "kappa": kappa(level_pairs, LEVELS),
        "weighted_kappa": kappa(level_pairs, LEVELS, weighted=True),
        "confusion": confusion(level_pairs, LEVELS),
    }

    cat_pairs = [(r.expert_levels.get(c, "none"), r.system_levels.get(c, "none")) for r in results for c in MEASURED_IDS]
    out["category_levels"] = {
        "pairs": len(cat_pairs),
        "accuracy": round(sum(a == b for a, b in cat_pairs) / len(cat_pairs), 3) if cat_pairs else None,
        "weighted_kappa": kappa(cat_pairs, CATEGORY_LEVELS, weighted=True),
        "confusion": confusion(cat_pairs, CATEGORY_LEVELS),
    }

    grades = [(r.company, scoring.grade(r.expert_levels)[0], scoring.grade(r.system_levels)[0]) for r in results]
    out["grades"] = grades
    out["grade_exact"] = sum(e == s for _, e, s in grades)
    out["grade_within_one"] = sum(abs(ord(e) - ord(s)) <= 1 for _, e, s in grades)

    reasons: Counter = Counter()
    for r in results:
        reasons += miss_reasons(r)
    out["misses"] = {reason: reasons.get(reason, 0) for reason in MISS_REASONS}

    raw = sum(r.stats.get("scanner_raw", 0) for r in results)
    out["rejected_quotes"] = sum(r.stats.get("rejected_quotes", 0) for r in results)
    out["rejected_share"] = round(out["rejected_quotes"] / raw, 3) if raw else 0.0
    out["findings"] = sum(len({p[0] for p in r.predicted}) for r in results)

    read = [v for r in results for v in r.readability]
    out["readability"] = {
        "explained": len(read),
        "quote_ease": round(sum(v[0] for v in read) / len(read), 1) if read else None,
        "plain_ease": round(sum(v[1] for v in read) / len(read), 1) if read else None,
        "quote_grade": round(sum(v[2] for v in read) / len(read), 1) if read else None,
        "plain_grade": round(sum(v[3] for v in read) / len(read), 1) if read else None,
    }
    n = max(1, len(results))
    out["calls_per_doc"] = round(sum(r.stats.get("llm_calls", 0) + r.stats.get("llm_cached", 0) for r in results) / n, 1)
    covered = [r.stats["coverage"] for r in results if "coverage" in r.stats]
    out["coverage"] = round(sum(covered) / len(covered), 3) if covered else 1.0
    return out


# ====================================================================== tables
def _fmt(value) -> str:
    return "-" if value is None else str(value)


def to_markdown(summaries: dict[str, dict], split: str, settings_note: str) -> str:
    configs = list(summaries)
    lines = [f"# Objective 2 results: CLAUDETTE {split} split", "", settings_note, ""]

    lines += ["## Detection (sentence and category pairs)", "",
              "| Set-up | Docs | Scanner P | Scanner R | Scanner F1 | Unfair P | Unfair R | Unfair F1 | Unfair macro F1 | Unfair TP / FP / FN |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for name in configs:
        s, sc, u = summaries[name], summaries[name]["scanner"], summaries[name]["unfair"]
        lines.append(f"| {name} | {s['documents']} | {sc['precision']} | {sc['recall']} | {sc['f1']} | {u['precision']} | "
                     f"{u['recall']} | {u['f1']} | {u['macro_f1']} | {u['tp']} / {u['fp']} / {u['fn']} |")
    lines += ["", "Scanner: every finding vs every expert-tagged sentence. Unfair: findings rated Medium/High vs "
              "sentences the experts called potentially or clearly unfair.", ""]

    cats = [c for c in MEASURED_IDS if any(c in summaries[n]["per_category"] for n in configs)]
    lines += ["## Unfair detection F1 per category", "",
              "| Set-up | " + " | ".join(BY_ID[c].name for c in cats) + " |", "|---|" + "---|" * len(cats)]
    for name in configs:
        pc = summaries[name]["per_category"]
        cells = [f"{pc[c]['f1']} ({pc[c]['tp']}/{pc[c]['tp'] + pc[c]['fn']})" if c in pc else "-" for c in cats]
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    lines += ["", "In brackets: unfair sentences found / unfair sentences the experts flagged.", ""]

    lines += ["## Risk level agreement with the experts", "",
              "| Set-up | Pairs rated | Accuracy | Cohen's kappa | Weighted kappa | Category-level accuracy | Category-level weighted kappa | Grade exact | Grade within one |",
              "|---|---|---|---|---|---|---|---|---|"]
    for name in configs:
        s, lv, cl = summaries[name], summaries[name]["levels"], summaries[name]["category_levels"]
        lines.append(f"| {name} | {lv['pairs']} | {_fmt(lv['accuracy'])} | {_fmt(lv['kappa'])} | {_fmt(lv['weighted_kappa'])} | "
                     f"{_fmt(cl['accuracy'])} | {_fmt(cl['weighted_kappa'])} | {s['grade_exact']}/{s['documents']} | "
                     f"{s['grade_within_one']}/{s['documents']} |")
    lines += ["", "Pairs rated: sentences both the system and the experts put in the same category. "
              "Category level: highest level per category per document (none/Low/Medium/High).", ""]

    for name in configs:
        cm = summaries[name]["levels"]["confusion"]
        lines += [f"Confusion, {name} (rows: experts, columns: system)", "",
                  "| Experts \\ System | " + " | ".join(LEVELS) + " |", "|---|" + "---|" * len(LEVELS)]
        lines += [f"| {LEVELS[i]} | " + " | ".join(str(x) for x in row) + " |" for i, row in enumerate(cm)]
        lines.append("")

    lines += ["## Document grades (9 CLAUDETTE categories, frozen thresholds)", "",
              "| Document | Experts' labels | " + " | ".join(configs) + " |", "|---|---|" + "---|" * len(configs)]
    companies = [c for c, _, _ in summaries[configs[0]]["grades"]]
    for company in companies:
        expert = next(e for c, e, _ in summaries[configs[0]]["grades"] if c == company)
        cells = [next((s for c, _, s in summaries[n]["grades"] if c == company), "-") for n in configs]
        lines.append(f"| {company} | {expert} | " + " | ".join(cells) + " |")
    lines.append("")

    lines += ["## Why expert-flagged unfair clauses were missed", "",
              "| Set-up | Missed | " + " | ".join(MISS_REASONS) + " |", "|---|---|" + "---|" * len(MISS_REASONS)]
    for name in configs:
        m = summaries[name]["misses"]
        lines.append(f"| {name} | {sum(m.values())} | " + " | ".join(str(m[r]) for r in MISS_REASONS) + " |")
    lines += ["", "Retrieval miss: never sent to the Scanner. Scanner miss: sent, not flagged. Wrong category: flagged "
              "under another category. Rated Low: found, but the Auditor rated it Low.", ""]

    lines += ["## Evidence, readability and cost", "",
              "| Set-up | Quotes rejected | Clause reading ease | Explanation reading ease | Clause grade level | Explanation grade level | Gemini calls per doc | Share of text read |",
              "|---|---|---|---|---|---|---|---|"]
    for name in configs:
        s, rd = summaries[name], summaries[name]["readability"]
        lines.append(f"| {name} | {s['rejected_quotes']} ({s['rejected_share']:.0%}) | {_fmt(rd['quote_ease'])} | "
                     f"{_fmt(rd['plain_ease'])} | {_fmt(rd['quote_grade'])} | {_fmt(rd['plain_grade'])} | "
                     f"{s['calls_per_doc']} | {s['coverage']:.0%} |")
    lines += ["", "Reading ease: Flesch (higher is easier; 60-70 is plain English). Grade level: Flesch-Kincaid "
              "(years of schooling). The 1-prompt baseline writes only a one-line warning.", ""]
    return "\n".join(lines)


def _rows(summaries: dict[str, dict]) -> list[dict]:
    rows = []
    for name, s in summaries.items():
        for c, v in s["per_category"].items():
            rows.append({"config": name, "category": c, **v})
    return rows


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


# ====================================================================== running the system
def run_config(docs: list[EvalDoc], name: str, settings, llm, refs, embedder: str, out: Path | None, log=print) -> list[DocResult]:
    from core.pipeline import analyze

    spec = CONFIGS[name]
    results = []
    for number, doc in enumerate(docs, start=1):
        log(f"\n[{name}] document {number}/{len(docs)}: {doc.company}")
        trace: dict = {}
        report = analyze(doc.document, settings, llm=llm, refs=refs, mode=spec["mode"], embedder=embedder,
                         full_scan=spec["full_scan"], log=lambda m: log("  " + m), trace=trace)
        passages = None if spec["mode"] == 1 else [(p["start"], p["end"]) for p in trace.get("passages", [])]
        results.append(score_document(doc, report, passages, name))
        if out is not None:
            report.save(out / name)
    return results


def main() -> None:
    settings = get_settings()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--split", choices=["validation", "test"], default="validation",
                        help="validation while developing; test once, at the end")
    parser.add_argument("--configs", nargs="+", choices=list(CONFIGS), default=list(CONFIGS))
    parser.add_argument("--embedder", default="lexical", choices=["lexical", "gemini", "local", "hybrid", "hybrid-local"],
                        help="retriever for the set-ups that use retrieval (default: lexical, the best so far in Objective 1)")
    parser.add_argument("--model", default=settings.llm_model)
    parser.add_argument("--companies", nargs="+", help="only these documents, e.g. --companies Uber")
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent / "results")
    args = parser.parse_args()

    from core.llm import make_llm
    from eval.claudette import load_claudette_english

    settings = replace(settings, llm_model=args.model)
    docs = load_claudette_english((args.split,))
    if args.companies:
        wanted = {c.lower() for c in args.companies}
        docs = [d for d in docs if d.company.lower() in wanted]
    if not docs:
        sys.exit("No documents selected.")

    refs = ReferenceIndex.load(settings.reference_path)
    if refs is None:
        sys.exit("No expert examples yet: run  python scripts/build_reference_kb.py  first.")
    leaked = {e.company.lower() for e in refs.examples} & {d.company.lower() for d in docs}
    if leaked:
        sys.exit(f"The expert examples contain evaluation documents ({', '.join(sorted(leaked))}). "
                 "Rebuild them from the training split: python scripts/build_reference_kb.py")

    gold = sum(len(d.gold(c)) for d in docs for c in MEASURED_IDS)
    print(f"{args.split} split: {', '.join(d.company for d in docs)} ({gold} expert-flagged unfair sentence-category pairs)")
    print(f"Set-ups: {', '.join(args.configs)}; model {settings.llm_model}; retrieval {args.embedder}, top {settings.top_k}")

    llm = make_llm(settings)
    detail_dir = args.out / "agents" / args.split
    summaries: dict[str, dict] = {}
    all_results: dict[str, list[DocResult]] = {}
    per_doc: list[dict] = []
    for name in args.configs:
        try:
            results = run_config(docs, name, settings, llm, refs, args.embedder, detail_dir)
        except QuotaExhausted as error:
            print(f"\nSTOPPED: {error}\nRun the same command again after the reset: finished Gemini calls are cached, "
                  "so it continues where it stopped.")
            break
        except RuntimeError as error:
            print(f"\nSKIPPED {name}: {str(error).splitlines()[0]}\nThe other set-ups are still saved. Run this one "
                  f"again later with --configs {name}: finished Gemini calls are cached.")
            continue
        summaries[name] = summarise(results)
        all_results[name] = results
        for r in results:
            one = summarise([r])
            per_doc.append({"config": name, "company": r.company, "unfair_precision": one["unfair"]["precision"],
                            "unfair_recall": one["unfair"]["recall"], "unfair_f1": one["unfair"]["f1"],
                            "level_accuracy": one["levels"]["accuracy"], "expert_grade": one["grades"][0][1],
                            "system_grade": one["grades"][0][2], **{f"miss_{k}": v for k, v in one["misses"].items()},
                            "calls": r.stats.get("llm_calls", 0) + r.stats.get("llm_cached", 0),
                            "coverage": r.stats.get("coverage", 1.0), "seconds": r.stats.get("seconds")})
    if not summaries:
        return

    note = (f"Model {settings.llm_model}; retrieval {args.embedder}, top {settings.top_k} per category, "
            f"{settings.chunk_max_tokens}-token chunks, {settings.chunk_overlap_ratio:.0%} overlap; "
            f"{settings.precedents_per_finding} expert examples per finding (training split only). "
            f"Gold: {sum(len(d.sentences) for d in docs)} sentences, {gold} unfair sentence-category pairs.")
    table = to_markdown(summaries, args.split, note)
    args.out.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    base = args.out / f"agents_{args.split}_{stamp}"
    base.with_suffix(".md").write_text(table + "\n", encoding="utf-8")
    _write_csv(Path(f"{base}_per_document.csv"), per_doc)
    _write_csv(Path(f"{base}_per_category.csv"), _rows(summaries))
    print("\n" + table)
    print(f"\nSaved: {base.with_suffix('.md')}\nReports to read: {detail_dir}")
    if args.split == "validation":
        for name, results in all_results.items():
            path = Path(f"{base}_errors_{name}.md")
            path.write_text(error_list(results, name) + "\n", encoding="utf-8")
            print(f"Errors to read: {path}")
    else:
        print("No error lists for the test split: looking at test errors and then changing prompts would bias the result.")


if __name__ == "__main__":
    main()