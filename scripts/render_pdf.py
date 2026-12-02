#!/usr/bin/env python3
"""Render a self-contained HTML (or Markdown) document to a paginated PDF.

Prints with headless Chromium so CSS @page rules, backgrounds, and explicit
`.page` boxes are honored. Optionally exports one PNG per PDF page for visual QA.

Examples:
  python scripts/render_pdf.py examples/sample.html -o examples/sample.pdf --png-dir examples --expect-pages 3
  python scripts/render_pdf.py notes.md -o notes.pdf --page-size Letter
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Print HTML or Markdown to a PDF with headless Chromium."
    )
    parser.add_argument("input", type=Path, help="Source .html or .md file")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        required=True,
        help="Output PDF path",
    )
    parser.add_argument(
        "--page-size",
        choices=["A4", "Letter"],
        default=None,
        help="Paper size. When omitted, the document's own @page size is used "
        "(A4 if it declares none). When given, it overrides the document.",
    )
    parser.add_argument(
        "--landscape",
        action="store_true",
        help="Print in landscape. Overrides the document's @page orientation and "
        "sets html[data-orientation=landscape] for your CSS. A document can also "
        "declare landscape itself with `@page { size: A4 landscape; }`.",
    )
    parser.add_argument(
        "--png-dir",
        type=Path,
        help="Directory to write one PNG per PDF page for visual QA",
    )
    parser.add_argument(
        "--png-prefix",
        help="Filename prefix for PNGs (default: output PDF stem)",
    )
    parser.add_argument(
        "--expect-pages",
        type=int,
        metavar="N",
        help="Exit with status 1 if the PDF does not have exactly N pages",
    )
    parser.add_argument(
        "--scale",
        type=float,
        default=1.0,
        help="Print scale passed to Chromium (default: 1.0)",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=30_000,
        help="Navigation timeout in milliseconds (default: 30000)",
    )
    return parser.parse_args()


def html_from_markdown(md_path: Path) -> str:
    """Convert Markdown to a printable HTML document.

    Uses scripts/md_to_html.py when present; otherwise a small built-in wrapper
    around the `markdown` package.
    """
    helper = SCRIPT_DIR / "md_to_html.py"
    if helper.is_file():
        # Import alongside this script so the two stay in sync.
        sys.path.insert(0, str(SCRIPT_DIR))
        try:
            import md_to_html  # type: ignore

            return md_to_html.render_file(md_path)
        finally:
            if sys.path[0] == str(SCRIPT_DIR):
                sys.path.pop(0)

    try:
        import markdown
    except ImportError as exc:
        raise SystemExit(
            "Markdown input needs the 'markdown' package. "
            "Install it with: pip install markdown"
        ) from exc

    body = markdown.markdown(
        md_path.read_text(encoding="utf-8"),
        extensions=["tables", "fenced_code", "toc", "sane_lists", "smarty"],
    )
    title = md_path.stem.replace("-", " ").replace("_", " ").title()
    return _minimal_flowing_html(title, body)


def _minimal_flowing_html(title: str, body: str) -> str:
    # Used only if md_to_html.py is missing. Prefer the dedicated helper.
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>{_escape(title)}</title>
  <style>
    :root {{
      --ink: #1c1917;
      --muted: #57534e;
      --line: #d6d3d1;
      --paper: #fff;
      --accent: #1f4e79;
    }}
    @page {{ size: A4; margin: 18mm 16mm 20mm 16mm; }}
    html[data-page-size="Letter"] @page {{ size: Letter; }}
    body {{
      margin: 0;
      color: var(--ink);
      background: var(--paper);
      font: 11pt/1.55 "Segoe UI", "Liberation Sans", "Helvetica Neue", Arial, sans-serif;
    }}
    h1, h2, h3 {{ page-break-after: avoid; break-after: avoid; }}
    table, pre, blockquote, figure {{ break-inside: avoid; page-break-inside: avoid; }}
    a {{ color: var(--accent); }}
    table {{ border-collapse: collapse; width: 100%; }}
    th, td {{ border-bottom: 1px solid var(--line); padding: 0.4em 0.55em; text-align: left; }}
  </style>
</head>
<body>
  {body}
</body>
</html>
"""


def _escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def prepare_source(src: Path) -> tuple[Path, tempfile.TemporaryDirectory[str] | None]:
    suffix = src.suffix.lower()
    if suffix in {".md", ".markdown"}:
        html = html_from_markdown(src)
        tmp = tempfile.TemporaryDirectory(prefix="lekhan-")
        out = Path(tmp.name) / (src.stem + ".html")
        out.write_text(html, encoding="utf-8")
        return out, tmp
    if suffix in {".html", ".htm"}:
        return src.resolve(), None
    raise SystemExit(f"Unsupported input type: {src.suffix!r}. Use .html or .md")


OVERFLOW_JS = r"""
() => {
  const warnings = [];
  const tolerance = 2;

  if (document.fonts && document.fonts.status !== "loaded") {
    warnings.push("Document fonts were not fully loaded before print.");
  }
  if (document.fonts) {
    for (const face of document.fonts) {
      if (face.status === "error") {
        warnings.push(`Font failed to load: ${face.family} ${face.weight} ${face.style}`);
      }
    }
  }

  document.querySelectorAll("img").forEach((img, i) => {
    const src = img.currentSrc || img.getAttribute("src") || `#${i + 1}`;
    if (!img.complete || img.naturalWidth === 0) {
      warnings.push(`Image failed to load: ${src}`);
    }
  });

  document.querySelectorAll(".page").forEach((page, i) => {
    const label = `Page ${i + 1}`;
    if (page.scrollHeight > page.clientHeight + tolerance) {
      warnings.push(
        `${label} overflows the .page box by ${page.scrollHeight - page.clientHeight}px (height).`
      );
    }
    if (page.scrollWidth > page.clientWidth + tolerance) {
      warnings.push(
        `${label} overflows the .page box by ${page.scrollWidth - page.clientWidth}px (width).`
      );
    }
    const box = page.getBoundingClientRect();
    let overflowCount = 0;
    for (const el of page.querySelectorAll("*")) {
      // Decorative art marked aria-hidden="true" may bleed off the page on purpose.
      if (el.closest('[aria-hidden="true"]')) continue;
      const r = el.getBoundingClientRect();
      if (r.width === 0 && r.height === 0) continue;
      if (
        r.bottom > box.bottom + tolerance ||
        r.right > box.right + tolerance ||
        r.left < box.left - tolerance ||
        r.top < box.top - tolerance
      ) {
        const cls = (typeof el.className === "string" && el.className.trim())
          ? "." + el.className.trim().split(/\s+/).join(".")
          : "";
        overflowCount += 1;
        if (overflowCount <= 3) {
          warnings.push(`${label} element overflows page bounds: ${el.tagName.toLowerCase()}${cls}`);
        }
      }
    }
    if (overflowCount > 3) {
      warnings.push(`${label} has ${overflowCount - 3} more overflowing elements.`);
    }

    // Content running into the footer band (footer itself is positioned inside the page).
    const footer = page.querySelector(".page-footer, .foot, footer");
    if (footer) {
      const f = footer.getBoundingClientRect();
      let collisions = 0;
      for (const el of page.querySelectorAll("*")) {
        if (footer.contains(el) || el.contains(footer)) continue;
        if (el.closest('[aria-hidden="true"]')) continue;
        // Skip structural wrappers that legitimately span the whole sheet.
        if (el.parentElement === page || el.matches(".inner, .page-inner, .page-content")) continue;
        const r = el.getBoundingClientRect();
        if (r.width === 0 || r.height === 0) continue;
        if (r.bottom > f.top + 1 && r.top < f.bottom && r.right > f.left && r.left < f.right) {
          collisions += 1;
        }
      }
      if (collisions) {
        warnings.push(`${label} content collides with the footer (${collisions} element(s)); shorten the page or split it.`);
      }
    }
  });

  return warnings;
}
"""


PREPARE_JS = r"""
({ pageSize, landscape, override }) => {
  document.documentElement.setAttribute("data-page-size", pageSize);
  document.documentElement.setAttribute(
    "data-orientation", landscape ? "landscape" : "portrait"
  );
  if (override) {
    // Only the paper size is injected, so margins from the document's own
    // @page rule are kept. A later @page rule wins over an earlier one.
    const style = document.createElement("style");
    style.setAttribute("data-lekhan", "page-size");
    style.textContent = `@page { size: ${pageSize}${landscape ? " landscape" : ""}; }`;
    document.head.appendChild(style);
  }
  const pages = document.querySelectorAll(".page");
  const total = pages.length;
  if (total) {
    document.documentElement.style.setProperty("--page-count", String(total));
    document.querySelectorAll(".page-total, [data-page-total]").forEach((el) => {
      el.textContent = String(total);
    });
    pages.forEach((page, i) => {
      page.querySelectorAll(".page-current, [data-page-current]").forEach((el) => {
        el.textContent = String(i + 1);
      });
    });
  }
  return total;
}
"""


def render_html_to_pdf(
    html_path: Path,
    pdf_path: Path,
    page_size: str | None,
    landscape: bool,
    scale: float,
    timeout: int,
) -> list[str]:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise SystemExit(
            "Playwright is not installed. Run:\n"
            "  pip install playwright\n"
            "  python -m playwright install chromium"
        ) from exc

    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    warnings: list[str] = []
    failed_requests: list[str] = []

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        context = browser.new_context()
        page = context.new_page()
        page.on(
            "requestfailed",
            lambda req: failed_requests.append(
                f"{req.url} ({req.failure if req.failure else 'failed'})"
            ),
        )
        page.goto(html_path.resolve().as_uri(), wait_until="networkidle", timeout=timeout)
        page.wait_for_function("document.fonts ? document.fonts.ready.then(() => true) : true")
        override = page_size is not None or landscape
        paper = page_size or "A4"
        page.evaluate(
            PREPARE_JS,
            {"pageSize": paper, "landscape": landscape, "override": override},
        )
        warnings.extend(page.evaluate(OVERFLOW_JS))
        # prefer_css_page_size lets the document's @page size and margins win.
        # Margins are left to CSS (@page margin); the default is none.
        page.pdf(
            path=str(pdf_path),
            format=paper,
            landscape=landscape,
            print_background=True,
            prefer_css_page_size=True,
            scale=scale,
        )
        browser.close()

    for item in failed_requests:
        # Fonts and images that never arrived.
        lower = item.lower()
        kind = "resource"
        if any(ext in lower for ext in (".woff", ".woff2", ".ttf", ".otf", "font")):
            kind = "font"
        elif any(ext in lower for ext in (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp")):
            kind = "image"
        warnings.append(f"Failed {kind} request: {item}")

    return warnings


def count_pages(pdf_path: Path) -> int:
    from pypdf import PdfReader

    reader = PdfReader(str(pdf_path))
    return len(reader.pages)


def export_pngs(pdf_path: Path, png_dir: Path, prefix: str) -> list[Path]:
    png_dir.mkdir(parents=True, exist_ok=True)
    try:
        return _export_pngs_pdfium(pdf_path, png_dir, prefix)
    except Exception as exc:  # noqa: BLE001 — fall back to pdftoppm
        print(f"pypdfium2 PNG export failed ({exc}); trying pdftoppm…", file=sys.stderr)
        return _export_pngs_pdftoppm(pdf_path, png_dir, prefix)


def _export_pngs_pdfium(pdf_path: Path, png_dir: Path, prefix: str) -> list[Path]:
    import pypdfium2 as pdfium

    doc = pdfium.PdfDocument(str(pdf_path))
    paths: list[Path] = []
    try:
        for index, page in enumerate(doc):
            # 2× 72 dpi ≈ 144 dpi — sharp enough for on-screen QA, small enough to keep.
            bitmap = page.render(scale=2)
            image = bitmap.to_pil()
            out = png_dir / f"{prefix}-page-{index + 1}.png"
            image.save(out, "PNG")
            paths.append(out)
            page.close()
    finally:
        doc.close()
    return paths


def _export_pngs_pdftoppm(pdf_path: Path, png_dir: Path, prefix: str) -> list[Path]:
    if not shutil.which("pdftoppm"):
        raise SystemExit(
            "Neither pypdfium2 nor pdftoppm is available for PNG export. "
            "Install pypdfium2 (`pip install pypdfium2 pillow`) or poppler-utils."
        )
    # Unique prefix so we do not glob previously exported page PNGs.
    tmp_prefix = f".lekhan-ppm-{os.getpid()}"
    dest_prefix = png_dir / tmp_prefix
    subprocess.run(
        ["pdftoppm", "-png", "-r", "144", str(pdf_path), str(dest_prefix)],
        check=True,
    )
    written = sorted(png_dir.glob(f"{tmp_prefix}-*.png"))
    paths: list[Path] = []
    for path in written:
        suffix = path.stem[len(tmp_prefix) + 1 :]
        if not suffix.isdigit():
            path.unlink(missing_ok=True)
            continue
        target = png_dir / f"{prefix}-page-{int(suffix)}.png"
        path.replace(target)
        paths.append(target)
    return paths


def format_size(n_bytes: int) -> str:
    if n_bytes < 1024:
        return f"{n_bytes} B"
    if n_bytes < 1024 * 1024:
        return f"{n_bytes / 1024:.1f} KB"
    return f"{n_bytes / (1024 * 1024):.2f} MB"


def main() -> int:
    args = parse_args()
    src = args.input.expanduser()
    if not src.is_file():
        raise SystemExit(f"Input not found: {src}")

    html_path, tmp = prepare_source(src)
    output = args.output.expanduser().resolve()
    try:
        warnings = render_html_to_pdf(
            html_path,
            output,
            page_size=args.page_size,
            landscape=args.landscape,
            scale=args.scale,
            timeout=args.timeout,
        )
    finally:
        if tmp is not None:
            tmp.cleanup()

    pages = count_pages(output)
    size = output.stat().st_size
    print(f"Wrote {output}")
    print(f"Pages: {pages}")
    print(f"Size:  {format_size(size)} ({size} bytes)")
    from pypdf import PdfReader

    box = PdfReader(str(output)).pages[0].mediabox
    w_mm, h_mm = float(box.width) * 25.4 / 72, float(box.height) * 25.4 / 72
    print(f"Paper: {w_mm:.0f} x {h_mm:.0f} mm ({'landscape' if w_mm > h_mm else 'portrait'})")

    if args.png_dir:
        prefix = args.png_prefix or output.stem
        pngs = export_pngs(output, args.png_dir.expanduser().resolve(), prefix)
        print(f"PNGs:  {len(pngs)} written to {args.png_dir}")
        for path in pngs:
            print(f"  - {path}")

    for warning in warnings:
        print(f"WARNING: {warning}", file=sys.stderr)

    if args.expect_pages is not None and pages != args.expect_pages:
        print(
            f"ERROR: expected {args.expect_pages} page(s) but the PDF has {pages}.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
