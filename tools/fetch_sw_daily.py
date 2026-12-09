"""批量下载申万三级行业完整历史日 K 线（AkShare -> 申万宏源研究官网）。

用法（在项目根目录）：
    .venv/bin/python tools/fetch_sw_daily.py --limit 5
    .venv/bin/python tools/fetch_sw_daily.py            # 全量 336 个，已落盘自动跳过（断点续传）
    .venv/bin/python tools/fetch_sw_daily.py --overwrite # 强制覆盖刷新

输入：data/akshare/catalog/sw3_list.csv
输出：
    data/akshare/bars/d/sw3/<symbol>.parquet
    data/akshare/meta/sw3_watermarks.parquet
    data/akshare/exports/sw3_watermarks.csv
    data/akshare/meta/sw3_errors.parquet
"""

from __future__ import annotations

import argparse
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path

import akshare as ak
import pandas as pd
import urllib3

warnings.filterwarnings("ignore", category=urllib3.exceptions.InsecureRequestWarning)

ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = ROOT / "data" / "akshare" / "catalog" / "sw3_list.csv"
BARS_DIR = ROOT / "data" / "akshare" / "bars" / "d" / "sw3"
META_DIR = ROOT / "data" / "akshare" / "meta"
EXPORT_DIR = ROOT / "data" / "akshare" / "exports"

COL_MAP = {
    "日期": "date",
    "开盘": "open",
    "最高": "high",
    "最低": "low",
    "收盘": "close",
    "成交量": "volume",
    "成交额": "amount",
}


def fetch_one(symbol: str, retries: int = 3) -> pd.DataFrame:
    last_exc: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            df = ak.index_hist_sw(symbol=symbol, period="day")
            if df is not None and len(df) > 0:
                return df
            raise ValueError("empty dataframe")
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            if attempt < retries:
                time.sleep(2.0 * attempt)
    assert last_exc is not None
    raise last_exc


def normalize(df: pd.DataFrame, row: pd.Series) -> pd.DataFrame:
    out = df.rename(columns=COL_MAP).copy()
    keep = ["date", "open", "high", "low", "close", "volume", "amount"]
    out = out[[c for c in keep if c in out.columns]]
    out["date"] = pd.to_datetime(out["date"]).dt.strftime("%Y-%m-%d")
    for c in ["open", "high", "low", "close", "volume", "amount"]:
        if c in out.columns:
            out[c] = pd.to_numeric(out[c], errors="coerce")
    out["code"] = str(row["index_code"])
    out["symbol"] = str(row["symbol"])
    out["name"] = str(row["三级行业名称"])
    out["l1"] = str(row["一级行业名称"])
    out["l2"] = str(row["二级行业名称"])
    out["source"] = "akshare_sw"
    out = out.drop_duplicates(subset=["date"], keep="last").sort_values("date").reset_index(drop=True)
    return out[["code", "symbol", "name", "l1", "l2", "date", "open", "high", "low", "close", "volume", "amount", "source"]]


def save_meta(watermarks: list[dict], errors: list[dict]) -> None:
    META_DIR.mkdir(parents=True, exist_ok=True)
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    if watermarks:
        wm_df = pd.DataFrame(watermarks).drop_duplicates(subset=["symbol"], keep="last").sort_values("symbol")
        wm_df.to_parquet(META_DIR / "sw3_watermarks.parquet", index=False)
        wm_df.to_csv(EXPORT_DIR / "sw3_watermarks.csv", index=False, encoding="utf-8-sig")
    if errors:
        err_df = pd.DataFrame(errors)
        err_df.to_parquet(META_DIR / "sw3_errors.parquet", index=False)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0, help="仅拉前 N 个（0 表示全部）")
    parser.add_argument("--pause", type=float, default=0.25, help="每次请求间隔秒数")
    parser.add_argument("--overwrite", action="store_true", help="强制覆盖已有 Parquet")
    args = parser.parse_args()

    cat = pd.read_csv(CATALOG_PATH, dtype=str)
    cat = cat[cat["symbol"].notna() & (cat["symbol"].str.strip() != "")].reset_index(drop=True)
    if args.limit > 0:
        cat = cat.head(args.limit)

    BARS_DIR.mkdir(parents=True, exist_ok=True)
    wm_path = META_DIR / "sw3_watermarks.parquet"
    watermarks: list[dict] = pd.read_parquet(wm_path).to_dict("records") if wm_path.exists() else []
    errors: list[dict] = []

    total = len(cat)
    ok_cnt = 0
    skip_cnt = 0
    err_cnt = 0

    for idx, row in cat.iterrows():
        sym = str(row["symbol"]).strip()
        name = str(row["三级行业名称"]).strip()
        out_file = BARS_DIR / f"{sym}.parquet"

        if out_file.exists() and not args.overwrite:
            skip_cnt += 1
            continue

        t0 = time.time()
        try:
            raw = fetch_one(sym)
            norm = normalize(raw, row)
            norm.to_parquet(out_file, index=False)
            watermarks.append({
                "code": str(row["index_code"]),
                "symbol": sym,
                "name": name,
                "l1": str(row["一级行业名称"]),
                "l2": str(row["二级行业名称"]),
                "rows": len(norm),
                "first_date": norm["date"].iloc[0],
                "last_date": norm["date"].iloc[-1],
                "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            })
            ok_cnt += 1
            print(
                f"[{idx + 1}/{total}] OK {sym} {name} rows={len(norm)} "
                f"({norm['date'].iloc[0]}~{norm['date'].iloc[-1]}) {time.time() - t0:.1f}s",
                flush=True,
            )
        except Exception as exc:  # noqa: BLE001
            err_cnt += 1
            msg = f"{type(exc).__name__}: {str(exc)[:180]}"
            errors.append({"symbol": sym, "name": name, "error": msg})
            print(f"[{idx + 1}/{total}] ERR {sym} {name} {msg}", flush=True)

        if (ok_cnt + err_cnt) % 20 == 0:
            save_meta(watermarks, errors)
        time.sleep(args.pause)

    save_meta(watermarks, errors)
    print(f"完成: total={total}, ok={ok_cnt}, skip={skip_cnt}, err={err_cnt}", flush=True)


if __name__ == "__main__":
    main()
