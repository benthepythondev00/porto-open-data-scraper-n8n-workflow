#!/usr/bin/env python3
"""Run the Porto Open Data Scraper Apify Actor and save dataset rows plus a digest.

Standard library only. Used by the GitHub Action and usable as a CLI.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import pathlib
import sys
import time
import urllib.error
import urllib.request

DEFAULT_ENDPOINT = (
    "https://api.apify.com/v2/acts/"
    "benthepythondev~porto-open-data-scraper/run-sync-get-dataset-items"
)
ACTOR_URL = "https://apify.com/benthepythondev/porto-open-data-scraper"
PORTAL_BASE = "https://dadosabertos.cm-porto.pt"
CSV_FIELDS = (
    "dataset_id",
    "name",
    "title",
    "publisher",
    "publisher_slug",
    "tag",
    "resource_name",
    "resource_url",
    "dataset_url",
    "description",
    "dataset_type",
    "source",
    "scraped_at",
)


def env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise SystemExit(f"{name} must be an integer, got {raw!r}") from exc


def env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def clean(value: object) -> str:
    if value is None:
        return ""
    return " ".join(str(value).split())


def fix_url(value: object) -> str:
    url = clean(value)
    if url.startswith("http://https://") or url.startswith("http://http://"):
        url = url[7:]
    return url


def build_input(*, query: str = "", max_results: int = 10) -> dict:
    query = str(query or "").strip()
    if len(query) > 200:
        raise ValueError("query must be 200 characters or fewer")
    try:
        limit = int(max_results)
    except (TypeError, ValueError) as exc:
        raise ValueError("max_results must be an integer between 1 and 1000") from exc
    if not 1 <= limit <= 1000:
        raise ValueError("max_results must be between 1 and 1000")
    return {"query": query, "maxResults": limit}


def normalize_dataset(row: dict) -> dict | None:
    if not isinstance(row, dict) or row.get("status") == "no_results":
        return None
    name = clean(row.get("name"))
    dataset_url = fix_url(row.get("url")) or (f"{PORTAL_BASE}/dataset/{name}" if name else "")
    dataset_id = clean(row.get("id")) or name or dataset_url
    if not dataset_id:
        return None
    return {
        "dataset_id": dataset_id,
        "name": name,
        "title": clean(row.get("title")) or name or "Untitled dataset",
        "publisher": clean(row.get("organization_title")) or clean(row.get("organization_name")) or "Unknown organization",
        "publisher_slug": clean(row.get("organization_name")),
        "tag": clean(row.get("tags_name")),
        "resource_name": clean(row.get("resources_name")),
        "resource_url": fix_url(row.get("resources_url")),
        "dataset_url": dataset_url,
        "description": clean(row.get("description")),
        "dataset_type": clean(row.get("type")),
        "source": clean(row.get("source")),
        "scraped_at": clean(row.get("scraped_at")),
    }


def parse_datasets(response: object, *, organization: str = "") -> list[dict]:
    """Accept the dataset JSON array, a single item, or a wrapped data object."""
    rows: object = response
    if isinstance(response, dict) and isinstance(response.get("data"), list):
        rows = response["data"]
    if isinstance(rows, dict):
        rows = [rows]
    if not isinstance(rows, list):
        return []
    wanted = str(organization or "").strip().lower()
    datasets: list[dict] = []
    seen: set[str] = set()
    for row in rows:
        item = normalize_dataset(row)
        if not item or item["dataset_id"] in seen:
            continue
        if wanted and wanted not in f"{item['publisher']} {item['publisher_slug']}".lower():
            continue
        seen.add(item["dataset_id"])
        datasets.append(item)
    return datasets


def apply_seen(
    datasets: list[dict],
    state: dict,
    *,
    dedupe_days: int = 30,
    only_new: bool = True,
    now: float | None = None,
) -> tuple[list[dict], dict]:
    if not only_new:
        return datasets, state
    stamp = time.time() if now is None else now
    cutoff = stamp - dedupe_days * 24 * 60 * 60
    pruned = {
        key: value
        for key, value in (state or {}).items()
        if isinstance(value, (int, float)) and value >= cutoff
    }
    fresh = [item for item in datasets if item["dataset_id"] not in pruned]
    for item in fresh:
        pruned[item["dataset_id"]] = stamp
    return fresh, pruned


def format_digest(datasets: list[dict]) -> str:
    if not datasets:
        return "Porto open data datasets: 0 new datasets"
    lines = []
    for index, dataset in enumerate(datasets, start=1):
        meta = " | ".join(
            part for part in (dataset.get("publisher"), f"tag: {dataset['tag']}" if dataset.get("tag") else "") if part
        )
        block = f"{index}. {dataset.get('title') or 'Untitled dataset'}\n{meta}"
        resource = dataset.get("resource_name") or ""
        resource_url = dataset.get("resource_url") or ""
        if resource and resource_url:
            block += f"\nResource: {resource} ({resource_url})"
        elif resource:
            block += f"\nResource: {resource}"
        elif resource_url:
            block += f"\nResource: {resource_url}"
        block += f"\n{dataset.get('dataset_url') or ''}"
        lines.append(block)
    plural = "dataset" if len(datasets) == 1 else "datasets"
    return (
        f"Porto open data datasets: {len(datasets)} new {plural}\n\n"
        + "\n\n".join(lines)
        + f"\n\nPowered by {ACTOR_URL}"
    )


def request_datasets(endpoint: str, payload: dict, token: str, *, probe: bool = False, timeout: int = 300) -> object:
    url = f"{endpoint}?timeout={timeout}&format=json&clean=true"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "User-Agent": "porto-open-data-scraper-n8n-workflow/1.0",
    }
    if probe:
        headers["X-IE-Probe"] = "1"
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout + 30) as response:
            body = response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:500]
        raise RuntimeError(f"Apify Actor request failed with HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Apify Actor request failed: {exc.reason}") from exc
    try:
        return json.loads(body) if body.strip() else []
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Apify Actor returned non-JSON output: {body[:200]}") from exc


def write_github_output(path: str, outputs: dict[str, str]) -> None:
    with open(path, "a", encoding="utf-8") as handle:
        for key, value in outputs.items():
            if "\n" in value:
                handle.write(f"{key}<<PORTO_EOF\n{value}\nPORTO_EOF\n")
            else:
                handle.write(f"{key}={value}\n")


def _load_state(path: pathlib.Path) -> dict:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the Porto Open Data Scraper Actor and save JSON rows.")
    parser.add_argument("--token", default=os.environ.get("APIFY_TOKEN") or os.environ.get("PORTO_APIFY_TOKEN"))
    parser.add_argument("--query", default=os.environ.get("PORTO_QUERY", ""))
    parser.add_argument("--max-results", type=int, default=env_int("PORTO_MAX_RESULTS", 10))
    parser.add_argument("--organization", default=os.environ.get("PORTO_ORGANIZATION", ""))
    parser.add_argument(
        "--only-new",
        action="store_true",
        default=env_bool("PORTO_ONLY_NEW", False),
        help="Drop dataset IDs already recorded in --state-path within --dedupe-days",
    )
    parser.add_argument("--state-path", default=os.environ.get("PORTO_STATE_PATH", "porto-datasets-seen.json"))
    parser.add_argument("--dedupe-days", type=int, default=env_int("PORTO_DEDUPE_DAYS", 30))
    parser.add_argument("--output", default=os.environ.get("PORTO_OUTPUT_PATH", "porto-datasets.json"))
    parser.add_argument("--csv-output", default=os.environ.get("PORTO_CSV_PATH", "porto-datasets.csv"))
    parser.add_argument("--github-output", default="")
    parser.add_argument("--endpoint", default=os.environ.get("PORTO_ENDPOINT", DEFAULT_ENDPOINT))
    parser.add_argument("--timeout", type=int, default=env_int("PORTO_TIMEOUT", 300))
    parser.add_argument("--probe", action="store_true", help="Add the X-IE-Probe header for live QA checks")
    parser.add_argument("--dry-run", action="store_true", help="Print the Actor input and exit without a request")
    args = parser.parse_args(argv)

    try:
        payload = build_input(query=args.query, max_results=args.max_results)
        if args.dedupe_days < 1:
            raise ValueError("dedupe_days must be at least 1")
    except ValueError as exc:
        print(f"Invalid input: {exc}", file=sys.stderr)
        return 2

    if args.dry_run:
        print(
            json.dumps(
                {
                    "endpoint": args.endpoint,
                    "input": payload,
                    "filters": {
                        "organization": str(args.organization or "").strip(),
                        "onlyNew": bool(args.only_new),
                        "dedupeDays": args.dedupe_days,
                    },
                },
                indent=2,
            )
        )
        return 0

    if not args.token:
        print("Set APIFY_TOKEN or pass --token", file=sys.stderr)
        return 2

    try:
        response = request_datasets(args.endpoint, payload, args.token, probe=args.probe, timeout=args.timeout)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    datasets = parse_datasets(response, organization=args.organization)
    state_path = pathlib.Path(args.state_path)
    new_state = None
    if args.only_new:
        state = _load_state(state_path)
        datasets, new_state = apply_seen(datasets, state, dedupe_days=args.dedupe_days, only_new=True)

    digest = format_digest(datasets)
    output_path = pathlib.Path(args.output)
    if output_path.parent and not output_path.parent.exists():
        output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(datasets, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    csv_path = pathlib.Path(args.csv_output)
    if csv_path.parent and not csv_path.parent.exists():
        csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for row in datasets:
            writer.writerow(row)

    if new_state is not None:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps(new_state, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    print(digest)
    print(f"\nSaved {len(datasets)} dataset rows to {output_path} and {csv_path}")
    if args.github_output:
        write_github_output(
            args.github_output,
            {
                "count": str(len(datasets)),
                "digest": digest,
                "output_path": str(output_path),
                "csv_path": str(csv_path),
            },
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
