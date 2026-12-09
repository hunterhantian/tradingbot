# 麦蕊小样本拉取

当前阶段对应 `tools/mairui-backtrader-plan.md` 的起步：装好 Python 环境，把概念指数 / 申万一级行业清单和少量日线拉到本机，确认字段。趋势温度、相对强弱和回测策略还没写。脚本不下单，也不建定时任务。

数据与证书留在跑脚本的这台机器上（见 `docs/ARCHITECTURE.md`）。正式数据仓不要放在共享助手环境里。`.env` 已被 git 忽略。

## 安装（Mac）

需要 Python 3.10 或更高。

```bash
cd /path/to/tradingbot
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -U pip
python -m pip install -r requirements.txt
python -c "import backtrader, pandas, mairui, pyarrow, duckdb; print('ok', mairui.__version__)"
```

`requirements.txt` 里的上界是为了在 Python 3.10 上能装上：pandas 3、pyarrow 26、duckdb 2 需要 Python 3.11+。

## 证书

麦蕊 licence 单独申请，不要写进 git。

```bash
cp .env.example .env
```

编辑 `.env`，只在本机填上：

```bash
MAIRUI_LICENCE=你的证书
```

进程环境变量优先于 `.env`。脚本在证书为空时直接退出，不会发请求。

## 跑小样本

默认：完整概念指数清单（`sectors_list`）、申万一级行业节点（`concept_tree` 里 `type2=0` 的叶子），再对代码排序后的前 20 个概念指数拉日线（`index_history`，`lt=120`）。

```bash
python tools/fetch_mairui_sample.py --limit 20 --bars 120
```

计划里的验证区间是 20～50 个指数，例如 `--limit 50`。

输出在 `data/mairui/`（git 忽略）：

| 路径 | 内容 |
| --- | --- |
| `catalog/concept_indices.parquet` | 概念指数清单，代码字段 `dm`（如 `101076.BKZS`） |
| `catalog/industry_sw1.parquet` | 申万一级行业节点，代码如 `sw_mt`。这是分类代码，不是 `index_history` 的行情代码，所以本脚本不拿它们去拉 K 线 |
| `bars/d/adjust-index/<代码>.parquet` | 日线。`adjust` 列为 `index` |
| `meta/watermarks.parquet` | 每个代码的首尾交易时间、行数、调整标记，供以后增量更新 |
| `meta/bar_errors.parquet` | 仅在有失败时出现 |

再跑一次时，已有本地 K 线的代码会带上 `st=最近一根的日期`，重拉当天并追加更新的日子，按 `(code, t)` 去重。第一次只用 `lt`，不会把接口上的全部历史都拖下来。

申万行业代码不能直接当指数行情代码。若概念指数代码（`*.BKZS`）被 `index_history` 拒绝，清单仍会落盘，并用退出码 1 停下来。这时改用文档里的沪深指数列表示例确认日线字段：

```bash
python tools/fetch_mairui_sample.py --bars-from index --limit 20 --bars 120
```

这会多写 `catalog/hs_indices.parquet`（`index_list`）。

证书没填时退出码是 2。清单写成功但一根日线都没落下时退出码是 1，失败原因在 `meta/bar_errors.parquet`（证书已被抹掉）。部分代码失败、其余已写入时退出码是 0。

只拉清单、不拉 K 线：

```bash
python tools/fetch_mairui_sample.py --skip-bars
```

换一块本机磁盘时：

```bash
python tools/fetch_mairui_sample.py --data-dir /Volumes/market-data/mairui
```

## 看字段

```bash
python - <<'PY'
import pandas as pd
print(pd.read_parquet("data/mairui/catalog/concept_indices.parquet").head())
print(pd.read_parquet("data/mairui/meta/watermarks.parquet"))
PY
```

DuckDB 只用来查询这些 Parquet，脚本本身不创建 `.duckdb` 文件：

```bash
duckdb -c "SELECT code, adjust, last_bar_time, row_count FROM 'data/mairui/meta/watermarks.parquet'"
```

## 复权

`index_history(code, period, st=, et=, lt=)` 没有除权参数，指数点位按 `adjust=index` 记在列名和目录 `bars/d/adjust-index/` 里。

股票日线以后再用 `stock_history(code, "d", "f", ...)`。官网日线除权参数：`n` 不复权，`f` 前复权，`b` 后复权，`fr` / `br` 等比复权。分钟线文档只支持 `n`。这一步不做分钟线，也不做分钟复权换算。

## 这一步没有做的事

- 趋势温度、相对强弱、Backtrader 策略
- 实盘下单
- 定时增量或盯盘
