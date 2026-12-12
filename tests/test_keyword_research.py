import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from keyword_assistant import (KeywordResearchAssistant, export_to_csv,  # noqa: E402
                               export_to_excel, generate_report, save_charts)
from keyword_assistant.nlp import extract_keywords, stem_text  # noqa: E402


@pytest.fixture(scope="module")
def ka():
    a = KeywordResearchAssistant()
    a.research_keywords("machine learning")
    a.cluster_keywords()
    return a


# ---------------- expansion ----------------
def test_expansion_has_all_modifier_types():
    variations = KeywordResearchAssistant().generate_keyword_variations("seo")
    types = {v["modifier_type"] for v in variations}
    assert {"informational", "commercial", "transactional", "navigational",
            "long_tail", "year_based", "question"} <= types
    keywords = [v["keyword"] for v in variations]
    assert len(keywords) == len(set(keywords)), "duplicates generated"
    assert "what is seo" in keywords and "seo for beginners" in keywords


def test_seed_is_first_class_keyword(ka):
    assert any(r["keyword"] == "machine learning" and r["modifier_type"] == "seed"
               for r in ka.keyword_database)


def test_empty_seed_rejected():
    with pytest.raises(ValueError):
        KeywordResearchAssistant().research_keywords("   ")


# ---------------- intent ----------------
@pytest.mark.parametrize("kw,expected", [
    ("how to learn python", "informational"),
    ("what is seo", "informational"),
    ("best crm software", "commercial"),
    ("hubspot vs salesforce", "commercial"),
    ("buy running shoes", "transactional"),
    ("notion pricing", "transactional"),
    ("gmail login", "navigational"),
    ("canva dashboard", "navigational"),
])
def test_intent_classification(kw, expected):
    assert KeywordResearchAssistant().classify_intent(kw)["intent"] == expected


def test_intent_uses_whole_words_not_substrings():
    # "show" contains "how", "shop" contains nothing: must not match substrings
    scores = KeywordResearchAssistant().intent_scores("show reel editor")
    assert scores["informational"] == 0


def test_unknown_defaults_to_informational_low_confidence():
    r = KeywordResearchAssistant().classify_intent("blue widgets")
    assert r["intent"] == "informational" and r["confidence"] <= 30


def test_seed_with_intent_word_does_not_hijack_expansions():
    a = KeywordResearchAssistant()
    assert a.classify_intent("price tracker", None)["intent"] == "transactional"
    assert a.classify_intent("how to learn price tracker", seed="price tracker")["intent"] == "informational"


# ---------------- metrics ----------------
def test_metrics_are_deterministic_and_in_range(ka):
    a = KeywordResearchAssistant()
    assert a.estimate_metrics("best crm tools") == a.estimate_metrics("best crm tools")
    for r in ka.keyword_database:
        assert 1 <= r["difficulty"] <= 100
        assert r["search_volume"] >= 10 and r["cpc"] > 0
        assert 0 <= r["priority_score"] <= 100
        assert r["priority_tier"] in ("High", "Medium", "Low")


def test_shorter_keywords_have_higher_volume_on_average():
    a = KeywordResearchAssistant()
    short = [a.estimate_metrics(f"term{i} x", "informational")["search_volume"] for i in range(50)]
    long_ = [a.estimate_metrics(f"term{i} a b c d", "informational")["search_volume"] for i in range(50)]
    assert sum(short) / 50 > sum(long_) / 50


# ---------------- priority ----------------
def test_priority_rewards_volume_and_ease():
    a = KeywordResearchAssistant()
    base = dict(search_volume=5000, difficulty=50, cpc=2.0, intent="informational")
    assert a.calculate_priority_score({**base, "search_volume": 50000}) > a.calculate_priority_score(base)
    assert a.calculate_priority_score({**base, "difficulty": 20}) > a.calculate_priority_score(base)
    assert a.calculate_priority_score({**base, "intent": "transactional"}) > a.calculate_priority_score(base)


def test_results_sorted_by_priority(ka):
    scores = [r["priority_score"] for r in ka.keyword_database]
    assert scores == sorted(scores, reverse=True)


# ---------------- clustering ----------------
def test_clustering_partitions_all_keywords(ka):
    assert sum(c["count"] for c in ka.clusters.values()) == len(ka.keyword_database)
    assert all("cluster" in r and r["cluster_label"] for r in ka.keyword_database)


def test_clustering_separates_intents(ka):
    # transactional price/cost keywords should not share a cluster with login pages
    cluster_of = {r["keyword"]: r["cluster"] for r in ka.keyword_database}
    assert cluster_of["machine learning pricing"] != cluster_of["machine learning login"]


def test_fixed_cluster_count():
    a = KeywordResearchAssistant()
    a.research_keywords("email marketing")
    assert len(a.cluster_keywords(5)) == 5


def test_cluster_before_research_raises():
    with pytest.raises(ValueError):
        KeywordResearchAssistant().cluster_keywords()


# ---------------- bonus features ----------------
def test_content_type_and_serp(ka):
    a = KeywordResearchAssistant()
    assert a.recommend_content_type("how to bake bread", "informational") == "How-to Guide"
    assert a.recommend_content_type("notion vs obsidian", "commercial") == "Comparison Page"
    assert "Local Pack" in a.suggest_serp_features("plumber near me", "transactional")


def test_year_keywords_trend_up():
    a = KeywordResearchAssistant()
    assert a.analyze_trend("seo trends 2027")["trend"] == "rising"
    assert len(a.get_trend_series("anything")) == 12


def test_multiple_seeds_and_topic_extraction():
    a = KeywordResearchAssistant()
    a.research_keywords(["seo", "content marketing"])
    assert {r["seed"] for r in a.keyword_database} == {"seo", "content marketing"}
    b = KeywordResearchAssistant()
    b.research_topic("Project management software helps remote teams. Project management software tracks tasks.")
    assert "project management" in " ".join(b.seeds)


def test_competitor_gap(ka):
    gap = ka.competitor_gap(["machine learning tutorial", "quantum computing"])
    assert gap["shared"] == ["machine learning tutorial"]
    assert [g["keyword"] for g in gap["gaps"]] == ["quantum computing"]
    assert gap["coverage_pct"] == 50.0


# ---------------- nlp ----------------
def test_extract_keywords_prefers_phrases():
    kws = extract_keywords("Machine learning models. Machine learning pipelines. The machine learning team.")
    assert kws[0] == "machine learning"
    assert extract_keywords("") == []


def test_stemming_matches_inflections():
    assert stem_text("learning tutorials") == stem_text("learn tutorial")


# ---------------- reporting / export ----------------
def test_report_contents(ka):
    rep = generate_report(ka)
    for needle in ("KEYWORD RESEARCH REPORT", "SEARCH INTENT DISTRIBUTION", "TOP 10", "KEYWORD CLUSTERS"):
        assert needle in rep


def test_exports_and_charts(ka, tmp_path):
    import pandas as pd
    csv = tmp_path / "k.csv"
    xlsx = tmp_path / "k.xlsx"
    assert "Exported" in export_to_csv(ka, str(csv))
    assert "Exported" in export_to_excel(ka, str(xlsx))
    df = pd.read_csv(csv)
    assert len(df) == len(ka.keyword_database) and "priority_score" in df.columns
    assert set(pd.ExcelFile(xlsx).sheet_names) == {"Keywords", "Clusters", "Intent Summary"}
    charts = save_charts(ka, str(tmp_path / "charts"))
    assert len(charts) == 5 and all(os.path.getsize(p) > 1000 for p in charts)


# ---------------- web app ----------------
def test_flask_api():
    from app import app
    client = app.test_client()
    assert client.get("/").status_code == 200
    assert client.post("/api/research", json={}).status_code == 400
    r = client.post("/api/research", json={"seeds": "seo", "competitor": "link building, seo audit"})
    assert r.status_code == 200
    body = r.get_json()
    assert body["stats"]["total_keywords"] > 50 and body["competitor"] is not None
    assert client.get("/export/csv?seeds=seo").mimetype == "text/csv"
    assert client.get("/export/xlsx?seeds=seo").status_code == 200
    assert client.get("/export/pdf?seeds=seo").status_code == 404
