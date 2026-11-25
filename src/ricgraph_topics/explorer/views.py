"""Flask views; no classification or model imports on the browsing path."""

import base64
import json
from urllib.parse import urlencode, quote
from flask import Blueprint, request, render_template, abort
from ..identity import topic_value, normalize_target, SUPPORTED_TARGET_NAMES


def encode_cursor(after, topics):
    return base64.urlsafe_b64encode(
        json.dumps({"after": after, "topics": sorted(topics)}).encode()
    ).decode()


def decode_cursor(value, topics):
    try:
        if len(value) > 4096:
            raise ValueError()
        data = json.loads(
            base64.b64decode(value.encode(), altchars=b"-_", validate=True)
        )
        if (
            not isinstance(data, dict)
            or set(data) != {"after", "topics"}
            or data["topics"] != sorted(topics)
        ):
            raise ValueError()
        after = data["after"]
        if not isinstance(after, str) or len(after) > 512 or not any(after.endswith("|" + name.lower()) for name in SUPPORTED_TARGET_NAMES):
            raise ValueError()
        return after
    except (ValueError, UnicodeError, TypeError):
        abort(400, description="Invalid page cursor")


def create_topics_blueprint(provider, chrome=None, hide_when_empty=False):
    bp = Blueprint("topicspage", __name__, template_folder="templates")

    @bp.get("/topicspage/")
    def topicspage():
        q = request.args.get("q", "").strip()
        selected = list(dict.fromkeys(request.args.getlist("topic")))
        if len(q) > 200 or len(selected) > 10:
            abort(400, description="Too many topics or search query too long")
        try:
            for ident in selected:
                topic_value(ident)
        except ValueError:
            abort(400, description="Invalid topic ID")
        cursor = request.args.get("cursor", "")
        after = decode_cursor(cursor, selected) if cursor else ""
        queries = provider()
        doi = request.args.get("doi", "").strip()
        if len(doi) > 512:
            abort(400, description="Invalid DOI")
        name = request.args.get("name", "")
        value = request.args.get("value", "")
        if "name" in request.args or "value" in request.args:
            try:
                if doi or len(value) > 512:
                    raise ValueError()
                value = normalize_target(name, value)
            except ValueError:
                abort(400, description="Invalid item identity")
        header, footer = (
            chrome()
            if chrome
            else (
                '<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Topics</title></head><body>',
                "</body></html>",
            )
        )
        if hide_when_empty and not queries.has_topics():
            return header + footer
        detail = queries.item(name, value) if name else (queries.publication(doi) if doi else None)
        if (doi or name) and detail is None:
            abort(404, description="Item not found")
        rows, next_key = (
            queries.publications(selected, after)
            if selected and not (doi or name)
            else ([], None)
        )
        if detail:
            rows = [detail]
        next_url = None
        if next_key:
            next_url = "?" + urlencode(
                [("topic", t) for t in selected]
                + [("q", q), ("cursor", encode_cursor(next_key, selected))]
            )
        for row in rows:
            row["explorer_url"] = "/optionspage/?" + urlencode(
                {"key": row["key"], "discoverer_mode": "details_view"}
            )
            row.setdefault("name", "DOI")
            row.setdefault("value", row.get("doi", ""))
            if row["name"] == "DOI":
                row["doi_url"] = "https://doi.org/" + quote(row["value"], safe="/")
                row["detail_url"] = "?" + urlencode({"doi": row["value"]})
            else:
                row["detail_url"] = "?" + urlencode({"name": row["name"], "value": row["value"]})
            for topic in row["topics"]:
                topic["select_url"] = "?" + urlencode({"topic": topic["id"]})
        choices = queries.search_topics(q)
        chosen = queries.topic_names(selected)
        selected_ids = set(selected)
        choices = chosen + [t for t in choices if t["id"] not in selected_ids]
        return render_template(
            "topics.html",
            header=header,
            footer=footer,
            q=q,
            choices=choices,
            selected=selected_ids,
            rows=rows,
            next_url=next_url,
            detail=detail,
        )

    return bp
