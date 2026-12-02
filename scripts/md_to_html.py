#!/usr/bin/env python3
"""Convert a Markdown file into a printable, self-contained HTML document.

Designed documents (one-pagers, reports with a fixed layout) should start from
templates/document.html and use explicit `.page` boxes. This helper is for
flowing Markdown — notes, briefs, and drafts — where Chromium's own pagination
is good enough.

Usage:
  python scripts/md_to_html.py notes.md -o notes.html
"""

from __future__ import annotations

import argparse
import html
import re
import sys
from pathlib import Path

STYLES = """
:root {
  --ink: #1c1917;
  --muted: #57534e;
  --line: #d6d3d1;
  --paper: #ffffff;
  --accent: #1f4e79;
  --accent-soft: #e8f0f7;
  --callout-bg: #f7f1e6;
  --callout-ink: #6a4f1d;
  --font-sans: "Segoe UI", "Liberation Sans", "Helvetica Neue", Arial, sans-serif;
  --font-mono: "Cascadia Mono", "Liberation Mono", Menlo, Consolas, monospace;
  --font-display: "Iowan Old Style", "Palatino Linotype", Palatino, "Liberation Serif", Georgia, serif;
}

@page {
  size: A4;
  margin: 18mm 16mm 20mm 16mm;
  @bottom-right {
    content: counter(page) " / " counter(pages);
    font: 8.5pt "Segoe UI", "Liberation Sans", Arial, sans-serif;
    color: #57534e;
  }
}

* { box-sizing: border-box; }

html, body {
  margin: 0;
  padding: 0;
  background: var(--paper);
  color: var(--ink);
}

body {
  font-family: var(--font-sans);
  font-size: 11pt;
  line-height: 1.55;
}

h1, h2, h3, h4 {
  font-family: var(--font-display);
  font-weight: 650;
  line-height: 1.2;
  color: var(--ink);
  page-break-after: avoid;
  break-after: avoid-page;
}

h1 { font-size: 26pt; margin: 0 0 0.4em; letter-spacing: -0.02em; }
h2 { font-size: 15pt; margin: 1.4em 0 0.45em; }
h3 { font-size: 12.5pt; margin: 1.15em 0 0.35em; }
h4 { font-size: 11pt; margin: 1em 0 0.3em; }

p, ul, ol { margin: 0 0 0.75em; }
ul, ol { padding-left: 1.25em; }
li { margin: 0 0 0.25em; }
li > ul, li > ol { margin-top: 0.2em; }

a { color: var(--accent); text-decoration-thickness: 1px; }

blockquote {
  margin: 0 0 1em;
  padding: 0.7em 1em;
  background: var(--callout-bg);
  color: var(--callout-ink);
  border-left: 3px solid var(--accent);
  break-inside: avoid;
  page-break-inside: avoid;
}

code {
  font-family: var(--font-mono);
  font-size: 0.88em;
  background: #f5f5f4;
  padding: 0.1em 0.3em;
  border-radius: 3px;
}

pre {
  font-family: var(--font-mono);
  font-size: 9pt;
  line-height: 1.45;
  background: #f5f5f4;
  border: 1px solid var(--line);
  padding: 0.85em 1em;
  overflow: auto;
  break-inside: avoid;
  page-break-inside: avoid;
}

pre code { background: none; padding: 0; }

table {
  width: 100%;
  border-collapse: collapse;
  margin: 0 0 1em;
  font-size: 10pt;
  break-inside: avoid;
  page-break-inside: avoid;
}

th, td {
  text-align: left;
  padding: 0.45em 0.6em;
  border-bottom: 1px solid var(--line);
  vertical-align: top;
}

th {
  font-weight: 600;
  background: var(--accent-soft);
  color: var(--accent);
  border-bottom: 1px solid var(--accent);
}

img, figure, svg {
  max-width: 100%;
  break-inside: avoid;
  page-break-inside: avoid;
}

hr {
  border: 0;
  border-top: 1px solid var(--line);
  margin: 1.4em 0;
}

/* Keep an intro line with the code block or table it introduces. */
p:has(+ pre), p:has(+ table) {
  break-after: avoid;
  page-break-after: avoid;
}

li.task { list-style: none; margin-left: -1.25em; }
li.task .box {
  display: inline-block;
  width: 0.75em;
  height: 0.75em;
  border: 1.4px solid var(--accent);
  border-radius: 2px;
  margin-right: 0.55em;
  vertical-align: -0.05em;
}
li.task.done .box { background: var(--accent); }
""".strip()


def render_markdown(text: str) -> str:
    try:
        import markdown
    except ImportError as exc:
        raise SystemExit(
            "The 'markdown' package is required. Install it with: pip install markdown"
        ) from exc

    html_body = markdown.markdown(
        text,
        extensions=["tables", "fenced_code", "toc", "sane_lists", "smarty"],
    )
    # GitHub-style task lists: "- [ ] item" / "- [x] item" become check boxes.
    html_body = re.sub(
        r"<li>\[ \]\s*", '<li class="task"><span class="box"></span>', html_body
    )
    html_body = re.sub(
        r"<li>\[[xX]\]\s*", '<li class="task done"><span class="box"></span>', html_body
    )
    return html_body


def wrap_document(title: str, body: str) -> str:
    safe_title = html.escape(title, quote=True)
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '  <meta charset="utf-8">\n'
        f"  <title>{safe_title}</title>\n"
        "  <style>\n"
        f"{STYLES}\n"
        "  </style>\n"
        "</head>\n"
        "<body>\n"
        f"{body}\n"
        "</body>\n"
        "</html>\n"
    )


def render_file(md_path: Path, title: str | None = None) -> str:
    text = md_path.read_text(encoding="utf-8")
    body = render_markdown(text)
    doc_title = title or md_path.stem.replace("-", " ").replace("_", " ").title()
    return wrap_document(doc_title, body)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Convert Markdown to printable HTML.")
    parser.add_argument("input", type=Path, help="Source .md file")
    parser.add_argument("-o", "--output", type=Path, help="Output .html path (default: stdout)")
    parser.add_argument("--title", help="Document title (default: derived from the filename)")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    src = args.input.expanduser()
    if not src.is_file():
        raise SystemExit(f"Input not found: {src}")
    html_doc = render_file(src, title=args.title)
    if args.output:
        out = args.output.expanduser()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(html_doc, encoding="utf-8")
        print(f"Wrote {out}")
    else:
        sys.stdout.write(html_doc)
    return 0


if __name__ == "__main__":
    sys.exit(main())
