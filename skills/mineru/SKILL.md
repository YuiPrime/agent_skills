---
name: mineru
description: Parse PDFs and other MinerU-supported documents into Markdown and JSON with the MinerU API. Use when converting papers, Office files, images, or HTML documents, extracting tables or formulas, batch-processing local folders, or handling MinerU conversions on machines where system proxies cause TLS failures.
---

# MinerU

Parse documents into structured Markdown with `scripts/mineru_api.py`.

## Skill Root

Treat the local skill directory as `<skill-root>`.

Common locations:

- Windows default: `%USERPROFILE%\.codex\skills\mineru`
- Unix-like default: `~/.codex/skills/mineru`

If `CODEX_HOME` is customized, use `$CODEX_HOME/skills/mineru` instead.

All command examples below assume the current working directory is `<skill-root>`.

## Install

Install Python dependencies once on each machine:

```text
pip install -r scripts/requirements.txt
```

## Configure

Set the MinerU token once per user.

PowerShell:

```powershell
[Environment]::SetEnvironmentVariable("MINERU_TOKEN", "your-token", "User")
```

Bash:

```bash
echo 'export MINERU_TOKEN="your-token"' >> ~/.bashrc
```

zsh:

```zsh
echo 'export MINERU_TOKEN="your-token"' >> ~/.zshrc
```

Get the token from `https://mineru.net/user-center/api-token`.

## Use

Parse a single PDF:

```text
python scripts/mineru_api.py --file "<input-file>" --output "<output-dir>"
```

Parse a directory of supported local files:

```text
python scripts/mineru_api.py --dir "<input-dir>" --output "<output-dir>"
```

Parse a remote document URL:

```text
python scripts/mineru_api.py --url "https://example.com/paper.pdf" --output "<output-dir>"
```

Parse selected pages and request extra HTML output:

```text
python scripts/mineru_api.py --file "<input-file>" --output "<output-dir>" --page-ranges "1-5,8" --extra-format html
```

Parse an HTML file with the required official model:

```text
python scripts/mineru_api.py --file "<input-file>.html" --output "<output-dir>" --model MinerU-HTML
```

## Behavior

- Ignore system and environment proxy settings for MinerU requests
- Preserve the existing proxy settings for everything else on the machine
- Support OCR, formulas, tables, local files, and URL-based parsing
- Support official request parameters such as `language`, `page_ranges`, `extra_formats`, `no_cache`, and `cache_tolerance`
- Validate the official `HTML -> MinerU-HTML` model requirement before submitting requests
- Save Markdown plus MinerU sidecar JSON and extracted images

## Supported Local File Types

Officially supported by MinerU and accepted by this script:

- `.pdf`
- `.doc`
- `.docx`
- `.ppt`
- `.pptx`
- `.png`
- `.jpg`
- `.jpeg`
- `.jp2`
- `.webp`
- `.gif`
- `.bmp`
- `.html`

## Tested Formats

Real end-to-end tests have been run for these formats in this local skill:

- `.pdf`
- `.pptx`
- `.png`

Other listed formats are aligned to the official API docs but may still need machine-specific testing.

## Output

Each parsed document is extracted to its own output subdirectory.

Read `references/output_artifacts.md` to understand the generated Markdown, image folder, `*_model.json`, `*_content_list.json`, and related files.

## Options

```text
--file PATH
--dir PATH
--url URL
--urls-file PATH
--output PATH
--token TOKEN
--model pipeline|vlm|MinerU-HTML
--language LANG
--ocr
--no-formula
--no-table
--page-ranges SPEC
--extra-format docx|html|latex
--no-cache
--cache-tolerance SECONDS
--concurrency N
--poll-interval N
--timeout N
--batch-size N
```

## References

- Read `references/api_reference.md` when changing API payloads or response handling.
- Read `references/output_artifacts.md` when consuming MinerU output files.
- Read `references/troubleshooting.md` when diagnosing token, size, TLS, or batch-processing failures.
