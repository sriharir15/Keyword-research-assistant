"""Core engine of the AI Keyword Research Assistant (task AI-CM-006).

Pipeline
--------
seed(s) -> expansion -> intent classification -> metric estimation
        -> priority scoring -> TF-IDF + K-Means clustering -> report / export

All metrics (volume, difficulty, CPC, trend) are *estimates* produced by
deterministic heuristics, so the same keyword always gets the same numbers.
For production use, plug in a real data source (Google Keyword Planner,
Ahrefs, SEMrush) behind `estimate_metrics`.
"""

from __future__ import annotations

import hashlib
import math
import random
import re
from collections import Counter, defaultdict
from datetime import datetime
from typing import Dict, Iterable, List, Optional, Union

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, hstack
from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import silhouette_score

from . import config as cfg
from .nlp import extract_keywords, stem, stem_text, tokenize


# Function words that carry no topical meaning inside a keyword.
_FILLER = frozenset({"for", "to", "of", "is", "in", "the", "a", "an", "and", "or", "on"})
INTENT_FEATURE_WEIGHT = 0.8  # strength of intent vs. text similarity in clustering
INTENTS = ["informational", "commercial", "transactional", "navigational"]


def _rng(keyword: str, salt: str = "") -> random.Random:
    """Deterministic RNG derived from the keyword text."""
    digest = hashlib.md5((salt + keyword.lower()).encode("utf-8")).hexdigest()
    return random.Random(int(digest[:12], 16))


def _log_uniform(rng: random.Random, lo: float, hi: float) -> float:
    return math.exp(rng.uniform(math.log(lo), math.log(hi)))


class KeywordResearchAssistant:
    """Discover, analyse, cluster and prioritise keywords for SEO."""

    def __init__(self) -> None:
        self.keyword_database: List[dict] = []
        self.clusters: Dict[int, dict] = {}
        self.seeds: List[str] = []
        # Pre-compile whole-word regexes for every intent phrase.
        self._intent_regex = {
            intent: [
                (re.compile(r"\b" + re.escape(phrase) + r"\b"), weight)
                for phrase, weight in data["keywords"].items()
            ]
            for intent, data in cfg.INTENT_PATTERNS.items()
        }

    # ------------------------------------------------------------------
    # 1. Seed keyword expansion
    # ------------------------------------------------------------------
    def generate_keyword_variations(self, seed_keyword: str) -> List[dict]:
        """Generate keyword variations (prefix, suffix, long-tail, questions)."""
        seed = " ".join(tokenize(seed_keyword)) or seed_keyword.strip().lower()
        out: List[dict] = []
        seen = {seed}

        def add(keyword: str, modifier_type: str, modifier: str) -> None:
            if keyword not in seen:
                seen.add(keyword)
                out.append({"keyword": keyword, "modifier_type": modifier_type, "modifier": modifier})

        for category, mods in cfg.PREFIX_MODIFIERS.items():
            for mod in mods:
                add(f"{mod} {seed}", category, mod)
        for category, mods in cfg.SUFFIX_MODIFIERS.items():
            for mod in mods:
                add(f"{seed} {mod}", category, mod)
        for qword, templates in cfg.QUESTION_TEMPLATES.items():
            for tpl in templates:
                add(tpl.format(s=seed), "question", qword)
        return out

    # ------------------------------------------------------------------
    # 2. Search intent classification
    # ------------------------------------------------------------------
    def intent_scores(self, keyword: str) -> Dict[str, int]:
        text = keyword.lower()
        return {
            intent: sum(w for rx, w in rules if rx.search(text))
            for intent, rules in self._intent_regex.items()
        }

    def classify_intent(self, keyword: str, seed: Optional[str] = None) -> dict:
        """Classify the search intent of a keyword.

        If `seed` is given it is stripped first, so that a seed such as
        "price tracker" does not make every expansion transactional - the
        added modifier is what decides the intent.
        """
        text = keyword.lower()
        if seed and text != seed.lower() and seed.lower() in text:
            text = text.replace(seed.lower(), " ")
        scores = self.intent_scores(text)
        total = sum(scores.values())
        if total == 0:
            intent, confidence = "informational", 30  # default / low confidence
        else:
            intent = max(
                scores,
                key=lambda i: (scores[i], -cfg.INTENT_PRIORITY.index(i)),
            )
            share = scores[intent] / total
            strength = min(scores[intent] / 4, 1)
            confidence = round(100 * (0.5 * share + 0.5 * strength))
        return {
            "intent": intent,
            "confidence": confidence,
            "content_type": self.recommend_content_type(keyword, intent),
        }

    # ------------------------------------------------------------------
    # 3. Content type + SERP feature recommendation (bonus)
    # ------------------------------------------------------------------
    def recommend_content_type(self, keyword: str, intent: str) -> str:
        text = keyword.lower()
        for cue, content_type in cfg.CONTENT_TYPE_RULES:
            if re.search(r"\b" + re.escape(cue) + r"\b", text):
                return content_type
        return cfg.INTENT_PATTERNS[intent]["content_type"][0]

    def suggest_serp_features(self, keyword: str, intent: str) -> List[str]:
        text = keyword.lower()
        features: List[str] = []
        for cue, feats in cfg.SERP_FEATURES_BY_CUE.items():
            if re.search(r"\b" + re.escape(cue) + r"\b", text):
                features += feats
        features += cfg.SERP_FEATURES_BY_INTENT[intent]
        features = list(dict.fromkeys(features))
        if "Featured Snippet (Definition)" in features and "Featured Snippet" in features:
            features.remove("Featured Snippet")
        return features[:4]

    # ------------------------------------------------------------------
    # 4. Metric estimation (volume, difficulty, CPC)
    # ------------------------------------------------------------------
    def estimate_metrics(self, keyword: str, intent: Optional[str] = None) -> dict:
        """Estimate monthly search volume, difficulty (0-100) and CPC (USD).

        Heuristics (documented in README):
          * volume    - shorter keywords are broader -> higher volume range
          * difficulty- commercial/transactional keywords are more competed;
                        long-tail (4+ words) is ~20 points easier
          * cpc       - purchase-oriented intents carry higher CPC
        A keyword-seeded RNG adds natural variation while staying reproducible.
        """
        kw = keyword.lower()
        word_count = len(kw.split())
        intent = intent or self.classify_intent(kw)["intent"]
        rng = _rng(kw)

        lo, hi = cfg.VOLUME_RANGES[min(word_count, max(cfg.VOLUME_RANGES))]
        volume = _log_uniform(rng, lo, hi) * cfg.VOLUME_INTENT_FACTOR[intent]
        volume = max(10, int(round(volume, -1)))

        d_lo, d_hi = cfg.DIFFICULTY_RANGES[intent]
        difficulty = rng.randint(d_lo, d_hi)
        if word_count >= 4:
            difficulty = max(10, difficulty - 20)
        # high-volume terms attract more competition
        difficulty += int(round((math.log10(volume) - 3) * 3))
        difficulty = int(min(100, max(1, difficulty)))

        c_lo, c_hi = cfg.CPC_RANGES[intent]
        cpc = round(rng.uniform(c_lo, c_hi), 2)

        return {"search_volume": volume, "difficulty": difficulty, "cpc": cpc, "word_count": word_count}

    # ------------------------------------------------------------------
    # 5. Keyword trend analysis (bonus)
    # ------------------------------------------------------------------
    def get_trend_series(self, keyword: str, months: int = 12) -> List[int]:
        """Deterministic synthetic 12-month interest index (0-100).

        Combines a yearly growth slope, a seasonal sine wave and noise.
        Year-based / "latest" / "new" keywords get an upward slope.
        """
        kw = keyword.lower()
        rng = _rng(kw, "trend")
        slope = rng.uniform(-0.25, 0.45)
        if re.search(r"\b(20\d\d|latest|new|updated)\b", kw):
            slope = max(slope, 0.3)
        amp = rng.uniform(0.0, 0.25)
        phase = rng.uniform(0, 2 * math.pi)
        series = []
        for m in range(months):
            level = 1 + slope * (m / (months - 1)) + amp * math.sin(2 * math.pi * m / 12 + phase)
            level += rng.uniform(-0.05, 0.05)
            series.append(max(level, 0.05))
        top = max(series)
        return [int(round(100 * v / top)) for v in series]

    def analyze_trend(self, keyword: str) -> dict:
        series = self.get_trend_series(keyword)
        first, last = np.mean(series[:3]), np.mean(series[-3:])
        change = round(100 * (last - first) / max(first, 1), 1)
        direction = "rising" if change > 8 else "declining" if change < -8 else "stable"
        return {"trend": direction, "trend_change_pct": change}

    # ------------------------------------------------------------------
    # 6. Priority scoring
    # ------------------------------------------------------------------
    def calculate_priority_score(self, kd: dict) -> float:
        """Priority score 0-100 (higher = better opportunity).

            volume  (40) : log-scaled search volume (100 -> 0 pts, 200k -> 40 pts)
            ease    (40) : (100 - difficulty) / 100
            intent  (12) : business value of the intent (transactional highest)
            cpc      (8) : commercial value signal, capped at $10
        """
        w = cfg.PRIORITY_WEIGHTS
        vol_norm = (math.log10(max(kd["search_volume"], 1)) - 2) / (math.log10(200_000) - 2)
        vol_pts = w["volume"] * min(max(vol_norm, 0), 1)
        ease_pts = w["ease"] * (100 - kd["difficulty"]) / 100
        intent_pts = w["intent"] * cfg.INTENT_VALUE[kd["intent"]]
        cpc_pts = w["cpc"] * min(kd["cpc"] / 10, 1)
        return round(min(vol_pts + ease_pts + intent_pts + cpc_pts, 100), 1)

    @staticmethod
    def priority_tier(score: float) -> str:
        return "High" if score >= 55 else "Medium" if score >= 42 else "Low"

    # ------------------------------------------------------------------
    # Full analysis of one keyword
    # ------------------------------------------------------------------
    def analyze_keyword(self, keyword: str, seed: Optional[str] = None,
                        modifier_type: str = "custom", modifier: str = "") -> dict:
        keyword = keyword.lower().strip()
        intent_data = self.classify_intent(keyword, seed)
        metrics = self.estimate_metrics(keyword, intent_data["intent"])
        record = {
            "keyword": keyword,
            "seed": (seed or keyword).lower(),
            "modifier_type": modifier_type,
            "modifier": modifier,
            "intent": intent_data["intent"],
            "intent_confidence": intent_data["confidence"],
            "content_type": intent_data["content_type"],
            **metrics,
            **self.analyze_trend(keyword),
            "serp_features": ", ".join(self.suggest_serp_features(keyword, intent_data["intent"])),
        }
        record["priority_score"] = self.calculate_priority_score(record)
        record["priority_tier"] = self.priority_tier(record["priority_score"])
        return record

    # ------------------------------------------------------------------
    # Research entry points
    # ------------------------------------------------------------------
    def research_keywords(self, seed_keyword: Union[str, Iterable[str]],
                          extra_keywords: Optional[Iterable[str]] = None) -> List[dict]:
        """Complete keyword research for one or more seed keywords."""
        seeds = [seed_keyword] if isinstance(seed_keyword, str) else list(seed_keyword)
        seeds = [s.strip().lower() for s in seeds if s and s.strip()]
        if not seeds:
            raise ValueError("At least one non-empty seed keyword is required.")

        self.seeds = seeds
        results: Dict[str, dict] = {}
        for seed in seeds:
            seed = " ".join(tokenize(seed)) or seed
            entries = [{"keyword": seed, "modifier_type": "seed", "modifier": "none"}]
            entries += self.generate_keyword_variations(seed)
            for e in entries:
                if e["keyword"] not in results:
                    results[e["keyword"]] = self.analyze_keyword(
                        e["keyword"], seed, e["modifier_type"], e["modifier"])
        for kw in extra_keywords or []:
            kw = kw.strip().lower()
            if kw and kw not in results:
                results[kw] = self.analyze_keyword(kw, None, "custom", "")

        self.keyword_database = sorted(results.values(), key=lambda r: r["priority_score"], reverse=True)
        self.clusters = {}
        return self.keyword_database

    def research_topic(self, text: str, max_seeds: int = 3) -> List[dict]:
        """NLP entry point: extract seed keywords from free text, then research them."""
        seeds = extract_keywords(text, top_n=max_seeds)
        if not seeds:
            raise ValueError("Could not extract any keywords from the supplied text.")
        return self.research_keywords(seeds)

    # ------------------------------------------------------------------
    # 7. Clustering (TF-IDF + K-Means)
    # ------------------------------------------------------------------
    def _cluster_documents(self) -> List[str]:
        """Stemmed keyword text with the seed removed, so clusters reflect the
        *modifiers / sub-topics* rather than the (shared) seed words."""
        docs = []
        for rec in self.keyword_database:
            kw, seed = rec["keyword"], rec["seed"]
            rest = kw.replace(seed, " ") if seed in kw and kw != seed else kw
            tokens = [t for t in tokenize(rest) if t not in _FILLER]
            docs.append(" ".join(stem(t) for t in tokens) or "seed")
        return docs

    def cluster_keywords(self, n_clusters: Optional[int] = None, random_state: int = 42) -> Dict[int, dict]:
        """Group keywords with TF-IDF vectors and K-Means.

        If `n_clusters` is None the best k in 3..8 is chosen by silhouette score.
        Adds `cluster` and `cluster_label` to every keyword record.
        """
        if not self.keyword_database:
            raise ValueError("No keywords to cluster - run research_keywords() first.")

        docs = self._cluster_documents()
        n = len(docs)
        vectorizer = TfidfVectorizer(token_pattern=r"[a-z0-9]+")
        X_text = vectorizer.fit_transform(docs)
        terms = vectorizer.get_feature_names_out()
        # Cluster by topic AND intent: append a one-hot intent block to the TF-IDF matrix.
        intent_block = csr_matrix(
            [[INTENT_FEATURE_WEIGHT if r["intent"] == i else 0.0 for i in INTENTS]
             for r in self.keyword_database])
        X = hstack([X_text, intent_block]).tocsr()

        # map each stem back to a readable surface form
        surface: Dict[str, Counter] = defaultdict(Counter)
        for rec in self.keyword_database:
            for tok in tokenize(rec["keyword"]):
                surface[stem(tok)][tok] += 1
        readable = {s: c.most_common(1)[0][0] for s, c in surface.items()}

        if n < 3:
            k = 1
        elif n_clusters:
            k = max(1, min(n_clusters, n))
        else:
            best_k, best_score = 3, -1.0
            for cand in range(3, min(8, n - 1) + 1):
                labels = KMeans(n_clusters=cand, random_state=random_state, n_init=10).fit_predict(X)
                if len(set(labels)) < 2:
                    continue
                score = silhouette_score(X, labels)
                if score > best_score:
                    best_k, best_score = cand, score
            k = best_k

        km = KMeans(n_clusters=k, random_state=random_state, n_init=10)
        labels = km.fit_predict(X)

        groups: Dict[int, List[dict]] = defaultdict(list)
        for rec, lab in zip(self.keyword_database, labels):
            groups[int(lab)].append(rec)

        analysis: Dict[int, dict] = {}
        # number clusters by total volume (largest first) for stable, readable ids
        ordered = sorted(groups, key=lambda c: -sum(r["search_volume"] for r in groups[c]))
        for new_id, old_id in enumerate(ordered):
            members = groups[old_id]
            centroid = km.cluster_centers_[old_id][: len(terms)]
            top_terms = [readable.get(terms[i], terms[i]) for i in np.argsort(centroid)[::-1][:3] if centroid[i] > 0]
            dominant = Counter(r["intent"] for r in members).most_common(1)[0][0]
            label = f"{', '.join(top_terms) or 'general'} ({dominant})"
            for r in members:
                r["cluster"] = new_id + 1
                r["cluster_label"] = label
            analysis[new_id] = {
                "id": new_id + 1,
                "label": label,
                "dominant_intent": dominant,
                "keywords": sorted(members, key=lambda r: -r["priority_score"]),
                "count": len(members),
                "total_volume": int(sum(r["search_volume"] for r in members)),
                "avg_volume": round(sum(r["search_volume"] for r in members) / len(members)),
                "avg_difficulty": round(sum(r["difficulty"] for r in members) / len(members), 1),
                "avg_priority": round(sum(r["priority_score"] for r in members) / len(members), 1),
                "content_hub": Counter(r["content_type"] for r in members).most_common(1)[0][0],
            }
        self.clusters = analysis
        return analysis

    # ------------------------------------------------------------------
    # 8. Competitor keyword analysis (bonus)
    # ------------------------------------------------------------------
    def competitor_gap(self, competitor: Union[str, Iterable[str]], top_n: int = 15) -> dict:
        """Compare our keyword set with a competitor's.

        `competitor` is either a list of keywords or free text (e.g. a competitor
        page) from which keywords are extracted with NLP.
        Returns shared keywords and *gaps* (competitor keywords we do not cover),
        each gap scored with the same priority model.
        """
        if not self.keyword_database:
            raise ValueError("Run research_keywords() before competitor analysis.")
        if isinstance(competitor, str):
            comp = extract_keywords(competitor, top_n=40)
        else:
            comp = [c.strip().lower() for c in competitor if c and c.strip()]
        comp = list(dict.fromkeys(comp))

        ours = {stem_text(r["keyword"]) for r in self.keyword_database}
        shared, gaps = [], []
        for kw in comp:
            (shared if stem_text(kw) in ours else gaps).append(kw)
        gap_records = sorted(
            (self.analyze_keyword(k, None, "competitor", "gap") for k in gaps),
            key=lambda r: -r["priority_score"],
        )
        return {
            "competitor_keywords": len(comp),
            "shared": shared,
            "gaps": gap_records[:top_n],
            "coverage_pct": round(100 * len(shared) / len(comp), 1) if comp else 0.0,
        }

    # ------------------------------------------------------------------
    # Accessors
    # ------------------------------------------------------------------
    def get_top_keywords(self, n: int = 10, intent: Optional[str] = None) -> List[dict]:
        rows = self.keyword_database
        if intent:
            rows = [k for k in rows if k["intent"] == intent]
        return rows[:n]

    def to_dataframe(self) -> pd.DataFrame:
        return pd.DataFrame(self.keyword_database)

    def intent_distribution(self) -> Dict[str, int]:
        return dict(Counter(k["intent"] for k in self.keyword_database))

    def summary_stats(self) -> dict:
        n = len(self.keyword_database)
        if not n:
            return {}
        total = sum(k["search_volume"] for k in self.keyword_database)
        return {
            "total_keywords": n,
            "avg_difficulty": round(sum(k["difficulty"] for k in self.keyword_database) / n, 1),
            "total_volume": total,
            "avg_volume": total // n,
            "avg_priority": round(sum(k["priority_score"] for k in self.keyword_database) / n, 1),
            "generated": datetime.now().strftime("%B %d, %Y"),
        }
