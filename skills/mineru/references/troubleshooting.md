# Troubleshooting

## Contents

- TLS or `SSLEOFError` failures
- Token errors
- Upload succeeds but parsing fails
- HTML inputs fail immediately
- Foreign URLs time out
- Large directory runs
- Windows console encoding

## TLS or `SSLEOFError` failures

Symptom:

```text
HTTPSConnectionPool(... SSLEOFError ...)
```

Cause:

- Python HTTP clients pick up system or hidden proxy settings.
- The proxy terminates TLS badly for `mineru.net`.

Resolution in this skill:

- `scripts/mineru_api.py` disables proxy discovery for MinerU requests.
- `requests.Session().trust_env = False`
- `aiohttp.ClientSession(..., trust_env=False)`

Verify that the local skill script is the one being executed:

```text
cd <skill-root>
python scripts/mineru_api.py --help
```

## Token errors

Symptoms:

- `A0202`
- `A0211`
- `No API token provided`

Checks:

PowerShell:

```powershell
[Environment]::GetEnvironmentVariable("MINERU_TOKEN", "User")
```

Bash or zsh:

```bash
echo "$MINERU_TOKEN"
```

Set or replace the token:

PowerShell:

```powershell
[Environment]::SetEnvironmentVariable("MINERU_TOKEN", "your-token", "User")
```

Bash or zsh:

```bash
export MINERU_TOKEN="your-token"
```

Restart the terminal after changing a persisted environment variable.

## Upload succeeds but parsing fails

Possible causes:

- File exceeds MinerU size or page limits
- Service-side parse failure
- Unsupported or damaged source file

What to inspect:

- `state`
- `err_msg`
- Returned batch result JSON

Try:

- Re-run with `--ocr` for scanned files
- Retry with `--model pipeline` for simpler layouts
- Split very large PDFs before upload

## HTML inputs fail immediately

Cause:

- The official MinerU API requires HTML inputs to use `--model MinerU-HTML`.
- The same run must not mix HTML and non-HTML inputs.

What this local skill does:

- Reject invalid HTML model combinations before sending the request

Working example:

```text
cd <skill-root>
python scripts/mineru_api.py --file "<input-file>.html" --output "<output-dir>" --model MinerU-HTML
```

## Foreign URLs time out

Official docs note that GitHub, AWS, and other overseas URLs may time out from the MinerU service side.

Try:

- Download the file locally, then use `--file`
- Re-host the file on a reachable CDN or object store
- Use `--no-cache` only when you need the latest remote content

## Large directory runs

If a folder contains many files:

- Lower `--batch-size`
- Keep output in a dedicated folder
- Re-run in chunks when you suspect service-side throttling

Example:

```text
cd <skill-root>
python scripts/mineru_api.py --dir "<input-dir>" --output "<output-dir>" --batch-size 20
```

## Windows console encoding

This local script reconfigures stdout and stderr to UTF-8 when possible.

If another wrapper still prints garbled text, force UTF-8 in the shell before execution:

```powershell
chcp 65001
```
