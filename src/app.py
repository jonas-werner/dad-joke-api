"""
Lambda handler for the dad joke API.

Routes:
    GET  /                    -> HTML landing/docs page
    GET  /healthz             -> {"ok": true, "count": N, "version": V}
    GET  /api/jokes           -> paginated list of {id, joke}
    GET  /api/jokes/random    -> single random joke
    GET  /api/jokes/{id}      -> specific joke (404 if unknown)

Designed for AWS API Gateway HTTP API (payload format v2).
Stdlib only -- no third-party deps -- so the deploy artifact stays tiny.
"""

from __future__ import annotations

import json
import logging
import os
import re
import secrets
from pathlib import Path
from typing import Any

LOG = logging.getLogger()
LOG.setLevel(os.environ.get("LOG_LEVEL", "INFO"))

JOKES_PATH = Path(__file__).resolve().parent / "jokes.json"

DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 200

# --- One-time module load (warm-start friendly) -------------------------

with JOKES_PATH.open("r", encoding="utf-8") as _fp:
    _DATA: dict[str, Any] = json.load(_fp)

JOKES: list[dict[str, str]] = _DATA["jokes"]
JOKES_BY_ID: dict[str, dict[str, str]] = {j["id"]: j for j in JOKES}
JOKE_IDS: list[str] = [j["id"] for j in JOKES]
ATTRIBUTION: dict[str, Any] = _DATA.get("attribution", {})
DATA_VERSION: int = _DATA.get("version", 1)

# --- Response helpers ---------------------------------------------------

def _cors_headers() -> dict[str, str]:
    return {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "GET, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type",
    }


def json_response(
    body: Any,
    status: int = 200,
    *,
    cache: str | None = None,
    extra_headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    headers = {
        "Content-Type": "application/json; charset=utf-8",
        **_cors_headers(),
    }
    if cache:
        headers["Cache-Control"] = cache
    if extra_headers:
        headers.update(extra_headers)
    return {
        "statusCode": status,
        "headers": headers,
        "body": json.dumps(body, ensure_ascii=False),
    }


def html_response(html: str, status: int = 200, *, cache: str | None = None) -> dict[str, Any]:
    headers = {
        "Content-Type": "text/html; charset=utf-8",
        **_cors_headers(),
    }
    if cache:
        headers["Cache-Control"] = cache
    return {"statusCode": status, "headers": headers, "body": html}


def error(status: int, message: str, **extra: Any) -> dict[str, Any]:
    payload = {"error": message, **extra}
    return json_response(payload, status=status, cache="no-store")


# --- Route handlers -----------------------------------------------------

def handle_root() -> dict[str, Any]:
    return html_response(
        LANDING_HTML.replace("{{COUNT}}", str(len(JOKES))),
        cache="public, max-age=3600",
    )


def handle_health() -> dict[str, Any]:
    return json_response(
        {"ok": True, "count": len(JOKES), "version": DATA_VERSION},
        cache="no-store",
    )


def handle_random() -> dict[str, Any]:
    joke = secrets.choice(JOKES)
    return json_response(joke, cache="no-store")


_ID_PATTERN = re.compile(r"^[a-f0-9]{8}$")


def handle_one(joke_id: str) -> dict[str, Any]:
    if not _ID_PATTERN.match(joke_id):
        return error(400, "invalid joke id", id=joke_id)
    j = JOKES_BY_ID.get(joke_id)
    if not j:
        return error(404, "joke not found", id=joke_id)
    # IDs are content hashes -> safe to mark immutable.
    return json_response(j, cache="public, max-age=86400, immutable")


def handle_list(qs: dict[str, str]) -> dict[str, Any]:
    try:
        limit = int(qs.get("limit", str(DEFAULT_PAGE_SIZE)))
    except ValueError:
        return error(400, "limit must be an integer")
    if limit < 1 or limit > MAX_PAGE_SIZE:
        return error(400, f"limit must be between 1 and {MAX_PAGE_SIZE}")

    cursor = qs.get("cursor", "")
    if cursor:
        if not _ID_PATTERN.match(cursor):
            return error(400, "cursor must be a valid joke id")
        try:
            start = JOKE_IDS.index(cursor) + 1
        except ValueError:
            return error(400, "cursor refers to unknown joke id", cursor=cursor)
    else:
        start = 0

    page = JOKES[start : start + limit]
    next_cursor = page[-1]["id"] if (page and start + limit < len(JOKES)) else None

    return json_response(
        {
            "items": page,
            "total": len(JOKES),
            "next_cursor": next_cursor,
        },
        cache="public, max-age=3600",
    )


def handle_attribution() -> dict[str, Any]:
    return json_response(
        {"attribution": ATTRIBUTION, "count": len(JOKES), "version": DATA_VERSION},
        cache="public, max-age=3600",
    )


# --- Lambda entry -------------------------------------------------------

def lambda_handler(event: dict[str, Any], _context: Any = None) -> dict[str, Any]:
    LOG.debug("event: %s", json.dumps(event)[:1000])

    method = (
        event.get("requestContext", {})
        .get("http", {})
        .get("method", "GET")
        .upper()
    )
    raw_path = event.get("rawPath") or event.get("path") or "/"
    qs = event.get("queryStringParameters") or {}

    if method == "OPTIONS":
        return {"statusCode": 204, "headers": _cors_headers(), "body": ""}
    if method != "GET":
        return error(405, "method not allowed", method=method)

    path = raw_path.rstrip("/") or "/"

    if path == "/":
        return handle_root()
    if path == "/healthz":
        return handle_health()
    if path == "/api/attribution":
        return handle_attribution()
    if path == "/api/jokes":
        return handle_list(qs)
    if path == "/api/jokes/random":
        return handle_random()

    m = re.match(r"^/api/jokes/([^/]+)$", path)
    if m:
        return handle_one(m.group(1))

    return error(404, "not found", path=path)


# --- Landing page HTML --------------------------------------------------
# Embedded as a constant so the Lambda artifact stays a single deploy unit.
# The visual identity intentionally echoes jonamiki.com (Chirpy theme palette
# and typography) for continuity, while the API runs on completely separate
# AWS infrastructure.

LANDING_HTML = """<!DOCTYPE html>
<html lang='en'>
<head>
  <meta charset='utf-8'>
  <meta name='viewport' content='width=device-width, initial-scale=1'>
  <title>Dad Joke API</title>
  <meta name='description' content='A free, no-auth API for dad jokes. {{COUNT}} jokes, served by a single Lambda.'>
  <link rel='preconnect' href='https://fonts.googleapis.com'>
  <link rel='preconnect' href='https://fonts.gstatic.com' crossorigin>
  <link rel='stylesheet'
        href='https://fonts.googleapis.com/css2?family=Lato:wght@400;700;900&family=Source+Sans+Pro:wght@400;600;700&display=swap'>
  <style>
    :root {
      --main-bg: rgb(234, 234, 234);
      --main-border-color: #e5e5e5;
      --text-color: #34343c;
      --text-muted-color: #9b9b9b;
      --heading-color: #2a2a2a;
      --link-color: #0056b2;
      --link-hover-color: #d2603a;
      --card-bg: rgb(219, 219, 219);
      --code-bg: #f6f8fa;
      --inline-code-bg: rgba(25, 25, 28, 0.05);
      --code-color: #3a3a3a;
    }
    @media (prefers-color-scheme: dark) {
      :root {
        --main-bg: rgb(27, 27, 30);
        --main-border-color: rgb(44, 45, 45);
        --text-color: rgb(175, 176, 177);
        --text-muted-color: #868686;
        --heading-color: #cccccc;
        --link-color: rgb(138, 180, 248);
        --link-hover-color: #d2603a;
        --card-bg: #2b2b2b;
        --code-bg: #151515;
        --inline-code-bg: rgba(255, 255, 255, 0.05);
        --code-color: #b0b0b0;
      }
    }

    /* Sidebar palette is dark in both light & dark mode (matches Chirpy). */
    :root {
      --sidebar-bg-from: #1f1f24;
      --sidebar-bg-to: #161618;
      --site-title-color: #c1c1c1;
      --site-subtitle-color: #f0f0f0;
      --sidebar-muted-color: #cdcdcd;
      --sidebar-active-color: rgba(255, 255, 255, 0.95);
      --sidebar-hover-bg: #262626;
      --sidebar-btn-bg: #232328;
      --sidebar-btn-color: #c1c1c1;
      --sidebar-border-color: #292929;
      --avatar-border-color: rgba(206, 206, 206, 0.9);
    }

    * { box-sizing: border-box; }

    body {
      margin: 0;
      font-family: 'Source Sans Pro', 'Microsoft Yahei', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
      background: var(--main-bg);
      color: var(--text-color);
      line-height: 1.75;
      -webkit-font-smoothing: antialiased;
      -moz-osx-font-smoothing: grayscale;
    }

    h1, h2, h3, h4, h5 {
      font-family: Lato, 'Microsoft Yahei', sans-serif;
      color: var(--heading-color);
      font-weight: 400;
      scroll-margin-top: 2rem;
    }
    h1 { font-size: 2rem; margin: 0 0 0.5rem; }
    h2 { font-size: 1.54rem; margin: 2.5rem 0 1.25rem; }
    h3 { font-size: 1.36rem; margin: 2rem 0 1rem; }

    a {
      color: var(--link-color);
      text-decoration: none;
      border-bottom: 1px solid transparent;
      transition: color 0.25s ease, border-color 0.25s ease;
    }
    a:hover {
      color: var(--link-hover-color);
      border-bottom-color: var(--link-hover-color);
    }

    /* --- Sidebar (Chirpy-style) ---
       Layered background: the waves image covers when it loads, the linear
       gradient shows through if the image ever fails (jonamiki.com down,
       asset renamed, etc.) so the sidebar still reads correctly. */
    #sidebar {
      position: fixed;
      top: 0; left: 0;
      width: 260px;
      height: 100%;
      padding: 3rem 1.75rem 1.75rem;
      background:
        url('https://jonamiki.com/assets/img/backgrounds/waves-01c.jpg') center/cover no-repeat,
        linear-gradient(180deg, var(--sidebar-bg-from) 0%, var(--sidebar-bg-to) 100%);
      border-right: 1px solid var(--sidebar-border-color);
      color: var(--sidebar-muted-color);
      display: flex;
      flex-direction: column;
      align-items: center;
      text-align: center;
      overflow-y: auto;
    }
    @media (min-width: 1650px) { #sidebar { width: 300px; } }

    #avatar {
      display: block;
      width: 7rem; height: 7rem;
      border-radius: 50%;
      overflow: hidden;
      box-shadow: var(--avatar-border-color) 0 0 0 2px;
      border-bottom: none;
      margin-bottom: 1.25rem;
    }
    #avatar img {
      width: 100%; height: 100%;
      object-fit: cover;
      transition: transform 0.5s ease;
      display: block;
    }
    #avatar:hover img { transform: scale(1.1); border-bottom: none; }

    #sidebar .site-title {
      font-family: Lato, sans-serif;
      font-weight: 900;
      font-size: 1.6rem;
      line-height: 1.2;
      letter-spacing: 0.25px;
      color: var(--site-title-color);
      margin: 0 0 0.5rem;
      border-bottom: none;
    }
    #sidebar .site-title:hover { color: var(--sidebar-active-color); border-bottom: none; }

    #sidebar .site-subtitle {
      font-size: 0.92rem;
      color: var(--site-subtitle-color);
      opacity: 0.9;
      margin-bottom: 2.5rem;
      font-style: italic;
      word-spacing: 1px;
    }

    /* Chirpy-style labeled nav rows (icon + text). */
    #sidebar nav { width: 100%; }
    #sidebar nav ul { list-style: none; padding: 0; margin: 0; }
    #sidebar nav li.nav-item { opacity: 0.9; width: 100%; }
    #sidebar nav li.nav-item:not(:first-child) { margin-top: 0.25rem; }
    #sidebar nav a.nav-link {
      padding: 0.6rem 1rem;
      display: flex;
      align-items: center;
      border-radius: 0.75rem;
      font-weight: 600;
      color: var(--sidebar-muted-color);
      border-bottom: none;
      transition: background-color 0.3s ease, color 0.3s ease;
    }
    #sidebar nav a.nav-link:hover {
      background-color: var(--sidebar-hover-bg);
      color: var(--sidebar-active-color);
      border-bottom: none;
    }
    #sidebar nav a.nav-link svg {
      width: 1rem;
      height: 1rem;
      fill: currentColor;
      opacity: 0.85;
      margin-right: 1.25rem;
      flex-shrink: 0;
    }
    #sidebar nav a.nav-link span {
      font-size: 0.9rem;
      letter-spacing: 0.2px;
    }

    .sidebar-bottom { margin-top: auto; display: flex; gap: 0.7rem; }
    .sidebar-bottom a {
      width: 2.25rem; height: 2.25rem;
      border-radius: 50%;
      background-color: var(--sidebar-btn-bg);
      color: var(--sidebar-btn-color);
      display: flex;
      align-items: center;
      justify-content: center;
      border-bottom: none;
      box-shadow: var(--sidebar-border-color) 0 0 0 1px;
      transition: background-color 0.3s ease, color 0.3s ease;
    }
    .sidebar-bottom a:hover {
      background-color: var(--sidebar-hover-bg);
      color: var(--sidebar-active-color);
      border-bottom: none;
    }
    .sidebar-bottom svg { width: 1.05rem; height: 1.05rem; fill: currentColor; }

    /* --- Main content --- */
    #main {
      margin-left: 260px;
      padding: 3rem 2.5rem 2rem;
      max-width: 980px;
    }
    @media (min-width: 1650px) { #main { margin-left: 300px; padding-right: 4.5rem; } }
    @media (max-width: 849px) {
      #sidebar {
        position: static;
        width: 100%;
        height: auto;
        padding: 2.25rem 1.25rem 1.5rem;
      }
      #avatar { width: 5.5rem; height: 5.5rem; margin-bottom: 1rem; }
      #sidebar .site-subtitle { margin-bottom: 1.5rem; }
      #sidebar nav { max-width: 22rem; }
      .sidebar-bottom { margin-top: 0.5rem; }
      #main { margin-left: 0; padding: 1.5rem 1.25rem 2rem; }
    }

    p.tag { color: var(--text-muted-color); margin-top: 0; }
    .badge {
      display: inline-block;
      padding: 0.15rem 0.6rem;
      border-radius: 999px;
      background: var(--card-bg);
      border: 1px solid var(--main-border-color);
      font-size: 0.85rem;
      color: var(--heading-color);
      margin-left: 0.5rem;
      font-weight: 600;
    }

    code, pre {
      font-family: 'SF Mono', SFMono-Regular, ui-monospace, Menlo, Consolas, 'Liberation Mono', monospace;
      font-size: 0.92em;
    }
    p code, li code, td code, th code {
      background: var(--inline-code-bg);
      color: var(--code-color);
      padding: 0.15em 0.45em;
      border-radius: 6px;
      word-break: break-word;
    }
    pre {
      background: var(--code-bg);
      color: var(--code-color);
      padding: 1rem 1.25rem;
      border-radius: 10px;
      overflow-x: auto;
      box-shadow: 0 0 0 1px var(--main-border-color);
      margin: 1rem 0;
      line-height: 1.5;
    }
    pre code { background: transparent; padding: 0; color: inherit; }

    table { width: 100%; border-collapse: collapse; margin: 1rem 0; font-size: 0.95rem; }
    th, td { text-align: left; padding: 0.5rem 0.75rem; border-bottom: 1px solid var(--main-border-color); vertical-align: top; }
    th { color: var(--text-muted-color); font-weight: 700; font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.04em; }
    th:first-child, td:first-child { white-space: nowrap; }

    ul li { margin: 0.25rem 0; }

    footer {
      margin-top: 4rem;
      padding-top: 1.5rem;
      border-top: 1px solid var(--main-border-color);
      color: var(--text-muted-color);
      font-size: 0.85rem;
      text-align: center;
      line-height: 1.6;
    }
    footer a { color: inherit; border-bottom: 1px dotted var(--text-muted-color); }
  </style>
</head>
<body>
  <aside id='sidebar'>
    <a id='avatar' href='https://jonamiki.com' target='_blank' rel='noopener' aria-label='jonamiki.com'>
      <img src='https://jonamiki.com/commons/avatar.jpg' alt='avatar'
           onerror=\"this.parentNode.style.display='none'\" loading='lazy'>
    </a>
    <a class='site-title' href='/'>Dad Joke API</a>
    <div class='site-subtitle'>Industrial-grade dad jokes since 2026</div>
    <nav>
      <ul>
        <li class='nav-item'>
          <a class='nav-link' href='https://github.com/jonas-werner/dad-joke-api' target='_blank' rel='noopener'>
            <svg viewBox='0 0 24 24' aria-hidden='true'><path d='M12 .3a12 12 0 00-3.79 23.4c.6.1.79-.25.79-.56v-2.13c-3.34.72-4.04-1.42-4.04-1.42-.55-1.39-1.34-1.76-1.34-1.76-1.09-.74.08-.73.08-.73 1.21.08 1.84 1.24 1.84 1.24 1.07 1.84 2.81 1.31 3.5 1 .1-.78.42-1.31.76-1.61-2.67-.31-5.47-1.34-5.47-5.94 0-1.31.47-2.38 1.24-3.22-.13-.31-.54-1.53.12-3.18 0 0 1.01-.32 3.3 1.23a11.5 11.5 0 016 0c2.29-1.55 3.3-1.23 3.3-1.23.66 1.65.25 2.87.12 3.18.77.84 1.24 1.91 1.24 3.22 0 4.61-2.81 5.62-5.49 5.93.43.37.81 1.1.81 2.22v3.29c0 .31.18.67.79.56A12 12 0 0012 .3'/></svg>
            <span>GitHub Repo</span>
          </a>
        </li>
        <li class='nav-item'>
          <a class='nav-link' href='https://jonamiki.com' target='_blank' rel='noopener'>
            <svg viewBox='0 0 24 24' aria-hidden='true'><path d='M12 2a10 10 0 100 20 10 10 0 000-20zm6.93 6h-2.95a15.65 15.65 0 00-1.38-3.56A8.03 8.03 0 0118.93 8zM12 4.04c.83 1.2 1.48 2.53 1.91 3.96h-3.82c.43-1.43 1.08-2.76 1.91-3.96zM4.26 14a7.93 7.93 0 010-4h3.38a16.5 16.5 0 000 4H4.26zm.81 2h2.95c.32 1.25.78 2.45 1.38 3.56A7.99 7.99 0 015.07 16zm2.95-8H5.07a8 8 0 014.33-3.56A15.65 15.65 0 008.02 8zM12 19.96c-.83-1.2-1.48-2.53-1.91-3.96h3.82c-.43 1.43-1.08 2.76-1.91 3.96zM14.34 14H9.66a14.7 14.7 0 010-4h4.68a14.7 14.7 0 010 4zm.25 5.56c.6-1.11 1.06-2.31 1.38-3.56h2.95a8 8 0 01-4.33 3.56zM16.36 14a16.5 16.5 0 000-4h3.38a7.93 7.93 0 010 4h-3.38z'/></svg>
            <span>jonamiki.com</span>
          </a>
        </li>
      </ul>
    </nav>
    <div class='sidebar-bottom'>
      <a href='https://github.com/jonas-werner/dad-joke-api' target='_blank' rel='noopener' title='Source on GitHub' aria-label='GitHub'>
        <svg viewBox='0 0 24 24' aria-hidden='true'><path d='M12 .3a12 12 0 00-3.79 23.4c.6.1.79-.25.79-.56v-2.13c-3.34.72-4.04-1.42-4.04-1.42-.55-1.39-1.34-1.76-1.34-1.76-1.09-.74.08-.73.08-.73 1.21.08 1.84 1.24 1.84 1.24 1.07 1.84 2.81 1.31 3.5 1 .1-.78.42-1.31.76-1.61-2.67-.31-5.47-1.34-5.47-5.94 0-1.31.47-2.38 1.24-3.22-.13-.31-.54-1.53.12-3.18 0 0 1.01-.32 3.3 1.23a11.5 11.5 0 016 0c2.29-1.55 3.3-1.23 3.3-1.23.66 1.65.25 2.87.12 3.18.77.84 1.24 1.91 1.24 3.22 0 4.61-2.81 5.62-5.49 5.93.43.37.81 1.1.81 2.22v3.29c0 .31.18.67.79.56A12 12 0 0012 .3'/></svg>
      </a>
      <a href='https://jonamiki.com' target='_blank' rel='noopener' title='More from Jonas at jonamiki.com' aria-label='jonamiki.com'>
        <svg viewBox='0 0 24 24' aria-hidden='true'><path d='M14 3a1 1 0 100 2h3.59L9.3 13.29a1 1 0 101.41 1.42L19 6.41V10a1 1 0 102 0V4a1 1 0 00-1-1h-6zM5 6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5a1 1 0 10-2 0v5H5V8h5a1 1 0 100-2H5z'/></svg>
      </a>
    </div>
  </aside>

  <main id='main'>
    <h1>Dad Joke API</h1>
    <p class='tag'>A free, no-auth, no-frills API for dad jokes. <span class='badge'>{{COUNT}} jokes in DB currently</span></p>

    <h2>Endpoints</h2>
    <table>
      <thead>
        <tr><th>Method</th><th>Path</th><th>Description</th></tr>
      </thead>
      <tbody>
        <tr><td>GET</td><td><code>/api/jokes/random</code></td><td>Returns a random joke.</td></tr>
        <tr><td>GET</td><td><code>/api/jokes/{id}</code></td><td>Returns a specific joke. IDs are stable 8-char content hashes.</td></tr>
        <tr><td>GET</td><td><code>/api/jokes</code></td><td>Paginated list. Query params: <code>limit</code> (1&ndash;200, default 50), <code>cursor</code> (id of last item from the previous page).</td></tr>
        <tr><td>GET</td><td><code>/api/attribution</code></td><td>Source URLs and ownership notice.</td></tr>
        <tr><td>GET</td><td><code>/healthz</code></td><td>Health check.</td></tr>
      </tbody>
    </table>

    <h2>Try it</h2>
    <pre><code>curl https://dadjokes.bamboozledaardvark.com/api/jokes/random</code></pre>
    <p>Example response:</p>
    <pre><code>{
  \"id\": \"a3f9b21c\",
  \"joke\": \"I'm reading a book about anti-gravity. Honestly? Can't put it down.\"
}</code></pre>

    <h2>Pagination</h2>
    <pre><code>curl 'https://dadjokes.bamboozledaardvark.com/api/jokes?limit=10'
curl 'https://dadjokes.bamboozledaardvark.com/api/jokes?limit=10&amp;cursor=a3f9b21c'</code></pre>
    <p>The response includes <code>next_cursor</code>. When it's <code>null</code>, you've reached the end.</p>

    <h2>Rate limits</h2>
    <p>The API is throttled at the gateway level (default: 20 requests/second sustained, 50 burst). Be kind. Cache responses where you can &mdash; per-joke endpoints return long <code>Cache-Control</code> headers because their IDs are immutable content hashes.</p>

    <h2>Attribution &amp; ownership</h2>
    <p>These jokes were found on the interwebs &mdash; specifically, public threads on r/dadjokes &mdash; and lightly rephrased for distinctness. <strong>I do not claim authorship</strong> of the underlying gags. Most are widely-circulated dad jokes shared by the community over the years; the rephrasings here exist purely so we're not republishing verbatim copies of other people's posts.</p>
    <p>If you authored one of these and would like it removed or credited differently, please open an issue on the <a href='https://github.com/jonas-werner/dad-joke-api'>GitHub repo</a>.</p>

    <footer>
      Built for fun. No cookies, no tracking, no auth.<br>
      A side project from <a href='https://jonamiki.com'>jonamiki.com</a>.
    </footer>
  </main>
</body>
</html>
"""
