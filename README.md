# Lekhan

An agent skill for creating print-ready PDFs. Lekhan writes a self-contained
HTML and CSS document, prints it with headless Chromium, then exports one PNG
per page so you can check the layout before you send the file.

The skill name is **lekhan**. This repository is `lekhan-pdf-skill`.

Designed documents (a one-pager, a report, a proposal) start from
`templates/document.html` and use one `.page` box per sheet of paper. Drafts
and notes can be passed in as Markdown; the script wraps them and lets
Chromium paginate.

## Requirements

Python 3.10+ and Chromium via Playwright:

```bash
pip install playwright pypdf pypdfium2 markdown pillow
python -m playwright install chromium
```

A virtual environment is recommended:

```bash
python -m venv .venv
# macOS / Linux
source .venv/bin/activate
# Windows PowerShell
# .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m playwright install chromium
```

`pypdfium2` is used to export page PNGs. If it is missing, the script falls
back to `pdftoppm` from Poppler (`poppler-utils` on most Linux distributions,
or the Poppler package on Windows).

## Install the skill

Copy the repository into the skills folder of the agent you use. The folder
must be named `lekhan` so the skill name in `SKILL.md` matches the path.

### OpenCode

Every project on this machine:

```bash
git clone https://github.com/nayan-kunwar/lekhan-pdf-skill.git ~/.config/opencode/skills/lekhan
```

One project only:

```bash
git clone https://github.com/nayan-kunwar/lekhan-pdf-skill.git .opencode/skills/lekhan
```

### Codex

```bash
git clone https://github.com/nayan-kunwar/lekhan-pdf-skill.git ~/.codex/skills/lekhan
```

Restart Codex after copying the folder.

### Claude Code

```bash
git clone https://github.com/nayan-kunwar/lekhan-pdf-skill.git ~/.claude/skills/lekhan
```

### Via the skills CLI

```bash
npx skills add nayan-kunwar/lekhan-pdf-skill
```

If the CLI asks which agents to install for, pick the ones you use. If it
installs under a different folder name, rename that folder to `lekhan`.

### Windows PowerShell

```powershell
# Dependencies
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install playwright pypdf pypdfium2 markdown pillow
python -m playwright install chromium

# Install the skill for Codex (same idea for the other tools)
git clone https://github.com/nayan-kunwar/lekhan-pdf-skill.git $env:USERPROFILE\.codex\skills\lekhan

# Or copy a checkout you already have
Copy-Item -Recurse .\lekhan-pdf-skill $env:USERPROFILE\.codex\skills\lekhan
Copy-Item -Recurse .\lekhan-pdf-skill $env:USERPROFILE\.config\opencode\skills\lekhan
Copy-Item -Recurse .\lekhan-pdf-skill $env:USERPROFILE\.claude\skills\lekhan

# Render the sample
python scripts\render_pdf.py examples\sample.html -o examples\sample.pdf --png-dir examples --expect-pages 3
```

OpenCode on Windows also accepts:

```powershell
Copy-Item -Recurse .\lekhan-pdf-skill $env:USERPROFILE\.config\opencode\skills\lekhan
```

## Usage

```bash
python scripts/render_pdf.py examples/sample.html -o examples/sample.pdf --png-dir examples --expect-pages 3
```

Markdown input (flowing layout, not fixed `.page` boxes):

```bash
python scripts/render_pdf.py notes.md -o notes.pdf --page-size Letter
```

To preview Markdown as HTML first:

```bash
python scripts/md_to_html.py notes.md -o notes.html
```

Useful flags:

| Flag | What it does |
| --- | --- |
| `-o` / `--output` | Output PDF path (required) |
| `--page-size A4` or `Letter` | Paper size (default A4) |
| `--png-dir DIR` | Write one PNG per PDF page into `DIR` |
| `--expect-pages N` | Exit with status 1 if the page count is not `N` |
| `--scale` | Chromium print scale (default `1.0`) |

The script prints the page count and file size, and writes warnings to stderr
when a `.page` box overflows or a font or image fails to load.

## How an agent should use this

Follow `SKILL.md`: plan the pages, copy the template, fill in the content,
render, inspect every page PNG, fix, then deliver. Check overflow, orphan
headings, split tables, fonts, page count, and contrast before you hand the
PDF over.

## License

MIT. Copyright (c) 2026 Nayan Kunwar.
