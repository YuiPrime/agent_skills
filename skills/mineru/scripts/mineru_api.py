#!/usr/bin/env python3
"""
MinerU parser with proxy bypass for environments that use a system proxy by default.

The script intentionally ignores OS/environment proxy settings for all MinerU HTTP traffic.
This avoids TLS/proxy handshake failures that are common on Windows proxy setups.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
import time
import zipfile
from pathlib import Path
from typing import Iterable
from urllib.parse import urlparse

import aiohttp
import requests

API_BASE = "https://mineru.net/api/v4"
DEFAULT_TIMEOUT = 600
DEFAULT_POLL_INTERVAL = 5
DEFAULT_CONCURRENCY = 5
SUPPORTED_LOCAL_EXTENSIONS = {
    ".pdf",
    ".doc",
    ".docx",
    ".ppt",
    ".pptx",
    ".png",
    ".jpg",
    ".jpeg",
    ".jp2",
    ".webp",
    ".gif",
    ".bmp",
    ".html",
}


def configure_console() -> None:
    """Prefer UTF-8 output on Windows but degrade safely if reconfigure is unavailable."""
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def get_token(args: argparse.Namespace) -> str:
    token = args.token or os.environ.get("MINERU_TOKEN")
    if not token:
        raise ValueError(
            "No API token provided. Set MINERU_TOKEN or pass --token. "
            "Get a token from https://mineru.net/user-center/api-token"
        )
    return token


def api_headers(token: str) -> dict[str, str]:
    return {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}",
        "Accept": "*/*",
    }


def new_session() -> requests.Session:
    """Disable proxy discovery entirely for requests-based calls."""
    session = requests.Session()
    session.trust_env = False
    return session


def safe_name_from_url(url: str, index: int) -> str:
    parsed = urlparse(url)
    return Path(parsed.path).stem or f"document_{index}"


def safe_name_from_file(file_path: str) -> str:
    return Path(file_path).stem


def is_html_target(target: str) -> bool:
    return Path(urlparse(target).path).suffix.lower() == ".html"


def is_supported_local_file(file_path: Path) -> bool:
    return file_path.is_file() and file_path.suffix.lower() in SUPPORTED_LOCAL_EXTENSIONS


def validate_model_for_targets(targets: list[str], model: str) -> None:
    has_html = any(is_html_target(target) for target in targets)
    has_non_html = any(not is_html_target(target) for target in targets)

    if has_html and has_non_html:
        raise ValueError(
            "HTML files require model MinerU-HTML while non-HTML files require pipeline or vlm. "
            "Split HTML and non-HTML inputs into separate runs."
        )
    if has_html and model != "MinerU-HTML":
        raise ValueError("HTML inputs require --model MinerU-HTML according to the MinerU API docs.")
    if has_non_html and model == "MinerU-HTML":
        raise ValueError("Model MinerU-HTML is only valid for HTML inputs.")


async def async_post(
    session: aiohttp.ClientSession,
    url: str,
    token: str,
    data: dict,
    timeout: int = 30,
) -> dict:
    async with session.post(
        url,
        headers=api_headers(token),
        json=data,
        timeout=aiohttp.ClientTimeout(total=timeout),
    ) as response:
        result = await response.json()
        if result.get("code") != 0:
            raise RuntimeError(f"API error: {result.get('msg', result)}")
        return result


async def async_get(
    session: aiohttp.ClientSession,
    url: str,
    token: str,
    timeout: int = 30,
) -> dict:
    async with session.get(
        url,
        headers=api_headers(token),
        timeout=aiohttp.ClientTimeout(total=timeout),
    ) as response:
        result = await response.json()
        if result.get("code") != 0:
            raise RuntimeError(f"API error: {result.get('msg', result)}")
        return result


async def async_create_task_from_url(
    session: aiohttp.ClientSession,
    token: str,
    url: str,
    data_id: str,
    model_version: str = "vlm",
    enable_formula: bool = True,
    enable_table: bool = True,
    is_ocr: bool = False,
    language: str = "ch",
    page_ranges: str | None = None,
    extra_formats: list[str] | None = None,
    no_cache: bool = False,
    cache_tolerance: int = 900,
) -> str:
    data = {
        "url": url,
        "model_version": model_version,
        "enable_formula": enable_formula,
        "enable_table": enable_table,
        "is_ocr": is_ocr,
        "data_id": data_id,
        "language": language,
    }
    if page_ranges:
        data["page_ranges"] = page_ranges
    if extra_formats:
        data["extra_formats"] = extra_formats
    if no_cache:
        data["no_cache"] = True
    if not no_cache and cache_tolerance != 900:
        data["cache_tolerance"] = cache_tolerance
    result = await async_post(session, f"{API_BASE}/extract/task", token, data)
    return result["data"]["task_id"]


async def async_get_task_status(
    session: aiohttp.ClientSession,
    token: str,
    task_id: str,
) -> dict:
    result = await async_get(session, f"{API_BASE}/extract/task/{task_id}", token)
    return result["data"]


async def async_wait_for_task(
    session: aiohttp.ClientSession,
    token: str,
    task_id: str,
    poll_interval: int = DEFAULT_POLL_INTERVAL,
    timeout: int = DEFAULT_TIMEOUT,
) -> dict:
    start_time = time.time()
    while True:
        if time.time() - start_time > timeout:
            raise TimeoutError(f"Task timed out after {timeout} seconds")

        status = await async_get_task_status(session, token, task_id)
        state = status.get("state")
        if state == "done":
            return status
        if state == "failed":
            raise RuntimeError(f"Task failed: {status.get('err_msg', 'Unknown error')}")
        await asyncio.sleep(poll_interval)


async def async_download_and_extract(
    session: aiohttp.ClientSession,
    url: str,
    output_dir: Path,
    filename: str,
) -> Path:
    zip_path = output_dir / f"{filename}.zip"
    async with session.get(url, timeout=aiohttp.ClientTimeout(total=300)) as response:
        response.raise_for_status()
        with open(zip_path, "wb") as file_handle:
            async for chunk in response.content.iter_chunked(8192):
                file_handle.write(chunk)

    extract_dir = output_dir / filename
    with zipfile.ZipFile(zip_path, "r") as zip_file:
        zip_file.extractall(extract_dir)
    zip_path.unlink()
    return extract_dir


async def async_parse_single_url(
    session: aiohttp.ClientSession,
    token: str,
    url: str,
    output_dir: Path,
    index: int,
    total: int,
    model_version: str = "vlm",
    enable_formula: bool = True,
    enable_table: bool = True,
    is_ocr: bool = False,
    language: str = "ch",
    page_ranges: str | None = None,
    extra_formats: list[str] | None = None,
    no_cache: bool = False,
    cache_tolerance: int = 900,
    poll_interval: int = DEFAULT_POLL_INTERVAL,
    timeout: int = DEFAULT_TIMEOUT,
) -> tuple[int, str, Path | str]:
    filename = safe_name_from_url(url, index)
    print(f"[{index + 1}/{total}] Start {filename}")
    try:
        task_id = await async_create_task_from_url(
            session,
            token,
            url,
            filename,
            model_version,
            enable_formula,
            enable_table,
            is_ocr,
            language,
            page_ranges,
            extra_formats,
            no_cache,
            cache_tolerance,
        )
        result = await async_wait_for_task(session, token, task_id, poll_interval, timeout)
        zip_url = result.get("full_zip_url")
        if not zip_url:
            raise RuntimeError("No result ZIP URL returned by MinerU")
        extract_dir = await async_download_and_extract(session, zip_url, output_dir, filename)
        print(f"[{index + 1}/{total}] Done  {filename}")
        return index, filename, extract_dir
    except Exception as exc:
        print(f"[{index + 1}/{total}] Fail  {filename}: {exc}")
        return index, filename, str(exc)


async def async_parse_batch_urls(
    token: str,
    urls: list[str],
    output_dir: Path,
    model_version: str = "vlm",
    enable_formula: bool = True,
    enable_table: bool = True,
    is_ocr: bool = False,
    language: str = "ch",
    page_ranges: str | None = None,
    extra_formats: list[str] | None = None,
    no_cache: bool = False,
    cache_tolerance: int = 900,
    poll_interval: int = DEFAULT_POLL_INTERVAL,
    timeout: int = DEFAULT_TIMEOUT,
    concurrency: int = DEFAULT_CONCURRENCY,
) -> list[Path]:
    print(f"Parsing {len(urls)} URL(s) with concurrency={concurrency}")
    output_dir.mkdir(parents=True, exist_ok=True)
    connector = aiohttp.TCPConnector(limit=concurrency, ssl=None)
    timeout_config = aiohttp.ClientTimeout(total=timeout * 2)

    async with aiohttp.ClientSession(
        connector=connector,
        timeout=timeout_config,
        trust_env=False,
    ) as session:
        semaphore = asyncio.Semaphore(concurrency)

        async def bounded_parse(url: str, index: int):
            async with semaphore:
                return await async_parse_single_url(
                    session,
                    token,
                    url,
                    output_dir,
                    index,
                    len(urls),
                    model_version,
                    enable_formula,
                    enable_table,
                    is_ocr,
                    language,
                    page_ranges,
                    extra_formats,
                    no_cache,
                    cache_tolerance,
                    poll_interval,
                    timeout,
                )

        results = await asyncio.gather(
            *(bounded_parse(url, idx) for idx, url in enumerate(urls)),
            return_exceptions=True,
        )

    output_dirs: list[Path] = []
    for index, result in enumerate(results):
        if isinstance(result, Exception):
            print(f"[{index + 1}/{len(urls)}] Fail  unexpected error: {result}")
            continue
        _, filename, data = result
        if isinstance(data, Path):
            output_dirs.append(data)
            rename_full_md(data, filename)
    return output_dirs


def create_batch_from_files(
    token: str,
    file_paths: list[str],
    model_version: str = "vlm",
    enable_formula: bool = True,
    enable_table: bool = True,
    is_ocr: bool = False,
    language: str = "ch",
    page_ranges: str | None = None,
    extra_formats: list[str] | None = None,
) -> tuple[str, list[str]]:
    files = []
    for file_path in file_paths:
        file_item = {
            "name": Path(file_path).name,
            "data_id": safe_name_from_file(file_path),
            "is_ocr": is_ocr,
        }
        if page_ranges:
            file_item["page_ranges"] = page_ranges
        files.append(file_item)
    payload = {
        "files": files,
        "model_version": model_version,
        "enable_formula": enable_formula,
        "enable_table": enable_table,
        "language": language,
    }
    if extra_formats:
        payload["extra_formats"] = extra_formats
    with new_session() as session:
        response = session.post(
            f"{API_BASE}/file-urls/batch",
            headers=api_headers(token),
            json=payload,
            timeout=60,
        )
        response.raise_for_status()
        result = response.json()

    if result.get("code") != 0:
        raise RuntimeError(f"Failed to get upload URLs: {result.get('msg', result)}")
    return result["data"]["batch_id"], result["data"]["file_urls"]


def upload_file(upload_url: str, file_path: str) -> bool:
    with new_session() as session:
        with open(file_path, "rb") as file_handle:
            response = session.put(upload_url, data=file_handle, timeout=300)
    return response.status_code == 200


def get_batch_status(token: str, batch_id: str) -> list[dict]:
    with new_session() as session:
        response = session.get(
            f"{API_BASE}/extract-results/batch/{batch_id}",
            headers=api_headers(token),
            timeout=30,
        )
        response.raise_for_status()
        result = response.json()

    if result.get("code") != 0:
        raise RuntimeError(f"Failed to get batch status: {result.get('msg', result)}")
    return result["data"]["extract_result"]


def wait_for_batch(
    token: str,
    batch_id: str,
    total_files: int,
    poll_interval: int = DEFAULT_POLL_INTERVAL,
    timeout: int = DEFAULT_TIMEOUT,
) -> list[dict]:
    start_time = time.time()
    while True:
        if time.time() - start_time > timeout:
            raise TimeoutError(f"Batch timed out after {timeout} seconds")
        results = get_batch_status(token, batch_id)
        completed = sum(1 for row in results if row.get("state") == "done")
        failed = sum(1 for row in results if row.get("state") == "failed")
        running = sum(1 for row in results if row.get("state") == "running")
        pending = total_files - completed - failed - running
        print(
            f"Status: done={completed}, running={running}, pending={pending}, failed={failed}"
        )
        if completed + failed == total_files:
            return results
        time.sleep(poll_interval)


def download_result(url: str, output_dir: Path, filename: str) -> Path:
    zip_path = output_dir / f"{filename}.zip"
    with new_session() as session:
        response = session.get(url, stream=True, timeout=300)
        response.raise_for_status()
        with open(zip_path, "wb") as file_handle:
            for chunk in response.iter_content(chunk_size=8192):
                file_handle.write(chunk)

    extract_dir = output_dir / filename
    with zipfile.ZipFile(zip_path, "r") as zip_file:
        zip_file.extractall(extract_dir)
    zip_path.unlink()
    return extract_dir


def rename_full_md(extract_dir: Path, filename: str) -> None:
    md_file = extract_dir / "full.md"
    if md_file.exists():
        md_file.rename(extract_dir / f"{filename}.md")


def parse_local_files(
    token: str,
    file_paths: list[str],
    output_dir: Path,
    model_version: str = "vlm",
    enable_formula: bool = True,
    enable_table: bool = True,
    is_ocr: bool = False,
    language: str = "ch",
    page_ranges: str | None = None,
    extra_formats: list[str] | None = None,
    poll_interval: int = DEFAULT_POLL_INTERVAL,
    timeout: int = DEFAULT_TIMEOUT,
) -> list[Path]:
    print(f"Uploading and parsing {len(file_paths)} file(s)")
    output_dir.mkdir(parents=True, exist_ok=True)
    batch_id, upload_urls = create_batch_from_files(
        token,
        file_paths,
        model_version,
        enable_formula,
        enable_table,
        is_ocr,
        language,
        page_ranges,
        extra_formats,
    )
    print(f"Batch ID: {batch_id}")

    for index, (file_path, upload_url) in enumerate(zip(file_paths, upload_urls), start=1):
        filename = Path(file_path).name
        print(f"Upload [{index}/{len(file_paths)}] {filename}")
        if not upload_file(upload_url, file_path):
            print(f"Upload failed: {filename}")

    results = wait_for_batch(token, batch_id, len(file_paths), poll_interval, timeout)

    output_dirs: list[Path] = []
    for result in results:
        filename = Path(result.get("data_id") or result.get("file_name", "document")).stem
        if result.get("state") == "done":
            zip_url = result.get("full_zip_url")
            if not zip_url:
                print(f"Skip {filename}: missing result ZIP URL")
                continue
            extract_dir = download_result(zip_url, output_dir, filename)
            rename_full_md(extract_dir, filename)
            output_dirs.append(extract_dir)
            print(f"Done  {filename}")
        else:
            print(f"Fail  {filename}: {result.get('err_msg', 'failed')}")
    return output_dirs


def iter_supported_files(input_dir: Path) -> list[str]:
    return [
        str(path)
        for path in sorted(input_dir.iterdir())
        if is_supported_local_file(path)
    ]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Parse documents with MinerU while bypassing system proxies.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python mineru_api.py --file ./document.pdf --output ./output/\n"
            "  python mineru_api.py --dir ./docs --output ./output/\n"
            "  python mineru_api.py --url https://example.com/doc.pdf --output ./output/\n"
        ),
    )
    input_group = parser.add_mutually_exclusive_group(required=True)
    input_group.add_argument("--url", help="Single document URL to parse")
    input_group.add_argument("--file", help="Single local file to parse")
    input_group.add_argument("--dir", help="Directory of supported local files to parse")
    input_group.add_argument("--urls-file", help="Text file with one URL per line")

    parser.add_argument("--output", default="./output/", help="Output directory")
    parser.add_argument("--token", help="MinerU token; overrides MINERU_TOKEN")
    parser.add_argument("--model", default="vlm", choices=["pipeline", "vlm", "MinerU-HTML"])
    parser.add_argument("--language", default="ch", help="Document language hint for OCR and parsing")
    parser.add_argument("--ocr", action="store_true", help="Enable OCR for scanned documents")
    parser.add_argument("--formula", action="store_true", default=True)
    parser.add_argument("--no-formula", action="store_false", dest="formula")
    parser.add_argument("--table", action="store_true", default=True)
    parser.add_argument("--no-table", action="store_false", dest="table")
    parser.add_argument(
        "--page-ranges",
        help="Page range string accepted by MinerU, for example 1-10 or 2,4-6",
    )
    parser.add_argument(
        "--extra-format",
        action="append",
        choices=["docx", "html", "latex"],
        dest="extra_formats",
        help="Request extra exported formats in addition to Markdown and JSON. Repeatable.",
    )
    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="Bypass MinerU URL cache when using --url or --urls-file",
    )
    parser.add_argument(
        "--cache-tolerance",
        type=int,
        default=900,
        help="Allowed cache age in seconds for URL parsing when cache is enabled",
    )
    parser.add_argument(
        "--concurrency",
        "-c",
        type=int,
        default=DEFAULT_CONCURRENCY,
        help=f"Concurrent URL tasks (default: {DEFAULT_CONCURRENCY})",
    )
    parser.add_argument("--poll-interval", type=int, default=DEFAULT_POLL_INTERVAL)
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    parser.add_argument(
        "--batch-size",
        type=int,
        default=50,
        help="Batch size when processing a directory of supported local files",
    )
    return parser.parse_args()


def parse_urls_file(path: str) -> list[str]:
    with open(path, "r", encoding="utf-8") as file_handle:
        return [line.strip() for line in file_handle if line.strip()]


def chunked(items: list[str], chunk_size: int) -> Iterable[list[str]]:
    for start in range(0, len(items), chunk_size):
        yield items[start:start + chunk_size]


def main() -> None:
    configure_console()
    args = parse_args()

    try:
        token = get_token(args)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc

    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    try:
        if args.url:
            validate_model_for_targets([args.url], args.model)
            asyncio.run(
                async_parse_batch_urls(
                    token,
                    [args.url],
                    output_dir,
                    args.model,
                    args.formula,
                    args.table,
                    args.ocr,
                    args.language,
                    args.page_ranges,
                    args.extra_formats,
                    args.no_cache,
                    args.cache_tolerance,
                    args.poll_interval,
                    args.timeout,
                    1,
                )
            )
        elif args.urls_file:
            urls = parse_urls_file(args.urls_file)
            print(f"Loaded {len(urls)} URL(s)")
            validate_model_for_targets(urls, args.model)
            asyncio.run(
                async_parse_batch_urls(
                    token,
                    urls,
                    output_dir,
                    args.model,
                    args.formula,
                    args.table,
                    args.ocr,
                    args.language,
                    args.page_ranges,
                    args.extra_formats,
                    args.no_cache,
                    args.cache_tolerance,
                    args.poll_interval,
                    args.timeout,
                    args.concurrency,
                )
            )
        elif args.file:
            validate_model_for_targets([args.file], args.model)
            parse_local_files(
                token,
                [args.file],
                output_dir,
                args.model,
                args.formula,
                args.table,
                args.ocr,
                args.language,
                args.page_ranges,
                args.extra_formats,
                args.poll_interval,
                args.timeout,
            )
        elif args.dir:
            input_dir = Path(args.dir)
            local_files = iter_supported_files(input_dir)
            if not local_files:
                print(f"No supported files found in {input_dir}", file=sys.stderr)
                raise SystemExit(1)

            validate_model_for_targets(local_files, args.model)
            print(f"Found {len(local_files)} supported file(s)")
            for batch_number, file_batch in enumerate(chunked(local_files, args.batch_size), start=1):
                print(f"Batch {batch_number}: {len(file_batch)} file(s)")
                parse_local_files(
                    token,
                    file_batch,
                    output_dir,
                    args.model,
                    args.formula,
                    args.table,
                    args.ocr,
                    args.language,
                    args.page_ranges,
                    args.extra_formats,
                    args.poll_interval,
                    args.timeout,
                )

        print(f"Completed. Output saved to: {output_dir}")
    except SystemExit:
        raise
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
