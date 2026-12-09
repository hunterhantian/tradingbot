# 麦蕊智数 API 本机使用说明

更新日期：2026-12-09（北京时间）

本文整理自：

- **官方 Python SDK 源码仓库**：[github.com/MaiRuiApi/mairui](https://github.com/MaiRuiApi/mairui)（当前发版 `1.2.1`，与 PyPI 同名包）
- 仓库内文档：[README](https://github.com/MaiRuiApi/mairui/blob/main/README.md)、[API_METHOD_MAP.md](https://github.com/MaiRuiApi/mairui/blob/main/API_METHOD_MAP.md)、完整字段 [API.md](https://github.com/MaiRuiApi/mairui/blob/main/API.md)
- 官方 Postman 集合（本机 `Downloads/` 里的导入文件；**不要**把内联 licence 提交进 git）
- [Python SDK 说明页](https://www.mairuiapi.com/sdk)
- [沪深 A 股数据文档](https://www.mairuiapi.com/hsdata) / [沪深指数](https://www.mairuiapi.com/hszsdata)
- 交互调试页 [Playground](https://www.mairuiapi.com/playground)（打开时自行带上本机 licence，勿把带证 URL 贴进聊天或仓库）
- 本机已安装的 `mairui==1.2.1`，以及小样本脚本实测

运行位置与证书保管仍以 [ARCHITECTURE.md](ARCHITECTURE.md) 为准。拉取步骤见 [tools/README.md](../tools/README.md)。

## 安全约定

- `MAIRUI_LICENCE` 只放在本机 `/Users/hantian/tradingbot/.env`（或进程环境变量）。
- 不要写进 git、README、Postman 导出后的仓库副本、聊天记录。
- 官方 Postman 集合若把 licence 写进每条 URL，导入后应改成 Postman Environment 变量 `{{licence}}`，再删掉路径里的明文证书。
- 本仓库脚本遇到错误信息时会把 URL 里的证书抹成 `***`。

## 总览

| 项 | 内容 |
| --- | --- |
| 主站 | `https://api.mairuiapi.com` |
| Pro 完整历史域名 | `https://pro.mairuiapi.com`（`/history/full/`；走主站同路径会 302） |
| 鉴权 | 全部 **GET**；licence 在 **路径末段**，不是 Header |
| 公开接口规模 | Postman 对标可见文档约 **246** 条；SDK demo 串行约 200+ 公开方法 |
| 本仓库当前 SDK | PyPI `mairui==1.2.1`，源码 [MaiRuiApi/mairui](https://github.com/MaiRuiApi/mairui) |
| 本阶段目标 | 概念/行业清单 + 指数日线小样本，**不下单** |

一级分类（Postman）：沪深数据中心、沪深 A 股数据、沪深指数数据、京市 A 股、基金、量化因子、科创等。tradingbot 第一阶段主要用 **沪深 A 股列表/概念** 与 **沪深指数行情**。

## 官方 Python SDK

| 项 | 链接 / 说明 |
| --- | --- |
| GitHub | https://github.com/MaiRuiApi/mairui |
| PyPI | https://pypi.org/project/mairui/ |
| 安装 | `pip install -U mairui==1.2.1`（本机已装在 `.venv`） |
| 方法对照 | 仓库 [API_METHOD_MAP.md](https://github.com/MaiRuiApi/mairui/blob/main/API_METHOD_MAP.md) |
| 字段长文 | 仓库 [API.md](https://github.com/MaiRuiApi/mairui/blob/main/API.md) |
| 全接口 demo | 仓库 `demo/full_api/`（证书只读环境变量 `MAIRUI_LICENCE`） |

设计要点（摘自官方 README）：

- `requests.Session` 连接池；Gzip 由 requests 自动解压
- 对 `429/502/503/504` **指数退避重试**（仅 GET）
- 默认超时连接 5s / 读 60s；可用 `Client(..., timeout=..., max_retries=...)` 覆盖
- `api.map(fn, codes, max_workers=8)` 线程池批量拉多标的，适合灌数
- 异常：`MairuiAuthError` / `MairuiTimeoutError` / `MairuiHTTPError`

```bash
source /Users/hantian/tradingbot/.venv/bin/activate
python -c "import mairui; print(mairui.__version__)"
```

```python
import os
from mairui import Client

# 证书只从环境读取，不要写死在代码里
licence = os.environ["MAIRUI_LICENCE"]

with Client(licence=licence) as api:
    concept = api.sectors_list()                 # /hslt/sectorslist/{licence}
    tree = api.concept_tree()                    # /hszg/list/{licence}
    indices = api.index_list()                   # /hsindex/list/{licence}
    bars = api.index_history("000001.SH", "d", lt=120)   # 指数：无除权参数
    stock = api.stock_history("000001.SZ", "d", "f", lt=120)  # 股票：有除权
    # 多标的并发示例
    batch = api.map(
        api.index_history,
        ["000001.SH", "399001.SZ"],
        period="d",
        lt=5,
        max_workers=8,
    )
```

官网文档入口与 SDK 自述一致：沪深以 [hsdata](https://www.mairuiapi.com/hsdata) 为主；指数见 [hszsdata](https://www.mairuiapi.com/hszsdata)。Playground 适合单条试调；批量落盘用本仓库 `tools/fetch_mairui_sample.py`。

## 和本项目相关的接口

### 1. 清单类

| 用途 | HTTP | SDK | 说明 |
| --- | --- | --- | --- |
| 概念指数列表 | `GET /hslt/sectorslist/{licence}` | `sectors_list()` | 字段含 `dm` / `mc`；示例代码形态 `101076.BKZS` |
| 股票列表 | `GET /hslt/list/{licence}` | `stock_list()` | 后续个股行情入参 |
| 一级市场板块列表 | `GET /hslt/primarylist/{licence}` | `primary_sectors_list()` | 板块名称才能查成分，不能拿「概念指数」分类词去查 |
| 板块成分 | `GET /hslt/sectors/{板块名}/{licence}` | `sector_detail(name)` | 参数是一级市场板块名 |
| 指数/行业/概念树 | `GET /hszg/list/{licence}` | `concept_tree()` | `isleaf=1` 的 `code` 可查相关股票；申万一级如 `sw_mt` |
| 树节点 → 股票 | `GET /hszg/gg/{code}/{licence}` | `stocks_of_concept(code)` | |
| 沪深主要指数列表 | `GET /hsindex/list/{licence}` | `index_list()` | **指数行情**应优先用这里的代码（如 `000001.SH`） |

**重要区分**

- `*.BKZS`：概念指数列表里的券商概念指数代码。
- `sw_*`：概念树里的**分类代码**，用来找成分股，**不是** `index_history` 的行情代码。
- `000001.SH` 一类：`index_list` 给出的沪深指数行情代码，文档明确用于指数历史/最新分时。

### 2. 行情类（指数）

| 用途 | HTTP | SDK | 周期 / 复权 |
| --- | --- | --- | --- |
| 指数历史 | `GET /hsindex/history/{code}/{period}/{licence}` | `index_history(code, period, st=, et=, lt=)` | 周期：`5/15/30/60/d/w/m/y`；**路径无除权参数** |
| 指数最新 | `GET /hsindex/latest/{code}/{period}/{licence}` | `index_latest(...)` | 同上 |
| 当日分钟增量 | `GET /hsindex/today/{code}/{period}/{licence}` | （脚本尚未封装） | 仅分钟；盘中增量，收盘后自行与历史按时间戳去重合并 |
| 指数 1 分钟 Pro | `.../hsindex/pro/history|latest/.../1/{licence}` | 需 Pro | `period=1` 为 Quant Pro |
| 完整历史分钟 Pro | `https://pro.mairuiapi.com/hsindex/history/full/{code}/{period}/{licence}` | 需 Pro | 可按 `year=` 切片；限流约每分钟 60 次 |

`st` / `et` 格式：`YYYYMMDD` 或 `YYYYMMDDhhmmss`。不设时间则全历史；`lt` 限制最新条数。本仓库小样本第一次只用 `lt`，增量时再带 `st`。

本地落盘时，指数点位统一标成 `adjust=index`（因为接口本身没有除权参数），目录为 `data/mairui/bars/d/adjust-index/`。

### 3. 行情类（股票，后续用）

| 用途 | HTTP | SDK | 复权 |
| --- | --- | --- | --- |
| 股票历史 | `GET /hsstock/history/{code}/{period}/{div}/{licence}` | `stock_history(code, period, dividend, ...)` | 日线及以上：`n/f/b/fr/br`；**分钟只有 `n`** |
| 股票最新 | `GET /hsstock/latest/...` | `stock_latest(...)` | 同上 |
| 当日分钟增量 | `GET /hsstock/today/{code}/{period}/{licence}` | — | 无除权段；推荐「历史全量 + 当日增量」 |

方案里若要「前复权」，股票日线可用 `f`；分钟线官方只有不复权，本地换算是后话。

## 本机实测（2026-12-09）

调用方式：官方 SDK `mairui==1.2.1`（已装在 `.venv`），脚本内 `with Client(licence=...) as api:`。

```bash
cd /Users/hantian/tradingbot
source .venv/bin/activate
# 概念码日线当前不可用；用沪深指数列表验证行情
python tools/fetch_mairui_sample.py --bars-from index --limit 20 --bars 120
```

| 结果 | 状态 |
| --- | --- |
| `catalog/concept_indices.parquet` | 成功，2257 行 |
| `catalog/industry_sw1.parquet` | 成功，31 行 |
| `catalog/hs_indices.parquet` | 成功，612 行（`dm/mc/jys`） |
| `*.BKZS` → `index_history` | HTTP **503**，不用作行情入参 |
| `index_list` 代码 → `index_history` | **成功**：20 文件 × 120 根日线 |
| 增量二次跑 | `st>=last_day`，拉取 1 根后去重，仍为 120 行 |

日线列：`t,o,h,l,c,pc,v,a,sf` + 脚本附加 `code,name,period,adjust,source_method`。`adjust=index`（接口无除权参数）。

15 分钟小样本（同日）：

```bash
python tools/fetch_mairui_sample.py --bars-from index --period 15 --limit 20 --bars 120
```

| 结果 | 状态 |
| --- | --- |
| `bars/15/adjust-n/*.parquet` | 20 × 120 根成功 |
| `adjust` | **`n`（不复权）**；分钟官方无前复权 |
| `t` | 含时分，如 `2026-12-09 11:30:00` |
| 前复权换算器 | **未做**（路线图第 4 步只记缺口） |

详见 [tools/README.md](../tools/README.md)。

## Postman 怎么用

1. 导入官方集合（246 条 GET）。
2. 新建 Environment，变量名 `licence`，值只放本机。
3. 把请求 URL 末段明文证书替换为 `{{licence}}`。
4. 主站试调 `api.mairuiapi.com`；完整历史分钟再改 `pro.mairuiapi.com`。
5. 与本项目对照时，优先看文件夹：**沪深 A 股数据 → 股票列表 / 指数、行业、概念**，以及 **沪深指数数据 → 指数列表 / 行情数据**。

不要把「已填好 licence 的集合」复制进本仓库。

## 和脚本的对应关系

| 脚本行为 | API / SDK |
| --- | --- |
| 写概念清单 | `sectors_list` → `catalog/concept_indices.parquet` |
| 写申万一级 | `concept_tree` 过滤 `type2=0` 叶子 → `catalog/industry_sw1.parquet` |
| 默认拉日线 | 对概念 `dm` 调 `index_history(code, "d", lt=...)` |
| `--bars-from index` | `index_list` + `index_history` |
| 增量 | 读 watermark 的 `last_bar_time`，再请求时带 `st=`，按 `(code, t)` 去重 |
| 证书 | 环境变量优先，否则读仓库根目录 `.env` |

## 官方链接（不含证书）

- Python SDK 源码：https://github.com/MaiRuiApi/mairui
- PyPI：https://pypi.org/project/mairui/
- SDK 说明页：https://www.mairuiapi.com/sdk
- 沪深 A 股：https://www.mairuiapi.com/hsdata
- 沪深指数：https://www.mairuiapi.com/hszsdata
- Playground：https://www.mairuiapi.com/playground （自行追加 licence 查询参数）
