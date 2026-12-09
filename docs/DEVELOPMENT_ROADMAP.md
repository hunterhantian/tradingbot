# tradingbot 开发规划

更新日期：2026-12-09（北京时间）

这份清单记录整体进度：已经做完什么、现在先做什么、哪些先放下。运行位置以 [docs/ARCHITECTURE.md](ARCHITECTURE.md) 为准。麦蕊方案仍见 [tools/mairui-backtrader-plan.md](../tools/mairui-backtrader-plan.md)。Crypto 下载过程见 [docs/CRYPTO_PROGRESS.md](CRYPTO_PROGRESS.md)。Backtrader 用法见 [docs/BACKTRADER_SUMMARY.md](BACKTRADER_SUMMARY.md)。

## 当前主线

这一轮先用 crypto 做回测测试，不先做 A 股策略。

本地 crypto 数据已经下好，Backtrader 已装在 Mac mini 的 `.venv` 里（`backtrader 1.9.78.123`）。仓库里还没有回测脚本，也还没有跑过一次回测。

**下一步：用 Backtrader 读本地 BTC 现货 30 分钟线，跑通一次最小回测，并用 Analyzers 导出可核对的绩效。**

趋势温度和相对强弱的公式仍未定义。crypto 最小回测先只验证数据接入和回测链路，不自行假设这两个公式。

## 分工与位置

- **Grok Build**：写代码、改脚本。
- **trading bot**：定范围、核对结果、和用户对齐交易逻辑。
- **用户（Mac mini）**：本机运行、保存密钥、保存全量数据。

本地目录是 `/Users/hantian/tradingbot`。这个目录仍然不是 git 仓库。代码和文档以 GitHub `main` 为准，数据留在本机 `data/`，不进 git。

`MAIRUI_LICENCE`、`TUSHARE_TOKEN` 只放本机 `.env`，不进聊天，不进 git。

## 全局状态（2026-12-09）

| 事项 | 状态 | 位置 |
| --- | --- | --- |
| 架构：主程序和数据仓在 Mac mini | 已完成 | `docs/ARCHITECTURE.md` |
| 代码和文档同步到 GitHub | 已完成 | `main`，不含 `data/`、`.venv`、`.env` |
| Backtrader | 已安装 | 本机 `.venv`，版本 `1.9.78.123` |
| Crypto 本地数据 | 已下载 | `data/binance-top200-data/` |
| Crypto 最小回测 | 未做 | 没有回测脚本 |
| 麦蕊日线、15 分钟线小样本 | 已完成 | `data/mairui/` |
| 麦蕊概念指数 `*.BKZS` 行情 | 阻塞 | `index_history` 返回 HTTP 503 |
| 申万三级日线（AkShare） | 已落盘 | `data/akshare/bars/d/sw3/`，337 个 Parquet |
| 申万三级日线（Tushare） | 未形成行情库 | 只有清单和错误记录 |
| 趋势温度、相对强弱公式 | 未定义 | 不写这两个指标的计算代码 |

## Crypto：本轮要测的部分

数据目录：`data/binance-top200-data/`（已从项目根目录挪到 `data/` 下）。

| 内容 | 实测 |
| --- | --- |
| 现货 30 分钟线 | `spot_klines_30m/`。目录里 191 个文件，其中 1 个是 `download_summary.csv` |
| 满额 30 分钟线 | 174 个交易对，每个 8,784 根。BTC 从 2026-06-09 00:00 UTC 到 2026-12-08 23:30 UTC |
| 新上线、从上市日起连续 | 6 个：`HYPEUSDT`、`GRAMUSDT`、`AEROUSDT`、`MONUSDT`、`MUBUSDT`、`MARSCOINUSDT` |
| 只有表头、没有 K 线 | 10 个：`XMRUSDT`、`LITUSDT`、`BTTUSDT`、`BEAMUSDT`、`AUTOUSDT`、`PROSUSDT`、`HNTUSDT`、`ELFUSDT`、`GALUSDT`、`PDAUSDT` |
| 中文交易对下载失败 | 2 个：`币安人生USDT`、`牛来USDT`。汇总里记录为 URL 编码错误，本地没有对应 CSV |
| 现货 15 分钟线 | 只有 `spot_klines_15m/BTCUSDT_15m.csv`，138,043 根，2023-01-01 00:00 UTC 到 2026-12-08 23:45 UTC |
| 市值榜 | `top200_market_cap.csv`、`top300_market_cap.csv`、`top500_market_cap.csv` |
| 下载脚本 | `fetch_top200_list.py`、`download_spot_klines.py`，和数据放在同一目录，不进 git |
| 文件格式 | CSV，不是 Parquet。列是 Binance K 线原始列，`open_time` 为 13 位毫秒 |

可用的 30 分钟现货样本是 174 个满额加 6 个新上线，共 180 个。12 个没有可用 K 线，先不要算进回测池。

### Crypto 下一步

1. 最小回测：Backtrader 通过 `pandas` 读取 `BTCUSDT_30m.csv`，把毫秒 `open_time` 转成时间索引，用 `bt.feeds.PandasData` 接入。先用一个不依赖趋势温度、相对强弱公式的占位逻辑，只证明能跑完并导出结果。
2. 结果用 Analyzers 导出数值。不依赖 `cerebro.plot()`。
3. 确认链路后，再扩到多个已有 30 分钟线的交易对。
4. 数据整理另做，不挡最小回测：清理 10 个空 CSV；两个中文交易对按需补下；需要时再把 CSV 转成 Parquet。
5. 15 分钟线目前只有 BTC 的长历史。不要把它当成前 100 或前 200 的 15 分钟库。

## A 股：先放下，保留已有结果

原计划是麦蕊拉 A 股概念指数和行业指数，再用 Backtrader 做「趋势温度 + 相对强弱」双重过滤。这条线的数据小样本已经做过，策略还没开始。

- 麦蕊：沪深指数日线、15 分钟线各 20 个小样本已落盘。概念指数 `*.BKZS` 拉行情失败（HTTP 503）。分钟线官方只有不复权 `n`。
- 申万三级：AkShare 已落下 337 个日线 Parquet。Tushare 这边只有清单和错误记录，没有日线库。
- 两个指标的公式、窗口、阈值没有定义。确认之前不写计算代码。

A 股策略排在 crypto 最小回测之后，除非用户改优先级。

## 现在不要做的事

- 不要把 `data/`、`binance-top200-data`、`.venv`、`.env` 同步到 GitHub。
- 不要把 licence 或 token 写进仓库或聊天。
- 不要把正式数据湖放在助手电脑上。
- 指标公式没确认前，不要写趋势温度和相对强弱的计算代码。
- 不下单。任何实盘或改仓都要用户本人先批准。
