"""Build the Pages artifact without starting the service or opening SQLite."""

import json
import re
from pathlib import Path

import markdown

from main import app

SITE = Path("site")
FEATURE = Path("specs/001-wallet-service")
NAV = """
<nav>
  <a href="index.html">Wallet Service</a>
  <a href="spec.html">Specification</a>
  <a href="plan.html">Plan</a>
  <a href="tasks.html">Tasks</a>
  <a href="constitution.html">Constitution</a>
  <a href="api.html">API reference</a>
  <a href="openapi.json">OpenAPI JSON</a>
</nav>
"""
HEADER = """<!doctype html>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Wallet Service</title>
<style>
body { max-width: 68rem; margin: 2rem auto; padding: 0 1rem; font: 1rem/1.6 system-ui }
nav { display: flex; flex-wrap: wrap; gap: 1rem; border-bottom: 1px solid #ccc }
pre, table { display: block; overflow-x: auto; background: #f5f8fa; padding: 1rem }
td, th { text-align: left; vertical-align: top; padding: .4rem; border-bottom: 1px solid #ddd }
</style>
"""
API = """
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css">
<div id="api"></div>
<script src="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
<script>
SwaggerUIBundle({url: "openapi.json", dom_id: "#api", supportedSubmitMethods: [], validatorUrl: null})
</script>
"""


def build():
    schema = app.openapi()
    for method, path in [
        ("post", "/accounts"),
        ("get", "/accounts/{id}"),
        ("post", "/accounts/{id}/deposits"),
        ("post", "/transfers"),
    ]:
        if method not in schema["paths"].get(path, {}):
            raise ValueError(f"Missing operation: {method} {path}")

    SITE.mkdir(exist_ok=True)
    (SITE / "openapi.json").write_text(json.dumps(schema, indent=2), encoding="utf-8")
    pages = {"api.html": API}
    sources = [
        Path("README.md"),
        Path(".specify/memory/constitution.md"),
        *FEATURE.rglob("*.md"),
    ]
    targets = {
        src.resolve(): "index.html" if src.name == "README.md" else src.stem + ".html"
        for src in sources
    }
    for source, name in targets.items():
        if name in pages:
            raise ValueError(f"Duplicate output name: {name}")
        body = markdown.markdown(
            source.read_text(encoding="utf-8"),
            extensions=["tables", "fenced_code", "toc"],
        )
        # Flatten source paths, including links to the hidden .specify directory.
        pages[name] = re.sub(
            r'href="(?!https?://)([^"]+\.md)(?=[#"])',
            lambda m: 'href="' + targets[(source.parent / m[1]).resolve()],
            body,
        )

    for name, body in pages.items():
        html = HEADER + NAV + body
        for link in re.findall(r'href="([^"]+)"', html):
            if link.startswith(("https://", "http://", "#")):
                continue
            if link.split("#")[0] not in pages and link != "openapi.json":
                raise ValueError(f"Broken link in {name}: {link}")
        (SITE / name).write_text(html, encoding="utf-8")


if __name__ == "__main__":
    build()
