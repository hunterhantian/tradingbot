#!/usr/bin/env python3
"""Pull a small Mairui sample into local Parquet.

This is the data-format check from tools/mairui-backtrader-plan.md.
It does not compute trend temperature, does not rank relative strength,
and does not place orders.

Verified against the official ``mairui`` package 1.2.1 (PyPI) and the
public docs at https://www.mairuiapi.com/hsdata and
https://www.mairuiapi.com/hszsdata :

- ``Client(licence=...)``
- ``sectors_list()`` — concept index list (dm like ``101076.BKZS``)
- ``concept_tree()`` — index / industry / concept tree
- ``index_list()`` — exchange index list documented for index history
- ``index_history(code, period, st=, et=, lt=)`` — index bars.
  This method has no dividend argument. Daily index files are labeled
  ``adjust-index``. Minute periods (``15`` etc.) are labeled ``adjust-n``
  (official minute bars are unadjusted only).

Stock daily bars, when added later, should use
``stock_history(code, "d", "f", ...)``. Official daily adjustment codes are
``n`` unadjusted, ``f`` forward, ``b`` backward, ``fr`` / ``br`` proportional.
Minute bars are documented as ``n`` only. This script can fetch index
minute samples but does not build a minute-bar forward-adjustment converter.

The Parquet cache is written under ``data/`` (gitignored) on the machine
that runs the script. See docs/ARCHITECTURE.md.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Optional, Sequence
from urllib.parse import quote

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA_DIR = REPO_ROOT / "data" / "mairui"

# index_history has no adjustment parameter. Daily index files use
# adjust-index. Minute files use adjust-n to match the official "minutes
# are unadjusted only" rule (stock minutes use path dividend=n).
ADJUST_INDEX = "index"
ADJUST_UNADJUSTED = "n"
PERIOD_DAILY = "d"
PERIOD_MINUTE_CHOICES = ("5", "15", "30", "60")
SOURCE_INDEX_HISTORY = "index_history"

WATERMARK_COLUMNS = [
    "code",
    "name",
    "universe",
    "period",
    "adjust",
    "source_method",
    "first_bar_time",
    "last_bar_time",
    "row_count",
    "parquet_path",
    "updated_at",
]


def die(message: str, code: int = 1) -> None:
    print(message.rstrip(), file=sys.stderr)
    raise SystemExit(code)


def read_dotenv(path: Path) -> dict[str, str]:
    """Read KEY=VALUE lines. Does not override the process environment."""
    if not path.is_file():
        return {}
    values: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        if key:
            values[key] = value
    return values


def resolve_licence(repo_root: Path, environ: Optional[Mapping[str, str]] = None) -> str:
    """Return MAIRUI_LICENCE from the environment, then from repo-root .env."""
    env = os.environ if environ is None else environ
    from_env = str(env.get("MAIRUI_LICENCE", "")).strip()
    if from_env:
        return from_env
    return read_dotenv(repo_root / ".env").get("MAIRUI_LICENCE", "").strip()


def redact(text: str, licence: str) -> str:
    """Drop the licence if an SDK error embeds it in a request URL."""
    if not text or not licence:
        return text
    hidden = text.replace(licence, "***")
    encoded = quote(licence, safe="")
    if encoded and encoded != licence:
        hidden = hidden.replace(encoded, "***")
    return hidden


def missing_licence_message() -> str:
    return (
        "MAIRUI_LICENCE is missing.\n"
        "Copy .env.example to .env on this machine, set MAIRUI_LICENCE, and run again.\n"
        "The licence stays on this machine. Do not commit .env."
    )


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def as_int(value: Any) -> Optional[int]:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def records_from_payload(payload: Any, label: str) -> list[dict[str, Any]]:
    """Normalize a Mairui JSON body into a list of objects."""
    if payload is None:
        return []
    if isinstance(payload, list):
        rows = [row for row in payload if isinstance(row, dict)]
        if len(rows) != len(payload):
            raise ValueError(f"{label} returned a list with non-object items")
        return rows
    if isinstance(payload, dict):
        detail = payload.get("error") or payload.get("msg") or payload.get("message")
        if detail:
            raise ValueError(f"{label} returned an error payload: {detail}")
        raise ValueError(f"{label} returned an object, expected a list of rows")
    raise ValueError(f"{label} returned {type(payload).__name__}, expected a list")


def is_sw1_industry(row: Mapping[str, Any]) -> bool:
    """Shenwan level-1 industry node from concept_tree (type2=0, leaf).

    Docs: type2 0 is A股-申万行业. Example name: ``A股-申万行业-煤炭``,
    code ``sw_mt``. These are classification codes, not index_history symbols.
    """
    leaf = as_int(row.get("isleaf"))
    if leaf != 1:
        return False
    if as_int(row.get("type1")) == 0 and as_int(row.get("type2")) == 0:
        return True
    name = str(row.get("name") or "")
    return "申万行业-" in name and "申万二级" not in name


def frame_from_records(rows: Sequence[Mapping[str, Any]]) -> pd.DataFrame:
    frame = pd.DataFrame(list(rows))
    for column in frame.columns:
        nested = frame[column].map(lambda value: isinstance(value, (dict, list)))
        if bool(nested.any()):
            frame[column] = [
                value if not isinstance(value, (dict, list)) else str(value)
                for value in frame[column].tolist()
            ]
    return frame


def write_parquet(frame: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(path, index=False, engine="pyarrow")


def symbol_table(rows: Sequence[Mapping[str, Any]], code_key: str, name_key: str) -> list[dict[str, str]]:
    symbols: list[dict[str, str]] = []
    seen: set[str] = set()
    for row in rows:
        code = str(row.get(code_key) or "").strip()
        if not code or code in seen:
            continue
        seen.add(code)
        symbols.append({"code": code, "name": str(row.get(name_key) or "").strip()})
    symbols.sort(key=lambda item: item["code"])
    return symbols


def yyyymmdd(value: Any) -> Optional[str]:
    digits = "".join(ch for ch in str(value) if ch.isdigit())
    if len(digits) < 8:
        return None
    return digits[:8]


def safe_code(code: str) -> str:
    return code.replace("/", "_").replace("\\", "_").strip() or "unknown"


def resolve_adjust(period: str) -> str:
    """Label used in parquet columns and directory names."""
    if period == PERIOD_DAILY:
        return ADJUST_INDEX
    return ADJUST_UNADJUSTED


def bar_file(data_dir: Path, code: str, period: str, adjust: str) -> Path:
    return data_dir / "bars" / period / f"adjust-{adjust}" / f"{safe_code(code)}.parquet"


def read_parquet_if_present(path: Path) -> Optional[pd.DataFrame]:
    if not path.is_file():
        return None
    return pd.read_parquet(path)


def merge_bars(existing: Optional[pd.DataFrame], fresh: pd.DataFrame) -> pd.DataFrame:
    """Append new bars and keep the latest row for each (code, t)."""
    if existing is None or existing.empty:
        combined = fresh.copy()
    else:
        combined = pd.concat([existing, fresh], ignore_index=True)
    if "t" in combined.columns and "code" in combined.columns:
        combined = combined.drop_duplicates(subset=["code", "t"], keep="last")
        combined = combined.sort_values("t", kind="mergesort")
    return combined.reset_index(drop=True)


def upsert_watermark(path: Path, row: Mapping[str, Any]) -> None:
    fresh = pd.DataFrame([{column: row.get(column) for column in WATERMARK_COLUMNS}])
    existing = read_parquet_if_present(path)
    if existing is not None and not existing.empty:
        for column in WATERMARK_COLUMNS:
            if column not in existing.columns:
                existing[column] = pd.NA
        same = (
            (existing["code"].astype(str) == str(row["code"]))
            & (existing["period"].astype(str) == str(row["period"]))
            & (existing["adjust"].astype(str) == str(row["adjust"]))
        )
        existing = existing.loc[~same, WATERMARK_COLUMNS]
        fresh = pd.concat([existing, fresh], ignore_index=True)
    write_parquet(fresh, path)


def rel_to(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return str(path)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Fetch a small Mairui concept/industry catalog and index bars "
            "(daily or minute) into local Parquet. No strategy and no orders."
        )
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=20,
        help="How many symbols to pull bars for (default 20; plan suggests 20-50).",
    )
    parser.add_argument(
        "--bars",
        type=int,
        default=120,
        help="Latest bars per symbol on the first pull (index_history lt). Ignored once a symbol already has a cached bar.",
    )
    parser.add_argument(
        "--period",
        choices=(PERIOD_DAILY, *PERIOD_MINUTE_CHOICES),
        default=PERIOD_DAILY,
        help=(
            "Bar period for index_history: d (daily) or 5/15/30/60 (minutes). "
            "Minute samples are labeled adjust-n (unadjusted). Default d."
        ),
    )
    parser.add_argument(
        "--bars-from",
        choices=("concept", "index"),
        default="concept",
        help=(
            "concept: sectors_list codes (*.BKZS) via index_history. "
            "index: index_list codes, which the index_history docs use (000001.SH style)."
        ),
    )
    parser.add_argument(
        "--skip-bars",
        action="store_true",
        help="Write the concept and industry catalogs only.",
    )
    parser.add_argument(
        "--pause",
        type=float,
        default=0.2,
        help="Seconds to wait between bar requests (default 0.2).",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=None,
        help=f"Cache directory (default {DEFAULT_DATA_DIR}).",
    )
    return parser


def require_positive(name: str, value: int) -> None:
    if value < 1:
        die(f"{name} must be >= 1, got {value}")


def fetch_records(api: Any, label: str, method_name: str, licence: str) -> list[dict[str, Any]]:
    method: Callable[[], Any] = getattr(api, method_name)
    try:
        payload = method()
    except Exception as exc:
        # Imported lazily so --help and the missing-licence check do not need the SDK.
        from mairui.exceptions import MairuiAuthError

        message = redact(str(exc), licence)
        if isinstance(exc, MairuiAuthError):
            die(
                f"Mairui rejected MAIRUI_LICENCE while calling {method_name} ({label}).\n{message}",
                code=1,
            )
        die(
            f"Mairui call {method_name} failed ({label}).\n{message}\n"
            "Check that MAIRUI_LICENCE is set and valid. The licence is not printed.",
            code=1,
        )
    try:
        return records_from_payload(payload, label)
    except ValueError as exc:
        die(redact(str(exc), licence), code=1)


def stamp(frame: pd.DataFrame) -> pd.DataFrame:
    stamped = frame.copy()
    stamped["fetched_at"] = utc_now()
    return stamped


def main(argv: Optional[Sequence[str]] = None) -> None:
    args = build_parser().parse_args(argv)
    require_positive("--limit", args.limit)
    require_positive("--bars", args.bars)
    if args.pause < 0:
        die("--pause must be >= 0")

    licence = resolve_licence(REPO_ROOT)
    if not licence:
        die(missing_licence_message(), code=2)

    try:
        from mairui import Client
    except ImportError:
        die(
            "The mairui package is not installed.\n"
            "From the repo root: python3 -m pip install -r requirements.txt\n"
            "See tools/README.md.",
            code=1,
        )

    data_dir = (args.data_dir or DEFAULT_DATA_DIR).expanduser().resolve()
    catalog_dir = data_dir / "catalog"
    watermark_path = data_dir / "meta" / "watermarks.parquet"
    error_path = data_dir / "meta" / "bar_errors.parquet"
    period = args.period
    adjust = resolve_adjust(period)

    print(f"data dir: {data_dir}")
    print(f"bars from: {args.bars_from}  limit: {args.limit}  period: {period}  adjust: {adjust}")
    if period == PERIOD_DAILY:
        print("index_history has no dividend argument; daily files are marked adjust-index.")
    else:
        print(
            "minute bars are unadjusted only (labeled adjust-n). "
            "index_history has no dividend argument; no local forward-adjust converter in this step."
        )

    with Client(licence=licence) as api:
        concept_rows = fetch_records(api, "concept index list", "sectors_list", licence)
        tree_rows = fetch_records(api, "industry/concept tree", "concept_tree", licence)
        industry_rows = [row for row in tree_rows if is_sw1_industry(row)]

        concept_path = catalog_dir / "concept_indices.parquet"
        industry_path = catalog_dir / "industry_sw1.parquet"
        write_parquet(stamp(frame_from_records(concept_rows)), concept_path)
        write_parquet(stamp(frame_from_records(industry_rows)), industry_path)
        print(f"concept index list: {len(concept_rows)} rows -> {rel_to(concept_path, REPO_ROOT)}")
        print(f"Shenwan level-1 industry nodes: {len(industry_rows)} rows -> {rel_to(industry_path, REPO_ROOT)}")
        if not industry_rows:
            print("warning: no Shenwan level-1 leaves matched concept_tree; check industry_sw1.parquet")

        if args.skip_bars:
            print("skipped bars (--skip-bars)")
            return

        if args.bars_from == "concept":
            symbols = symbol_table(concept_rows, "dm", "mc")
            universe = "concept"
        else:
            index_rows = fetch_records(api, "exchange index list", "index_list", licence)
            index_path = catalog_dir / "hs_indices.parquet"
            write_parquet(stamp(frame_from_records(index_rows)), index_path)
            print(f"exchange index list: {len(index_rows)} rows -> {rel_to(index_path, REPO_ROOT)}")
            symbols = symbol_table(index_rows, "dm", "mc")
            universe = "index"

        chosen = symbols[: args.limit]
        if not chosen:
            die(f"No symbols to request bars for (bars-from={args.bars_from}).", code=1)

        errors: list[dict[str, str]] = []
        wrote = 0
        sample_columns: Optional[list[str]] = None
        for index, symbol in enumerate(chosen, start=1):
            code = symbol["code"]
            name = symbol["name"]
            path = bar_file(data_dir, code, period, adjust)
            existing = read_parquet_if_present(path)
            last_time = None
            if existing is not None and "t" in existing.columns and not existing.empty:
                last_time = existing["t"].astype(str).max()
            start = yyyymmdd(last_time) if last_time else None
            request_lt = None if start else args.bars
            try:
                payload = api.index_history(code, period, st=start, lt=request_lt)
                rows = records_from_payload(payload, f"index_history {code} period={period}")
            except Exception as exc:
                from mairui.exceptions import MairuiAuthError

                message = redact(str(exc), licence)
                if isinstance(exc, MairuiAuthError):
                    die(f"Mairui rejected MAIRUI_LICENCE during index_history.\n{message}", code=1)
                errors.append({"code": code, "name": name, "error": message})
                print(f"bars {index}/{len(chosen)} {code} {name}: FAILED {message}")
            else:
                if not rows:
                    errors.append({"code": code, "name": name, "error": "empty bar payload"})
                    print(f"bars {index}/{len(chosen)} {code} {name}: empty")
                else:
                    fresh = frame_from_records(rows)
                    fresh["code"] = code
                    fresh["name"] = name
                    fresh["period"] = period
                    fresh["adjust"] = adjust
                    fresh["source_method"] = SOURCE_INDEX_HISTORY
                    merged = merge_bars(existing, fresh)
                    write_parquet(merged, path)
                    times = merged["t"].astype(str) if "t" in merged.columns else pd.Series(dtype=str)
                    first_bar = times.min() if not times.empty else ""
                    last_bar = times.max() if not times.empty else ""
                    upsert_watermark(
                        watermark_path,
                        {
                            "code": code,
                            "name": name,
                            "universe": universe,
                            "period": period,
                            "adjust": adjust,
                            "source_method": SOURCE_INDEX_HISTORY,
                            "first_bar_time": first_bar,
                            "last_bar_time": last_bar,
                            "row_count": int(len(merged)),
                            "parquet_path": rel_to(path, data_dir),
                            "updated_at": utc_now(),
                        },
                    )
                    wrote += 1
                    sample_columns = [str(column) for column in merged.columns]
                    window = f"st>={start}" if start else f"lt={args.bars}"
                    print(
                        f"bars {index}/{len(chosen)} {code} {name}: "
                        f"{len(rows)} fetched, {len(merged)} stored, last {last_bar or 'n/a'} ({window})"
                    )
            if index < len(chosen) and args.pause:
                time.sleep(args.pause)

    if errors:
        write_parquet(pd.DataFrame(errors), error_path)
        print(f"bar errors: {len(errors)} -> {rel_to(error_path, REPO_ROOT)}")
    elif error_path.is_file():
        error_path.unlink()

    if sample_columns:
        print("bar columns: " + ", ".join(sample_columns))
    if watermark_path.is_file():
        print(f"watermarks: {rel_to(watermark_path, REPO_ROOT)}")
    if wrote == 0:
        die(
            "No bars were written. Catalogs are on disk. "
            "If concept codes (*.BKZS) were rejected, rerun with --bars-from index "
            "to confirm the index_history schema against index_list codes.",
            code=1,
        )
    if errors:
        print(f"finished with {wrote} symbol files and {len(errors)} bar errors")
    else:
        print(f"finished: {wrote} symbol files")


if __name__ == "__main__":
    main()
