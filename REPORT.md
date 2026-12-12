# Project Report - AI Keyword Research Assistant (AI-CM-006)

**Domain:** Content Creation & Marketing (SEO + AI) **Stack:** Python, NLTK, scikit-learn, pandas/NumPy, Flask, matplotlib

## 1. Objective
Build a system that turns one or more seed keywords into a prioritised, clustered keyword plan: which keywords to target, what search intent they carry, how hard they are to rank for, and what content to create for each.

## 2. Approach

| Stage | Method |
|---|---|
| Expansion | Modifier library (prefix / suffix / long-tail / year) plus natural question templates -> about 70 unique keywords per seed. NLP phrase extraction (`CountVectorizer` n-grams 1-3, stop-word filtering) derives seeds from free text. |
| Intent | Weighted, whole-word phrase rules for 4 intents with confidence = 50% score share + 50% signal strength. Seed words are stripped before classifying expansions. |
| Metrics | Deterministic heuristics: volume by word-count range x intent factor; difficulty by intent range, long-tail discount and volume penalty; CPC by intent; 12-month trend from slope + seasonality + noise. |
| Priority | `40 x log-volume + 40 x ease + 12 x intent value + 8 x CPC` (0-100); tiers High >= 55, Medium >= 42. |
| Clustering | Porter stemming -> TF-IDF -> append one-hot intent block -> K-Means; k chosen in 3..8 by silhouette score. |
| Bonus | Competitor gap (stem-matched), content-type and SERP-feature rules, trend direction, CSV/Excel export, 5 charts, Flask UI. |

## 3. Key design decisions
- **Whole-word matching.** The reference sample used substring tests (`'how' in 'show reel'`); regex word boundaries remove those false positives (covered by a unit test).
- **Reproducibility.** Metrics use an RNG seeded from the keyword text, so every run, test and export gives identical numbers - a prerequisite for meaningful tests and for stateless web exports.
- **Log-scaled volume** in the priority score. A linear cap (volume/1000) saturates for any keyword above 50k and makes mid-volume long-tail terms indistinguishable.
- **Intent as a clustering feature.** Text-only TF-IDF clustered by incidental words; adding intent gives clusters that map directly to content plans (blog hub, comparison hub, pricing/product hub, account pages).
- **No downloads required.** Only the rule-based Porter stemmer and an embedded stop-word list are used, so a fresh `pip install` runs immediately.

## 4. Results (seed = "machine learning")
- 72 keywords: 42 informational (58%), 13 commercial (18%), 12 transactional (17%), 5 navigational (7%).
- Average difficulty 42.3/100; average priority 48.1; 10 High / 53 Medium / 9 Low tier keywords.
- Auto-selected 4 clusters, aligned to content strategy: *learning/use/examples (informational, 42 kw)* -> blog & how-to hub; *price/deal/cost (transactional, 12)* -> product/pricing pages; *best/alternative/rating (commercial, 13)* -> listicles & comparisons; *login/official/dashboard (navigational, 5)* -> account pages.
- Top opportunity: *machine learning for marketers* (volume ~2.9k, difficulty 11, priority 60.7).
- Competitor gap demo found *deep learning* and *neural networks* as uncovered topics.

## 5. Testing
31 pytest tests cover expansion (uniqueness, all modifier types), intent classification (8 parametrised cases, substring safety, seed hijacking, defaults), metric determinism and ranges, priority monotonicity, clustering partitions / intent separation / fixed k, bonus features, NLP extraction, report/CSV/Excel/chart output and the Flask API. All pass.

## 6. Limitations and future work
Metrics are estimates, not live data - integrate Google Keyword Planner / Ahrefs / SEMrush APIs behind `estimate_metrics`. Replace rule-based intent with a zero-shot transformer, use sentence embeddings for semantic clustering, and pull real autocomplete / "People Also Ask" data for expansion.

## 7. Conclusion
The assistant meets all core requirements (expansion, intent, difficulty, volume, clustering, priority scoring) and six bonus features, with documented, tested, reproducible code and both CLI and web interfaces.
