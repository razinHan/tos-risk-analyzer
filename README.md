# ToS Risk Analyzer

**Find the risky clauses in any Terms of Service, explained in plain English, with the evidence quoted.**

Millions of people accept Terms of Service without reading them, because they are long and written in legal language. ToS Risk Analyzer reads a ToS document for you, checks it for 12 kinds of risk, grades it from A to E and explains every risky clause in plain English, next to the exact sentence it came from.

## Results

Evaluated on the expert-annotated CLAUDETTE corpus of online Terms of Service:

| Measure | Result |
| --- | --- |
| Unfair clauses found by hybrid retrieval | 73.9%, while reading 69% of the text |
| Unfair clauses found by the agents (held-out test documents) | 78% |
| F1, three-agent pipeline vs a single prompt | 0.667 vs 0.540 |
| Agreement with legal experts on risk level (Cohen's kappa) | 0.737 |
| Readability of explanations (Flesch Reading Ease) | 63.1, vs 30.7 for the original clauses |

## How it works

```
document -> clean + chunk -> hybrid retrieval -> Scanner -> quote verifier -> Auditor -> Translator -> grade A-E
(PDF/TXT/HTML/URL)            (keyword + ChromaDB)  (Gemini)   (plain code)    (Gemini +    (Gemini)
                                                                               rubric + expert examples)
```

1. **Ingest.** Upload a PDF, TXT or HTML file, paste text, or give a link to a ToS web page. Text is extracted with PyMuPDF or trafilatura, cleaned and split into clause-aware chunks.
2. **Retrieve (RAG).** Hybrid search combines keyword search (scikit-learn) with `gemini-embedding-001` vectors stored in ChromaDB, to find the passages most likely to hold each risk category.
3. **Scanner agent.** Flags the risky sentences in those passages.
4. **Quote verifier.** Plain code rejects any quote that does not appear word for word in the document, so every warning is grounded in real text.
5. **Auditor agent.** Rates each clause High, Medium or Low against a rubric and similar clauses graded by legal experts.
6. **Translator agent.** Writes a plain-English warning with advice for each clause.
7. **Grade.** The document gets a grade from A (fair) to E (very serious concerns), set by its worst categories.

Every model call uses structured JSON output, so each step can be traced. The web app shows the grade, an overview by category and one card per risky clause, with a "Why the AI thinks this" box showing what each agent decided. A Compare page puts two or three services side by side.

## Risk categories

Nine unfair-clause categories from CLAUDETTE, plus three privacy checks:

| Category | What it means |
| --- | --- |
| Arbitration | Disputes must go to an arbitrator instead of a court |
| Unilateral change | The provider can change the terms or the service whenever it wants |
| Content removal | The provider can delete what you posted, at its discretion |
| Jurisdiction | Disputes must be brought in courts chosen by the provider |
| Choice of law | A law chosen by the provider governs the contract |
| Limitation of liability | The provider excludes or caps its responsibility for losses |
| Unilateral termination | The provider can close your account at any time, for any reason |
| Contract by using | Simply using the service counts as accepting the terms |
| Privacy included | Accepting the terms also accepts the privacy policy |
| Sharing or selling personal data | Your data can go to advertisers, partners or new owners |
| Tracking and profiling | Your activity, location or devices are tracked to profile you |
| Broad licence to your content | You grant wide rights to use or copy your posts |

## Tech stack

Python · Google Gemini (Google Gen AI SDK) · gemini-embedding-001 · ChromaDB · scikit-learn · Streamlit · PyMuPDF · trafilatura · Hugging Face datasets · pydantic · pytest

## Run it locally

Python 3.11 or newer.

```bash
git clone https://github.com/razinHan/tos-risk-analyzer.git
cd tos-risk-analyzer
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                   # Windows: copy .env.example .env
```

Put your own Gemini API key in `.env` (get one at https://aistudio.google.com/apikey). Never commit this file.

```bash
streamlit run app.py      # opens http://localhost:8501
python -m pytest          # offline tests, no API key needed
```

Saved analyses in `reports/` open instantly under "Saved analyses" and use no Gemini quota.

## Project layout

```
app.py          Streamlit web app
config.py       settings (override any of them in .env)
core/           ingestion, cleaning, chunking, embeddings, ChromaDB store, retrieval, agents, rubric, scoring
eval/           retrieval and agent evaluation against CLAUDETTE
scripts/        command-line tools: analyse, index, search, inspect, dataset checks
reports/        saved example analyses shown in the app
tests/          offline tests
```

More detail: [Developer guide](docs/DEVELOPMENT.md) for the evaluation and dataset workflow, and [DEPLOY.md](DEPLOY.md) for hosting on Streamlit Community Cloud.

## Limitations

- English only.
- Scanned or image-only PDFs are not supported, because they need OCR.
- The agent evaluation uses a small number of held-out test documents.

**This tool is not legal advice.** It helps you notice clauses worth reading closely. For a legal decision, consult a qualified lawyer.

## Acknowledgements

- The CLAUDETTE corpus of expert-annotated online Terms of Service (Lippi et al., 2019; Drawzeski et al., 2021), loaded from Hugging Face (`joelniklaus/online_terms_of_service`).

## Author

[github.com/razinHan](https://github.com/razinHan)

## Licence

The code is shared to show my work. No open-source licence is granted, so please ask before reusing it.
The CLAUDETTE data in `data/` is licensed CC BY-NC 2.5 by its authors (credited above).
The Terms of Service documents in `data/raw/` and `data/tos_samples/` belong to their companies and are included only as test inputs.
