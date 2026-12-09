"""批量下载申万三级行业（L3）历史日 K 线及估值数据（Tushare Pro -> sw_daily）。

用法（在项目根目录）：
    # 先在 .env 中配置 TUSHARE_TOKEN=你的token，或通过环境变量传入
    .venv/bin/python tools/fetch_tushare_sw3_daily.py --limit 5
    .venv/bin/python tools/fetch_tushare_sw3_daily.py                # 全量拉取，已落盘自动跳过（断点续传）
    .venv/bin/python tools/fetch_tushare_sw3_daily.py --overwrite    # 强制覆盖刷新
    .venv/bin/python tools/fetch_tushare_sw3_daily.py --start-date 20200101

输出：
    data/tushare/catalog/sw3_list.csv
    data/tushare/bars/d/sw3/<symbol>.parquet
    data/tushare/meta/sw3_watermarks.parquet
    data/tushare/exports/sw3_watermarks.csv
    data/tushare/meta/sw3_errors.parquet
"""

from __future__ import annotations

import argparse
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import tushare as ts

ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = ROOT / ".env"

TS_DATA_DIR = ROOT / "data" / "tushare"
CATALOG_PATH = TS_DATA_DIR / "catalog" / "sw3_list.csv"
AK_CATALOG_PATH = ROOT / "data" / "akshare" / "catalog" / "sw3_list.csv"
BARS_DIR = TS_DATA_DIR / "bars" / "d" / "sw3"
META_DIR = TS_DATA_DIR / "meta"
EXPORT_DIR = TS_DATA_DIR / "exports"

SW_DAILY_FIELDS = (
    "ts_code,trade_date,name,open,low,high,close,change,pct_change,"
    "vol,amount,pe,pb,float_mv,total_mv"
)
# Tushare sw_daily 单次最大返回条数（默认 4000，设阈值用于触发自动向前翻页）
PAGE_LIMIT = 4000


def load_token() -> str:
    token = os.environ.get("TUSHARE_TOKEN", "").strip()
    if token:
        return token
    if ENV_PATH.exists():
        for raw_line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k.strip() == "TUSHARE_TOKEN":
                val = v.strip().strip('"').strip("'")
                if val:
                    return val
    raise RuntimeError(
        "未找到 TUSHARE_TOKEN。请在环境变量中设置 TUSHARE_TOKEN，或在项目根目录 .env 中添加一行：\n"
        "TUSHARE_TOKEN=你的tushare_token"
    )


def load_or_fetch_catalog(pro: ts.pro_api, refresh: bool = False) -> pd.DataFrame:
    """加载申万 L3 目录；优先用 Tushare index_classify，失败则回退到 AkShare 目录。"""
    if CATALOG_PATH.exists() and not refresh:
        df = pd.read_csv(CATALOG_PATH, dtype=str)
        if len(df) > 0 and "ts_code" in df.columns:
            return df

    try:
        df = pro.index_classify(level="L3", src="SW2021")
        if df is not None and len(df) > 0:
            df = df.copy()
            df["ts_code"] = df["index_code"].astype(str).str.strip()
            df["symbol"] = df["ts_code"].str.split(".").str[0]
            df["name"] = df["industry_name"].astype(str).str.strip()
            CATALOG_PATH.parent.mkdir(parents=True, exist_ok=True)
            df.to_csv(CATALOG_PATH, index=False, encoding="utf-8-sig")
            print(f"[catalog] 已从 Tushare index_classify 获取 {len(df)} 个申万 L3 行业 -> {CATALOG_PATH}")
            return df
    except Exception as exc:  # noqa: BLE001
        print(f"[catalog] Tushare index_classify 获取失败（{exc}），尝试回退到 {AK_CATALOG_PATH}")

    if AK_CATALOG_PATH.exists():
        ak_df = pd.read_csv(AK_CATALOG_PATH, dtype=str)
        ak_df = ak_df[ak_df["index_code"].notna() & (ak_df["index_code"].str.strip() != "")].copy()
        ak_df["ts_code"] = ak_df["index_code"].astype(str).str.strip()
        ak_df["symbol"] = ak_df["symbol"].astype(str).str.strip()
        ak_df["name"] = ak_df["三级行业名称"].astype(str).str.strip()
        ak_df["l1"] = ak_df.get("一级行业名称", "").astype(str).str.strip()
        ak_df["l2"] = ak_df.get("二级行业名称", "").astype(str).str.strip()
        CATALOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        ak_df.to_csv(CATALOG_PATH, index=False, encoding="utf-8-sig")
        print(f"[catalog] 已复用 AkShare 目录（{len(ak_df)} 个）-> {CATALOG_PATH}")
        return ak_df

    raise RuntimeError("无法获取申万 L3 目录：Tushare index_classify 失败且本地无 AkShare 目录。")


def _call_sw_daily(
    pro: ts.pro_api,
    ts_code: str,
    start_date: str | None,
    end_date: str | None,
    retries: int = 4,
) -> pd.DataFrame:
    last_exc: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            kwargs: dict[str, str] = {"ts_code": ts_code, "fields": SW_DAILY_FIELDS}
            if start_date:
                kwargs["start_date"] = start_date
            if end_date:
                kwargs["end_date"] = end_date
            df = pro.sw_daily(**kwargs)
            return df if df is not None else pd.DataFrame()
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            if attempt < retries:
                # 遇到频控或瞬时网络错误时指数退避
                time.sleep(2.0 * attempt)
    assert last_exc is not None
    raise last_exc


def fetch_one_full(
    pro: ts.pro_api,
    ts_code: str,
    start_date: str | None,
    end_date: str | None,
    pause: float,
) -> pd.DataFrame:
    """按 ts_code 分页拉取完整历史日线，防止超过单次 4000 条上限被截断。"""
    chunks: list[pd.DataFrame] = []
    cur_end = end_date

    while True:
        part = _call_sw_daily(pro, ts_code=ts_code, start_date=start_date, end_date=cur_end)
        if part is None or len(part) == 0:
            break
        chunks.append(part)

        if len(part) < PAGE_LIMIT:
            break

        min_dt = str(part["trade_date"].min())
        if start_date and min_dt <= start_date:
            break

        prev_day = (datetime.strptime(min_dt, "%Y%m%d") - timedelta(days=1)).strftime("%Y%m%d")
        if cur_end is not None and prev_day >= cur_end:
            break
        cur_end = prev_day
        time.sleep(pause)

    if not chunks:
        return pd.DataFrame()
    return pd.concat(chunks, ignore_index=True)


def normalize(df: pd.DataFrame, row: pd.Series) -> pd.DataFrame:
    out = df.copy()
    out = out.rename(columns={"ts_code": "code", "trade_date": "date", "vol": "volume"})
    out["date"] = pd.to_datetime(out["date"], format="%Y%m%d").dt.strftime("%Y-%m-%d")

    num_cols = [
        "open",
        "high",
        "low",
        "close",
        "change",
        "pct_change",
        "volume",
        "amount",
        "pe",
        "pb",
        "float_mv",
        "total_mv",
    ]
    for c in num_cols:
        if c in out.columns:
            out[c] = pd.to_numeric(out[c], errors="coerce")
        else:
            out[c] = pd.NA

    out["code"] = str(row["ts_code"]).strip()
    out["symbol"] = str(row["symbol"]).strip()
    if "name" not in out.columns or out["name"].isna().all():
        out["name"] = str(row.get("name", "")).strip()
    else:
        out["name"] = out["name"].fillna(str(row.get("name", "")).strip())
    out["l1"] = str(row.get("l1", "")).strip() if pd.notna(row.get("l1", "")) else ""
    out["l2"] = str(row.get("l2", "")).strip() if pd.notna(row.get("l2", "")) else ""
    out["source"] = "tushare_sw_daily"

    out = out.drop_duplicates(subset=["date"], keep="last").sort_values("date").reset_index(drop=True)
    cols = [
        "code",
        "symbol",
        "name",
        "l1",
        "l2",
        "date",
        "open",
        "high",
        "low",
        "close",
        "change",
        "pct_change",
        "volume",
        "amount",
        "pe",
        "pb",
        "float_mv",
        "total_mv",
        "source",
    ]
    return out[cols]


def save_meta(watermarks: list[dict], errors: list[dict]) -> None:
    META_DIR.mkdir(parents=True, exist_ok=True)
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    if watermarks:
        wm_df = (
            pd.DataFrame(watermarks)
            .drop_duplicates(subset=["symbol"], keep="last")
            .sort_values("symbol")
        )
        wm_df.to_parquet(META_DIR / "sw3_watermarks.parquet", index=False)
        wm_df.to_csv(EXPORT_DIR / "sw3_watermarks.csv", index=False, encoding="utf-8-sig")
    if errors:
        err_df = pd.DataFrame(errors)
        err_df.to_parquet(META_DIR / "sw3_errors.parquet", index=False)


def main() -> None:
    parser = argparse.ArgumentParser(description="批量下载 Tushare 申万三级行业日线及估值数据")
    parser.add_argument("--limit", type=int, default=0, help="仅拉前 N 个（0 表示全部）")
    parser.add_argument("--pause", type=float, default=0.35, help="每次请求间隔秒数")
    parser.add_argument("--start-date", type=str, default=None, help="起始日期 YYYYMMDD（默认全历史）")
    parser.add_argument("--end-date", type=str, default=None, help="结束日期 YYYYMMDD（默认最新）")
    parser.add_argument("--overwrite", action="store_true", help="强制覆盖已有 Parquet")
    parser.add_argument("--refresh-catalog", action="store_true", help="强制刷新 L3 行业目录")
    args = parser.parse_args()

    token = load_token()
    ts.set_token(token)
    pro = ts.pro_api(token)

    cat = load_or_fetch_catalog(pro, refresh=args.refresh_catalog)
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
        ts_code = str(row["ts_code"]).strip()
        sym = str(row["symbol"]).strip()
        name = str(row.get("name", "")).strip()
        out_file = BARS_DIR / f"{sym}.parquet"

        if out_file.exists() and not args.overwrite:
            skip_cnt += 1
            continue

        try:
            raw = fetch_one_full(
                pro,
                ts_code=ts_code,
                start_date=args.start_date,
                end_date=args.end_date,
                pause=args.pause,
            )
            if raw.empty:
                raise ValueError("empty dataframe")
            df = normalize(raw, row)
            df.to_parquet(out_file, index=False)
            watermarks.append(
                {
                    "code": ts_code,
                    "symbol": sym,
                    "name": name,
                    "rows": int(len(df)),
                    "start_date": str(df["date"].iloc[0]),
                    "end_date": str(df["date"].iloc[-1]),
                    "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                }
            )
            ok_cnt += 1
            print(
                f"[{idx + 1}/{total}] OK   {ts_code} ({name}): "
                f"{len(df)} rows [{df['date'].iloc[0]} ~ {df['date'].iloc[-1]}]"
            )
        except Exception as exc:  # noqa: BLE001
            err_cnt += 1
            errors.append(
                {
                    "code": ts_code,
                    "symbol": sym,
                    "name": name,
                    "error": str(exc),
                    "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                }
            )
            print(f"[{idx + 1}/{total}] FAIL {ts_code} ({name}): {exc}")

        if (ok_cnt + err_cnt) % 20 == 0:
            save_meta(watermarks, errors)

        time.sleep(args.pause)

    save_meta(watermarks, errors)
    print(f"Done. ok={ok_cnt}, skipped={skip_cnt}, errors={err_cnt}, total={total}")


if __name__ == "__main__":
    main()
