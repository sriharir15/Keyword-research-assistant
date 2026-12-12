"""Flask web interface for the AI Keyword Research Assistant.

Run:  python app.py   ->  http://127.0.0.1:5000
The metric model is deterministic, so exports are regenerated from the same
query parameters instead of keeping server-side state.
"""

import io
import os
import tempfile

from flask import Flask, jsonify, render_template, request, send_file

from keyword_assistant import (KeywordResearchAssistant, export_to_csv,
                               export_to_excel)

app = Flask(__name__)
MAX_SEEDS = 5


def _parse_seeds(raw):
    if isinstance(raw, str):
        raw = [s for s in raw.replace("|", ",").split(",")]
    return [s.strip() for s in (raw or []) if s and s.strip()][:MAX_SEEDS]


def run_research(seeds, topic, clusters):
    assistant = KeywordResearchAssistant()
    if topic and not seeds:
        assistant.research_topic(topic)
    else:
        assistant.research_keywords(seeds)
    assistant.cluster_keywords(clusters)
    return assistant


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/api/research")
def api_research():
    data = request.get_json(silent=True) or {}
    seeds = _parse_seeds(data.get("seeds"))
    topic = (data.get("topic") or "").strip()
    if not seeds and not topic:
        return jsonify(error="Enter at least one seed keyword or a topic description."), 400
    clusters = data.get("clusters")
    clusters = int(clusters) if str(clusters or "").isdigit() and 1 <= int(clusters) <= 12 else None

    try:
        assistant = run_research(seeds, topic, clusters)
    except ValueError as exc:
        return jsonify(error=str(exc)), 400

    keywords = []
    for rec in assistant.keyword_database:
        row = dict(rec)
        row["trend_series"] = assistant.get_trend_series(rec["keyword"])
        keywords.append(row)

    competitor = None
    comp_raw = (data.get("competitor") or "").strip()
    if comp_raw:
        comp_input = [c for c in comp_raw.split(",")] if "," in comp_raw else comp_raw
        competitor = assistant.competitor_gap(comp_input)

    return jsonify(
        seeds=assistant.seeds,
        stats=assistant.summary_stats(),
        intent_distribution=assistant.intent_distribution(),
        keywords=keywords,
        clusters=[{k: v for k, v in c.items() if k != "keywords"} | {
            "top_keywords": [k["keyword"] for k in c["keywords"][:5]]}
            for c in assistant.clusters.values()],
        competitor=competitor,
    )


@app.get("/export/<fmt>")
def export(fmt):
    if fmt not in ("csv", "xlsx"):
        return jsonify(error="format must be csv or xlsx"), 404
    seeds = _parse_seeds(request.args.get("seeds", ""))
    if not seeds:
        return jsonify(error="seeds parameter required"), 400
    clusters = request.args.get("clusters", "")
    assistant = run_research(seeds, "", int(clusters) if clusters.isdigit() else None)

    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, f"keywords.{fmt}")
        (export_to_csv if fmt == "csv" else export_to_excel)(assistant, path)
        with open(path, "rb") as fh:
            payload = io.BytesIO(fh.read())
    mimetype = "text/csv" if fmt == "csv" else \
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return send_file(payload, mimetype=mimetype, as_attachment=True,
                     download_name=f"keywords_{seeds[0].replace(' ', '_')}.{fmt}")


if __name__ == "__main__":
    app.run(debug=False, port=5000)
