"""Command-line interface for the AI Keyword Research Assistant.

Examples
--------
python main.py "machine learning"
python main.py "machine learning" "data science" --top 15 --clusters 5
python main.py "email marketing" --export --charts
python main.py --topic "We sell project management software for remote teams ..."
python main.py "seo" --competitor "seo audit, link building, backlinks checker"
"""

import argparse
import sys

from keyword_assistant import (KeywordResearchAssistant, export_to_csv,
                               export_to_excel, generate_report, save_charts)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="AI Keyword Research Assistant (AI-CM-006)")
    p.add_argument("seeds", nargs="*", help="one or more seed keywords")
    p.add_argument("--topic", help="free text; seed keywords are extracted with NLP")
    p.add_argument("--top", type=int, default=10, help="how many top keywords to show (default 10)")
    p.add_argument("--clusters", type=int, default=None, help="number of clusters (default: auto)")
    p.add_argument("--intent", choices=["informational", "commercial", "transactional", "navigational"],
                   help="only list top keywords of this intent")
    p.add_argument("--competitor", help="comma-separated competitor keywords, or free text")
    p.add_argument("--export", action="store_true", help="write output/keywords.csv and .xlsx")
    p.add_argument("--charts", action="store_true", help="save PNG charts to output/charts")
    p.add_argument("--outdir", default="output", help="output folder (default: output)")
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if not args.seeds and not args.topic:
        print("Provide at least one seed keyword or --topic.  See --help.")
        return 2

    assistant = KeywordResearchAssistant()
    print("AI Keyword Research Assistant")
    print("=" * 64)
    if args.topic:
        keywords = assistant.research_topic(args.topic)
        print(f"Seeds extracted from topic: {', '.join(assistant.seeds)}")
    else:
        keywords = assistant.research_keywords(args.seeds)
    print(f"Found {len(keywords)} keyword variations")

    assistant.cluster_keywords(args.clusters)
    print(generate_report(assistant, top_n=args.top))

    if args.intent:
        print(f"\nTop {args.top} {args.intent} keywords:")
        for kw in assistant.get_top_keywords(args.top, args.intent):
            print(f"  {kw['priority_score']:>5}  {kw['keyword']}")

    if args.competitor:
        comp = [c.strip() for c in args.competitor.split(",")] if "," in args.competitor else args.competitor
        gap = assistant.competitor_gap(comp)
        print("\nCOMPETITOR GAP ANALYSIS")
        print(f"  Competitor keywords: {gap['competitor_keywords']} | coverage: {gap['coverage_pct']}%")
        for g in gap["gaps"]:
            print(f"  GAP  {g['priority_score']:>5}  {g['keyword']}  ({g['intent']})")

    if args.export:
        print("\n" + export_to_csv(assistant, f"{args.outdir}/keywords.csv"))
        print(export_to_excel(assistant, f"{args.outdir}/keywords.xlsx"))
    if args.charts:
        for path in save_charts(assistant, f"{args.outdir}/charts"):
            print("Saved chart:", path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
