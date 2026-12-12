"""Report generation, CSV/Excel export and charts."""

from __future__ import annotations

import os
from typing import List

import matplotlib

matplotlib.use("Agg")  # headless backend - works without a display
import matplotlib.pyplot as plt  # noqa: E402

from .assistant import KeywordResearchAssistant  # noqa: E402

INTENT_COLORS = {
    "informational": "#3b82f6",
    "commercial": "#f59e0b",
    "transactional": "#10b981",
    "navigational": "#8b5cf6",
}

EXPORT_COLUMNS = [
    "keyword", "seed", "modifier_type", "intent", "intent_confidence", "content_type",
    "search_volume", "difficulty", "cpc", "word_count", "trend", "trend_change_pct",
    "serp_features", "priority_score", "priority_tier", "cluster", "cluster_label",
]


# ----------------------------------------------------------------------
# Text report
# ----------------------------------------------------------------------
def generate_report(assistant: KeywordResearchAssistant, seed_keyword: str | None = None, top_n: int = 10) -> str:
    if not assistant.keyword_database:
        return "No keywords researched yet."
    stats = assistant.summary_stats()
    seed_keyword = seed_keyword or ", ".join(assistant.seeds)
    line = "=" * 64
    out: List[str] = [
        line, "KEYWORD RESEARCH REPORT", line, "",
        f"Seed keyword(s) : {seed_keyword}",
        f"Generated       : {stats['generated']}", "",
        "OVERALL STATISTICS",
        f"  Total keywords       : {stats['total_keywords']}",
        f"  Average difficulty   : {stats['avg_difficulty']}/100",
        f"  Total search volume  : {stats['total_volume']:,}",
        f"  Average volume       : {stats['avg_volume']:,}",
        f"  Average priority     : {stats['avg_priority']}/100", "",
        "SEARCH INTENT DISTRIBUTION",
    ]
    n = stats["total_keywords"]
    for intent, count in sorted(assistant.intent_distribution().items(), key=lambda x: -x[1]):
        out.append(f"  {intent.title():<15}: {count:>3} ({100 * count / n:.1f}%)")

    out += ["", f"TOP {top_n} PRIORITY KEYWORDS"]
    for i, kw in enumerate(assistant.get_top_keywords(top_n), 1):
        out += [
            f"{i:>2}. {kw['keyword']}",
            f"    Volume: {kw['search_volume']:,}/mo | Difficulty: {kw['difficulty']}/100 | CPC: ${kw['cpc']}",
            f"    Intent: {kw['intent'].title()} ({kw['intent_confidence']}%) | Content: {kw['content_type']}",
            f"    Trend: {kw['trend']} ({kw['trend_change_pct']:+}%) | SERP: {kw['serp_features']}",
            f"    Priority: {kw['priority_score']}/100 [{kw['priority_tier']}]",
        ]

    if assistant.clusters:
        out += ["", "KEYWORD CLUSTERS"]
        for c in assistant.clusters.values():
            out += [
                f"  Cluster {c['id']}: {c['label']}  - {c['count']} keywords",
                f"    Total volume: {c['total_volume']:,} | Avg difficulty: {c['avg_difficulty']} "
                f"| Avg priority: {c['avg_priority']} | Suggested content: {c['content_hub']}",
                "    e.g. " + "; ".join(k["keyword"] for k in c["keywords"][:3]),
            ]

    out += [
        "", "RECOMMENDATIONS",
        "  * Start with 'High' tier keywords (priority >= 55): best volume/difficulty balance.",
        "  * Use informational keywords for blog/how-to content that builds topical authority.",
        "  * Map commercial keywords to comparison/review pages and transactional ones to product pages.",
        "  * Build one pillar page per cluster and link the supporting keywords to it.",
        "  * Prioritise 'rising' trend keywords; refresh year-based content every year.",
        "", "NOTE: volume / difficulty / CPC / trend are heuristic estimates, not live search data.",
    ]
    return "\n".join(out)


# ----------------------------------------------------------------------
# Export
# ----------------------------------------------------------------------
def _frame(assistant: KeywordResearchAssistant):
    df = assistant.to_dataframe()
    cols = [c for c in EXPORT_COLUMNS if c in df.columns]
    return df[cols]


def export_to_csv(assistant: KeywordResearchAssistant, filename: str = "output/keywords.csv") -> str:
    if not assistant.keyword_database:
        return "No keywords to export"
    os.makedirs(os.path.dirname(filename) or ".", exist_ok=True)
    df = _frame(assistant)
    df.to_csv(filename, index=False)
    return f"Exported {len(df)} keywords to {filename}"


def export_to_excel(assistant: KeywordResearchAssistant, filename: str = "output/keywords.xlsx") -> str:
    """Excel workbook with sheets: Keywords, Clusters, Intent Summary."""
    import pandas as pd

    if not assistant.keyword_database:
        return "No keywords to export"
    os.makedirs(os.path.dirname(filename) or ".", exist_ok=True)
    df = _frame(assistant)
    with pd.ExcelWriter(filename, engine="openpyxl") as xl:
        df.to_excel(xl, sheet_name="Keywords", index=False)
        if assistant.clusters:
            rows = [{k: v for k, v in c.items() if k != "keywords"} for c in assistant.clusters.values()]
            pd.DataFrame(rows).to_excel(xl, sheet_name="Clusters", index=False)
        intent = (
            df.groupby("intent")
            .agg(keywords=("keyword", "count"), avg_volume=("search_volume", "mean"),
                 avg_difficulty=("difficulty", "mean"), avg_priority=("priority_score", "mean"))
            .round(1).reset_index()
        )
        intent.to_excel(xl, sheet_name="Intent Summary", index=False)
        for ws in xl.sheets.values():  # readable column widths
            for col in ws.columns:
                width = max(len(str(c.value)) if c.value is not None else 0 for c in col)
                ws.column_dimensions[col[0].column_letter].width = min(width + 2, 45)
    return f"Exported {len(df)} keywords to {filename}"


# ----------------------------------------------------------------------
# Charts
# ----------------------------------------------------------------------
def save_charts(assistant: KeywordResearchAssistant, outdir: str = "output/charts") -> List[str]:
    """Save 4 PNG charts and return their paths."""
    if not assistant.keyword_database:
        return []
    os.makedirs(outdir, exist_ok=True)
    df = assistant.to_dataframe()
    paths: List[str] = []

    # 1) intent distribution
    fig, ax = plt.subplots(figsize=(7, 4.2))
    counts = df["intent"].value_counts()
    ax.bar(counts.index, counts.values, color=[INTENT_COLORS[i] for i in counts.index])
    ax.set_title("Search Intent Distribution")
    ax.set_ylabel("Keywords")
    for i, v in enumerate(counts.values):
        ax.text(i, v + 0.3, str(v), ha="center")
    paths.append(_save(fig, outdir, "intent_distribution.png"))

    # 2) top priority keywords
    top = df.nlargest(15, "priority_score").iloc[::-1]
    fig, ax = plt.subplots(figsize=(9, 5.5))
    ax.barh(top["keyword"], top["priority_score"], color=[INTENT_COLORS[i] for i in top["intent"]])
    ax.set_title("Top 15 Keywords by Priority Score")
    ax.set_xlabel("Priority score (0-100)")
    paths.append(_save(fig, outdir, "top_priority_keywords.png"))

    # 3) volume vs difficulty
    fig, ax = plt.subplots(figsize=(8, 5.2))
    for intent, grp in df.groupby("intent"):
        ax.scatter(grp["difficulty"], grp["search_volume"], s=18 + grp["priority_score"] * 2.5,
                   alpha=0.65, label=intent, color=INTENT_COLORS[intent])
    ax.set_yscale("log")
    ax.set_xlabel("Keyword difficulty")
    ax.set_ylabel("Estimated monthly volume (log)")
    ax.set_title("Volume vs Difficulty (bubble size = priority)")
    ax.legend()
    paths.append(_save(fig, outdir, "volume_vs_difficulty.png"))

    # 4) clusters
    if assistant.clusters:
        cl = list(assistant.clusters.values())
        fig, ax = plt.subplots(figsize=(9, 5))
        ax.barh([f"C{c['id']}: {c['label']}" for c in cl][::-1], [c["total_volume"] for c in cl][::-1],
                color="#6366f1")
        ax.set_title("Keyword Clusters by Total Search Volume")
        ax.set_xlabel("Total monthly volume")
        paths.append(_save(fig, outdir, "clusters.png"))

    # 5) trend lines of top 5
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for rec in assistant.get_top_keywords(5):
        ax.plot(range(1, 13), assistant.get_trend_series(rec["keyword"]), marker="o", ms=3, label=rec["keyword"])
    ax.set_title("12-Month Trend Index - Top 5 Keywords")
    ax.set_xlabel("Month")
    ax.set_ylabel("Interest index")
    ax.legend(fontsize=7)
    paths.append(_save(fig, outdir, "trends.png"))
    return paths


def _save(fig, outdir: str, name: str) -> str:
    path = os.path.join(outdir, name)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return path
