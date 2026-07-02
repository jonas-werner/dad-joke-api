"""Unit tests for the Lambda handler.

These exercise the handler with synthetic API Gateway HTTP API v2 events,
so they don't require AWS, SAM, or any network access.
"""

from __future__ import annotations

import json
import re
from typing import Any

import pytest

import app  # noqa: E402  (resolved via tests/conftest.py)


# --- Helpers ------------------------------------------------------------

def evt(method: str, path: str, qs: dict[str, str] | None = None) -> dict[str, Any]:
    """Build a minimal API Gateway HTTP API v2 event."""
    return {
        "version": "2.0",
        "routeKey": f"{method} {path}",
        "rawPath": path,
        "rawQueryString": "&".join(f"{k}={v}" for k, v in (qs or {}).items()),
        "queryStringParameters": qs or {},
        "headers": {"accept": "application/json"},
        "requestContext": {"http": {"method": method, "path": path}},
    }


def call(method: str, path: str, qs: dict[str, str] | None = None) -> dict[str, Any]:
    return app.lambda_handler(evt(method, path, qs))


def body(resp: dict[str, Any]) -> Any:
    return json.loads(resp["body"])


# --- Tests --------------------------------------------------------------

class TestRoot:
    def test_root_returns_html(self) -> None:
        r = call("GET", "/")
        assert r["statusCode"] == 200
        assert r["headers"]["Content-Type"].startswith("text/html")
        assert "Dad Joke API" in r["body"]

    def test_root_count_placeholder_replaced(self) -> None:
        r = call("GET", "/")
        assert "{{COUNT}}" not in r["body"]
        assert str(len(app.JOKES)) in r["body"]


class TestHealth:
    def test_healthz(self) -> None:
        r = call("GET", "/healthz")
        assert r["statusCode"] == 200
        b = body(r)
        assert b == {"ok": True, "count": len(app.JOKES), "version": app.DATA_VERSION}
        assert r["headers"]["Cache-Control"] == "no-store"


class TestRandom:
    def test_random_returns_a_known_joke(self) -> None:
        r = call("GET", "/api/jokes/random")
        assert r["statusCode"] == 200
        b = body(r)
        assert b["id"] in app.JOKES_BY_ID
        assert b == app.JOKES_BY_ID[b["id"]]

    def test_random_is_not_cached(self) -> None:
        r = call("GET", "/api/jokes/random")
        assert r["headers"]["Cache-Control"] == "no-store"

    def test_random_actually_varies(self) -> None:
        # Strong-ish sanity check: 100 picks from 130+ jokes should yield > 1 unique.
        ids = {body(call("GET", "/api/jokes/random"))["id"] for _ in range(100)}
        assert len(ids) > 1


class TestById:
    def test_known_id_returns_joke(self) -> None:
        sample = app.JOKES[0]
        r = call("GET", f"/api/jokes/{sample['id']}")
        assert r["statusCode"] == 200
        assert body(r) == sample
        assert "immutable" in r["headers"]["Cache-Control"]

    def test_unknown_id_returns_404(self) -> None:
        r = call("GET", "/api/jokes/00000000")
        assert r["statusCode"] == 404
        assert body(r)["error"] == "joke not found"

    def test_invalid_id_format_returns_400(self) -> None:
        r = call("GET", "/api/jokes/NOT-AN-ID")
        assert r["statusCode"] == 400
        assert body(r)["error"] == "invalid joke id"


class TestList:
    def test_default_list(self) -> None:
        r = call("GET", "/api/jokes")
        assert r["statusCode"] == 200
        b = body(r)
        assert b["total"] == len(app.JOKES)
        assert len(b["items"]) == app.DEFAULT_PAGE_SIZE
        assert b["next_cursor"] is not None

    def test_pagination_walks_full_set(self) -> None:
        seen: list[str] = []
        cursor: str | None = None
        for _ in range((len(app.JOKES) // 30) + 2):  # safety bound
            qs = {"limit": "30"}
            if cursor:
                qs["cursor"] = cursor
            b = body(call("GET", "/api/jokes", qs))
            seen.extend(item["id"] for item in b["items"])
            cursor = b["next_cursor"]
            if cursor is None:
                break
        assert cursor is None
        assert sorted(seen) == sorted(j["id"] for j in app.JOKES)

    def test_limit_validation_low(self) -> None:
        r = call("GET", "/api/jokes", {"limit": "0"})
        assert r["statusCode"] == 400

    def test_limit_validation_high(self) -> None:
        r = call("GET", "/api/jokes", {"limit": "9999"})
        assert r["statusCode"] == 400

    def test_limit_must_be_integer(self) -> None:
        r = call("GET", "/api/jokes", {"limit": "abc"})
        assert r["statusCode"] == 400

    def test_invalid_cursor_format(self) -> None:
        r = call("GET", "/api/jokes", {"cursor": "BAD"})
        assert r["statusCode"] == 400

    def test_cursor_unknown_id(self) -> None:
        r = call("GET", "/api/jokes", {"cursor": "00000000"})
        assert r["statusCode"] == 400


class TestAttribution:
    def test_attribution_endpoint(self) -> None:
        r = call("GET", "/api/attribution")
        assert r["statusCode"] == 200
        b = body(r)
        assert "attribution" in b
        # Notice should make the non-ownership claim explicit.
        notice = b["attribution"]["notice"].lower()
        assert "not claim" in notice


class TestRouting:
    def test_unknown_path_returns_404(self) -> None:
        r = call("GET", "/api/nope")
        assert r["statusCode"] == 404

    def test_method_not_allowed(self) -> None:
        r = call("POST", "/api/jokes/random")
        assert r["statusCode"] == 405

    def test_options_returns_204_with_cors(self) -> None:
        r = call("OPTIONS", "/api/jokes")
        assert r["statusCode"] == 204
        assert r["headers"]["Access-Control-Allow-Origin"] == "*"

    def test_trailing_slash_normalized(self) -> None:
        r = call("GET", "/healthz/")
        assert r["statusCode"] == 200

    def test_cors_headers_on_responses(self) -> None:
        r = call("GET", "/healthz")
        assert r["headers"]["Access-Control-Allow-Origin"] == "*"


class TestData:
    def test_all_ids_are_valid_format(self) -> None:
        pat = re.compile(r"^[a-f0-9]{8}$")
        for j in app.JOKES:
            assert pat.match(j["id"]), j

    def test_no_duplicate_ids(self) -> None:
        ids = [j["id"] for j in app.JOKES]
        assert len(ids) == len(set(ids))

    def test_count_matches(self) -> None:
        # The metadata count should match the joke array length.
        with open(app.JOKES_PATH, "r", encoding="utf-8") as fp:
            data = json.load(fp)
        assert data["count"] == len(data["jokes"]) == len(app.JOKES)
