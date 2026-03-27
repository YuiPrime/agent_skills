# Output Artifacts

Each successful parse creates one output subdirectory named after the input file stem.

Common contents:

- `full.md` or `<name>.md`
- `images/`
- `*_model.json`
- `*_content_list.json`
- `middle.json` or similar intermediate JSON
- An exported `.pdf` copy in some result bundles

## Main Markdown

`<name>.md` is the primary file for reading, note-taking, and downstream summarization.

This local script renames `full.md` to `<name>.md` when possible so the output is easier to identify.

## `images/`

Contains image assets extracted by MinerU and referenced by the Markdown.

Keep this folder next to the Markdown file if you want embedded image links to keep working.

## `*_model.json`

Model-level inference output from MinerU.

Use it when you need low-level structured predictions rather than reader-friendly text.

Typical uses:

- Auditing recognition quality
- Inspecting layout/model decisions
- Building custom post-processing pipelines

## `*_content_list.json`

Content-list representation of parsed elements.

Use it when you need a more structured sequence of extracted blocks than the Markdown provides.

Typical uses:

- Extracting tables or figures programmatically
- Rebuilding custom section structures
- Feeding parsed blocks into another tool

## Other JSON Files

MinerU may include intermediate JSON such as `middle.json` or similar implementation-level outputs.

Treat these as diagnostic or pipeline artifacts unless your downstream workflow specifically needs them.

## Which File To Use

- For normal reading and knowledge-base ingestion: use `<name>.md`
- For custom structured parsing: inspect `*_content_list.json`
- For low-level debugging or model audits: inspect `*_model.json`
