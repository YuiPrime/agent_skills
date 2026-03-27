# MinerU API Reference

## Contents

- Base URL
- Authentication
- Modes
- Endpoints Used By This Skill
- Task States
- Important Limits
- Supported File Types
- Common Error Codes

## Base URL

```text
https://mineru.net/api/v4
```

## Authentication

Send a bearer token in the `Authorization` header.

```text
Authorization: Bearer YOUR_API_TOKEN
```

Get a token from `https://mineru.net/user-center/api-token`.

## Modes

- Precise API: token required, supports `pipeline`, `vlm`, and `MinerU-HTML`
- Agent lite API: tokenless but lower limits and fewer features

This local skill currently uses the precise API only.

## Endpoints Used By This Skill

### Create upload URLs for local files

```text
POST /file-urls/batch
```

Request body:

```json
{
  "files": [
    {"name": "doc1.pdf", "data_id": "doc1"}
  ],
  "model_version": "vlm",
  "enable_formula": true,
  "enable_table": true,
  "language": "ch",
  "extra_formats": ["html"]
}
```

Per-file fields supported by the official API include:

- `name`
- `data_id`
- `is_ocr`
- `page_ranges`

Response shape:

```json
{
  "code": 0,
  "data": {
    "batch_id": "xxx",
    "file_urls": ["https://upload-url-1"]
  },
  "msg": "ok"
}
```

### Upload a local file

Use `PUT` to the returned upload URL with the raw file body.

### Poll batch results

```text
GET /extract-results/batch/{batch_id}
```

Useful fields in each batch item:

- `file_name`
- `data_id`
- `state`
- `full_zip_url`
- `err_msg`

### Create a task from a remote file URL

```text
POST /extract/task
```

Request body:

```json
{
  "url": "https://example.com/doc.pdf",
  "model_version": "vlm",
  "enable_formula": true,
  "enable_table": true,
  "is_ocr": false,
  "language": "ch",
  "page_ranges": "1-5,8",
  "extra_formats": ["docx"],
  "no_cache": false,
  "cache_tolerance": 900,
  "data_id": "my-document"
}
```

### Poll a remote URL task

```text
GET /extract/task/{task_id}
```

Key output fields:

- `state`
- `full_zip_url`
- `err_msg`

## Task States

- `pending`
- `running`
- `done`
- `failed`
- `converting`

## Important Limits

- Free tier: `2000` pages per day
- Max file size: `200MB`
- Max pages per file: `600`
- Batch limit: `200` files per request

## Supported File Types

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

For HTML inputs, the official docs require `model_version=MinerU-HTML`.

## Common Error Codes

| Code | Meaning |
|------|---------|
| `A0202` | Invalid token |
| `A0211` | Expired token |
| `-500` | Invalid parameters |
| `-60005` | File too large |
| `-60006` | Too many pages |
| `-60008` | File read timeout |
| `-60010` | Parse failed |
| `-60018` | Daily limit reached |
