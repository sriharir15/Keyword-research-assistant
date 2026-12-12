# AI Keyword Research Assistant

> **Task AI-CM-006** - Free Online AI & Data Science Internship (Data Alcott Systems)
> Task link: https://www.freeinternships.in/ai-data-science-internship/online-ai-data-science-internship-keyword-research-assistant-ai-cm-006.php

An NLP + data-analysis system that **discovers, analyses and prioritises SEO keywords** from one or more seed terms (or a free-text topic description). It classifies search intent, estimates volume / difficulty / CPC / trend, scores each keyword, clusters related keywords, recommends content types and SERP features, finds competitor gaps, and exports everything to CSV / Excel. A Flask web interface and a CLI are included.

![web ui](screenshots/web_ui_keywords_table.jpg)

## Features

| Required (core) | Bonus |
|---|---|
| Seed keyword expansion (prefix, suffix, long-tail, year, question templates) | Competitor keyword gap analysis |
| Search-intent classification (informational / commercial / transactional / navigational) with confidence | Content-type recommendation |
| Keyword difficulty scoring | SERP-feature suggestions |
| Search-volume estimation (+ CPC) | 12-month keyword trend analysis |
| Keyword clustering (TF-IDF + K-Means, auto-k via silhouette) | Export to CSV **and** Excel (3 sheets) |
| Priority scoring (0-100) with High / Medium / Low tiers | Flask web interface + 5 matplotlib charts |
| Text report generation | NLP keyword extraction from free text (`--topic`) |

## Setup

```bash
git clone <your-repo-url>
cd <repo>
python -m venv .venv && .venv\Scripts\activate      # Windows  (source .venv/bin/activate on macOS/Linux)
pip install -r requirements.txt
```

Python 3.9+ is required (developed on 3.12). No NLTK corpus downloads are needed - only the rule-based Porter stemmer is used.

## Usage

### Command line

```bash
python main.py "machine learning"                         # full report in the terminal
python main.py "machine learning" "data science" --top 15 # several seeds at once
python main.py "email marketing" --clusters 5 --export --charts
python main.py --topic "We sell project management software for remote teams ..."
python main.py "seo" --competitor "seo audit, link building, backlink checker"
python main.py "crm" --intent transactional --top 5
```

Outputs are written to `output/` (`keywords.csv`, `keywords.xlsx`, `charts/*.png`). A captured run is in [`output/sample_run.txt`](output/sample_run.txt).

### Web interface

```bash
python app.py        # open http://127.0.0.1:5000
```

Enter seeds (or a topic), optionally a number of clusters and competitor keywords. The page shows summary stats, the intent distribution, a sortable / filterable keyword table (with trend sparklines), clusters, competitor gaps, and CSV / Excel download buttons.

### As a library

```python
from keyword_assistant import KeywordResearchAssistant, generate_report, export_to_csv

ka = KeywordResearchAssistant()
ka.research_keywords("machine learning")      # or a list of seeds
ka.cluster_keywords()                         # n_clusters=None -> auto (silhouette)
print(generate_report(ka))
print(ka.get_top_keywords(5, intent="commercial"))
export_to_csv(ka, "output/keywords.csv")
```

### Tests

```bash
python -m pytest -q        # 31 tests
```

## How it works

```
seed(s) -> expansion -> intent classification -> metric estimation -> priority score
                                                                   -> TF-IDF + K-Means clusters -> report / CSV / Excel / UI
```

1. **Expansion** - ~70 variations per seed from a modifier library (`keyword_assistant/config.py`): informational / commercial / transactional / navigational prefixes and suffixes, long-tail phrases, year-based terms, and natural question templates ("what is X", "how does X work", ...).
2. **Intent** - weighted phrase rules matched on **whole words** (so "show" never triggers "how"). The highest-scoring intent wins; ties are broken transactional > commercial > navigational > informational; no match defaults to informational with low confidence. For expansions the seed is stripped first, so a seed like *"price tracker"* does not make every variation transactional.
3. **Metrics** (heuristic estimates, deterministic per keyword via a keyword-seeded RNG, so results are reproducible):
   - *Volume*: range by word count (1 word 50k-200k ... 5+ words 100-1.5k), log-uniform within the range, scaled by intent (navigational 0.5x ... informational 1x).
   - *Difficulty (0-100)*: range by intent (transactional 60-90, commercial 50-80, informational 20-60, navigational 10-40); long-tail (4+ words) is 20 points easier; high-volume terms get a small penalty.
   - *CPC*: range by intent (transactional $2-10 ... navigational $0.1-1).
   - *Trend*: 12-month index = growth slope + seasonal sine wave + noise; year / "latest" / "new" keywords trend up. Classified rising / stable / declining by first-3 vs last-3 month average.
4. **Priority score (0-100)** - `40 x log-scaled volume + 40 x (100 - difficulty)/100 + 12 x intent value + 8 x min(CPC/10, 1)`. Tiers: **High >= 55**, **Medium >= 42**, otherwise **Low**.
5. **Clustering** - keywords (with the shared seed removed and stop-words dropped) are stemmed, vectorised with TF-IDF, a one-hot *intent* block is appended so clusters group by **topic and intent**, and K-Means groups them. If `n_clusters` is not given, k in 3..8 is chosen by silhouette score. Each cluster gets a readable label, totals, a dominant intent and a suggested content hub.
6. **Competitor gap** - competitor keywords (a list, or text from which phrases are extracted) are matched against ours after stemming; unmatched ones are scored with the same model and ranked.

## Project structure

```
keyword_assistant/
  config.py       modifier library, intent patterns, content/SERP rules, ranges, weights
  nlp.py          tokenizer, stop-words, Porter stemming, keyword extraction
  assistant.py    KeywordResearchAssistant (expansion, intent, metrics, scoring, clustering, competitor gap)
  reporting.py    text report, CSV/Excel export, matplotlib charts
main.py           command-line interface
app.py            Flask web interface        templates/index.html
tests/            pytest suite (31 tests)
output/           sample CSV / Excel / charts / captured run
screenshots/      web UI and chart screenshots
REPORT.md         1-2 page project report
```

## Limitations

- Volume, difficulty, CPC and trend are **estimates from heuristics, not real search data**. To use real numbers, replace `KeywordResearchAssistant.estimate_metrics` / `get_trend_series` with a call to Google Keyword Planner, Ahrefs or SEMrush.
- Intent classification is rule-based; ambiguous keywords fall back to informational with low confidence. A transformer / zero-shot classifier would be the natural next step.
- Seed expansion is template-driven, so some combinations are less natural than real query data (e.g. "machine learning login").

## Task requirements checklist

- [x] Keyword expansion, intent classification, metrics estimation, clustering, priority scoring
- [x] Report generation, CSV export (+ Excel)
- [x] Bonus: competitor analysis, content-type recommendation, SERP features, trend analysis, Flask UI
- [x] Documented code, README, project report ([REPORT.md](REPORT.md)), screenshots

Task: https://www.freeinternships.in/ai-data-science-internship/online-ai-data-science-internship-keyword-research-assistant-ai-cm-006.php
