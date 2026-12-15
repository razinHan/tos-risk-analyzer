# Developer guide

This stage turns any ToS into clean, clause-aware chunks, stores them in ChromaDB, and
retrieves the top-k chunks for each red-flag category. It also includes the script that
measures how well that works against expert labels.

```
document ──► ingest.py ──► cleaning.py ──► chunking.py ──► embeddings.py ──► store.py ──► retriever.py
 (PDF/URL/text)  pages      clean text      chunks + pages     vectors        ChromaDB     top-k per category
```

## 1. Set up (once)

```bash
cd tos-risk-analyzer
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env                 # macOS/Linux: cp .env.example .env
```

Put your Gemini API key in `.env`. Then check that everything works:

```bash
python -m pytest            # 18 tests, all should pass, no API key needed
```

## 2. Prepare your 24 documents (one-time dataset curation)

Keep your original collected files in `data/raw/` and never edit them. Everything the system
reads is produced from them by the same two steps.

1. **Split** every raw file into its terms and its privacy policy, dropping website text:
   ```bash
   python scripts/split_all.py
   ```
   It finds each document's title line itself, writes `data/tos_samples/<site>_terms.txt` and
   `<site>_privacy.txt`, prints one line per site, and saves the details to `data/split_log.csv`.
   For any site whose line is not `OK`, copy the command it prints, or fix it by hand:
   ```bash
   python scripts/split_document.py "data/raw/X (Twitter).pdf" --list-headings
   python scripts/split_document.py "data/raw/X (Twitter).pdf" --site x --part terms="<title line>" --part privacy="<title line>"
   ```
   You do **not** clean text by hand: the system cleans every file, including user uploads.
2. **Record** where each document came from:
   ```bash
   python scripts/check_dataset.py --init-manifest
   ```
   Open `data/manifest.csv` in Excel and fill in `source_url`, `accessed_date` (YYYY-MM-DD) and
   `capture_method` (`copied_text`, `save_as_pdf` or `url`). Add the ToS;DR service id, grade
   and the date you checked it, for the ToS;DR comparison. Save as CSV.
3. **Check** until every file says READY:
   ```bash
   python scripts/check_dataset.py
   ```
4. **Freeze** the dataset: once evaluation starts, do not change these files. If a site updates
   its terms, keep the version you collected; the accessed date says which version you analysed.

For new captures, use Chrome's print window with the printer set to **Save as PDF**.
"Microsoft Print to PDF" saves pages as pictures, so the system finds no text in them.

## 3. Check cleaning and chunking (no API key needed)

```bash
python scripts/inspect_document.py data/tos_samples
```

This prints one line per document and writes `reports/<doc>_cleaned.txt` and `reports/<doc>_chunks.txt`.
Open three or four of them and check:

| Look for | If you see it |
| --- | --- |
| Menus, cookie banners or "Share / Print" lines still there | Add the line to `_BOILERPLATE` in `core/cleaning.py` |
| Legal sentences missing (see "removed lines" at the end of the cleaned file) | Tell me which line; the pattern needs narrowing |
| Two sentences glued together, or one sentence split across chunks | Send me the file and the line |
| A document under ~800 words | The copy may be incomplete; recheck the source page |

## 4. Measure retrieval

The ground truth is the English part of the CLAUDETTE corpus on Hugging Face
(`joelniklaus/online_terms_of_service`): sentences from real ToS, labelled by legal experts
into the nine categories and graded clearly fair, potentially unfair or clearly unfair.
It downloads automatically on first run.

```bash
# compare keyword, Gemini and hybrid retrieval at two chunk sizes (Gemini part takes ~20-40 min, resumable)
python -m eval.run_retrieval --embedder lexical gemini hybrid --chunk-tokens 150 300

# draw the two retrieval figures from the newest results
python -m eval.plot_retrieval
```

**Free-tier quota.** Gemini's free tier has a per-minute and a per-day limit, per Google Cloud project
(a second key in the same project shares it). If the daily limit runs out, the run stops with a
message saying when it resets (midnight Pacific time = 4 pm in Malaysia); everything embedded so
far is saved, so the same command continues from there. Meanwhile, `local` and `hybrid-local` use a
free model on your laptop with no limits (`pip install sentence-transformers` first, about 1 GB):

```bash
python -m eval.run_retrieval --embedder local hybrid-local --chunk-tokens 150 300
```

Each run writes CSV files and a Markdown table to `eval/results/`. The columns you report:

- **Micro recall**: of all expert-flagged unfair sentences, the share that retrieval brought back.
- **Random baseline**: what randomly chosen chunks of the same size would find for each category.
  **Lift** = recall / baseline: how many times better than chance retrieval is. This is the fair
  quality measure, because a bigger k always finds more.
- **Coverage (all categories)**: share of each document the Scanner will read once every category's
  chunks are combined: the cost side.
- **Per-category recall**: shows which red flags are hard to find, so you can improve their queries
  in `core/taxonomy.py` and measure again. Log each change: that log is your iteration evidence.

## 5. Index your own documents and try retrieval

```bash
python scripts/index_documents.py data/tos_samples
python scripts/search.py tiktok_terms                                   # every category
python scripts/search.py tiktok_terms --category ter ltd
python scripts/search.py tiktok_terms --query "they can delete my account"
```

Use `--embedder local` to run everything offline after `pip install sentence-transformers`.

## Settings

All settings live in `config.py` and can be overridden in `.env`. Defaults: 300-token chunks,
15% overlap, top 5 per category, `gemini-embedding-001` at 768 dimensions. Keep the same
settings for every reported run and record them with the results.

## Project layout

```
config.py              settings
core/ingest.py         PDF / URL / text loading, page tracking
core/cleaning.py       automatic cleaning
core/chunking.py       clause-aware chunking with overlap
core/taxonomy.py       9 CLAUDETTE categories + 3 privacy extras, with retrieval queries
core/embeddings.py     gemini / local / lexical embedders, on-disk cache
core/store.py          ChromaDB (persistent) and in-memory store
core/retriever.py      per-category top-k retrieval
core/rag.py            one-call pipeline used by scripts and, later, the app
eval/claudette.py      rebuilds expert-labelled documents with exact gold offsets
eval/run_retrieval.py  recall at k, coverage, per-category tables
scripts/               inspect, index and search tools
tests/                 offline tests
```

## 6. The agents (Objective 2)

```
retrieved passages -> Scanner -> quote verifier -> Auditor -> Translator -> grade A-E -> report
                      (Gemini)   (plain code)      (Gemini +   (Gemini)
                                                   rubric + expert examples)
```

**Once:** build the Auditor's expert examples from the CLAUDETTE training split:

```bash
python scripts/build_reference_kb.py
```

**Analyse a document** (keyword retrieval needs no embedding quota):

```bash
python scripts/analyze.py data/tos_samples/github_terms.txt --embedder lexical
```

Open `reports/github_terms_report.md` to read the result. Every risky clause shows the exact quote,
page and section, risk level, the rubric rule applied, the Auditor's reason, the expert examples
it was compared with, and the plain-English warning. Variants to compare:

| Command option | What it runs |
| --- | --- |
| (none) | 3 agents: Scanner, Auditor, Translator |
| `--mode 2` | 2 agents: Auditor and Translator in one call |
| `--mode 1` | single-prompt baseline: whole document, one call, no rubric |
| `--full-scan` | the Scanner reads every passage instead of only retrieved ones |

**Model and cost.** The default model is `gemini-3.8-flash` (set `TOS_LLM_MODEL` in `.env` to change it).
A typical document takes 3-6 Gemini calls. Every answer is saved, so re-running the same document
with the same settings is instant and uses no quota, and results stay exactly repeatable.
If the daily free quota runs out, the run stops and says when it resets; re-run the same command after.

**Rubric and prompts:** the rubric table is printed by
`python -c "from core.rubric import as_markdown_table; print(as_markdown_table())"`, and every prompt
is in `core/agents/prompts.py`.

## 7. Measure the agents

The system runs on CLAUDETTE documents it has never seen, and every finding is compared with the
legal experts' sentence labels. Expert examples come from the training split only, so the Auditor
is never shown the answers (the script checks this).

```bash
# while developing (Tumblr, Uber): run as often as you like
python -m eval.run_agents

# only some set-ups, or one document
python -m eval.run_agents --configs 3-agent 1-prompt --companies Uber

# FINAL test numbers (Weebly, Yelp, Zynga): once, after prompts and settings are frozen
python -m eval.run_agents --split test
```

Set-ups compared: `3-agent` (proposed system), `2-agent`, `1-prompt` (baseline, no RAG) and
`3-agent-full` (3 agents, Scanner reads everything). The tables (`eval/results/agents_<split>_<time>.md`)
give detection precision/recall/F1, risk-level agreement (accuracy, Cohen's kappa), grade agreement,
why clauses were missed (retrieval / Scanner / wrong category / rated Low), rejected quotes,
readability and Gemini calls. Each document's report is kept in `eval/results/agents/<split>/`.

All four set-ups on the validation split take roughly 40-60 Gemini calls the first time; re-runs are
free (cached). If the daily quota stops the run, run the same command after the reset.

**Before changing a prompt because of one document**, check how the experts label that wording:

```bash
python -m eval.search_gold "as is"
```
(searches the training and validation splits only; the test split stays unseen)

## 8. The web app

```bash
pip install -r requirements.txt      # adds Streamlit
streamlit run app.py                 # opens http://localhost:8501 in your browser
```

It has three main screens:

1. **Input**: drag and drop a PDF/TXT/HTML file, paste text, give a link, or open a saved analysis.
2. **Processing**: your document on the left, the agents' progress on the right.
3. **Results**: grade A-E, overview by category, and one card per risky clause. Each card has
   the clause boxed in its context on the left, and on the right the "Why the AI thinks this" box:
   ① what the Scanner found, ② how the Auditor scored it (rule, reason, expert examples),
   ③ what the Translator says. A second tab shows the whole document with every clause marked.

Also a **Compare** page (2-3 services side by side) and an **About** page (how it works, grade
scale, categories, rubric, limits). Advanced settings in the sidebar switch agents and retrieval.

Every analysis is saved in `reports/` and opens instantly under "Saved analyses". Reports made with
`scripts/analyze.py` appear there too, so open a saved analysis for demonstrations: it uses no Gemini quota.

### Online version

The app can run on Streamlit Community Cloud (free) so it opens on any phone or computer.
Step-by-step guide: [DEPLOY.md](../DEPLOY.md). The API key goes in the app's Secrets, never in the code.
If the secret `TOS_APP_PASSCODE` is set, new analyses need that passcode, while saved analyses stay open to all.
