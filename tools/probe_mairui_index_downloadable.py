"""探测哪些指数代码能通过官方 SDK（index_history）下载到日线 K 线。

用法（在项目根目录）：
    .venv/bin/python tools/probe_mairui_index_downloadable.py
    .venv/bin/python tools/probe_mairui_index_downloadable.py --concept-sample 30

输出：data/mairui/exports/index_downloadable_probe.csv
每行一个代码：kind(hs/concept/sw1), code, name, ok(1/0), rows, error

licence 从环境变量 MAIRUI_LICENCE 或项目根 .env 读取，不会打印到输出。
"""

from __future__ import annotations

import argparse
import os
import time
from pathlib import Path

import pandas as pd
from mairui import Client

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "data" / "mairui" / "catalog"
EXPORT = ROOT / "data" / "mairui" / "exports"


def read_licence() -> str:
    lic = os.environ.get("MAIRUI_LICENCE", "").strip()
    if lic:
        return lic
    env_file = ROOT / ".env"
    for line in env_file.read_text(encoding="utf-8").splitlines():
        if line.startswith("MAIRUI_LICENCE="):
            return line.split("=", 1)[1].strip()
    raise SystemExit("未找到 MAIRUI_LICENCE（环境变量或 .env）")


def probe_one(api: Client, code: str, licence: str) -> tuple[int, int, str]:
    try:
        data = api.index_history(code, "d", lt=3)
        rows = len(data) if isinstance(data, list) else 0
        return (1 if rows > 0 else 0), rows, ""
    except Exception as exc:  # noqa: BLE001 - 记录任何错误即可
        msg = str(exc).replace(licence, "***")[:200]
        return 0, 0, msg


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--concept-sample", type=int, default=30,
                        help="随机抽多少个概念码探测（全量 2257 个太慢）")
    parser.add_argument("--pause", type=float, default=0.2)
    args = parser.parse_args()

    licence = read_licence()
    hs = pd.read_parquet(CATALOG / "hs_indices.parquet")
    concept = pd.read_parquet(CATALOG / "concept_indices.parquet")
    sw1 = pd.read_parquet(CATALOG / "industry_sw1.parquet")

    targets: list[tuple[str, str, str]] = []
    targets += [("hs", r.dm, r.mc) for r in hs.itertuples()]
    targets += [("concept", r.dm, r.mc) for r in concept.sample(
        min(args.concept_sample, len(concept)), random_state=1).itertuples()]
    targets += [("sw1", r.code, r.name) for r in sw1.itertuples()]

    rows_out = []
    with Client(licence=licence) as api:
        for i, (kind, code, name) in enumerate(targets, 1):
            ok, rows, err = probe_one(api, code, licence)
            rows_out.append({"kind": kind, "code": code, "name": name,
                             "ok": ok, "rows": rows, "error": err})
            print(f"[{i}/{len(targets)}] {kind} {code} {name} ok={ok} rows={rows}",
                  flush=True)
            time.sleep(args.pause)

    EXPORT.mkdir(parents=True, exist_ok=True)
    out = EXPORT / "index_downloadable_probe.csv"
    pd.DataFrame(rows_out).to_csv(out, index=False, encoding="utf-8-sig")
    print(f"写入 {out}", flush=True)


if __name__ == "__main__":
    main()
