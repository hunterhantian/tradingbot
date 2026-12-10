# tradingbot 开发规划

更新日期：2026-12-10（北京时间）

这份清单记录整体进度：已经做完什么、现在先做什么、哪些先放下。运行位置以 [docs/ARCHITECTURE.md](ARCHITECTURE.md) 为准。麦蕊方案仍见 [tools/mairui-backtrader-plan.md](../tools/mairui-backtrader-plan.md)。Crypto 下载过程见 [docs/CRYPTO_PROGRESS.md](CRYPTO_PROGRESS.md)。Backtrader 用法见 [docs/BACKTRADER_SUMMARY.md](BACKTRADER_SUMMARY.md)。

2026-12-09 晚用户口述的工具结论和回测需求写在本版正文里。2026-12-09 路线图原来的下一步（用 Backtrader 读本地 BTC 现货 30 分钟线，跑通一次最小回测）原样留在文末「历史」一节。安装状态按 2026-12-10 对 Mac mini `/Users/hantian/tradingbot` 的核对来写。

**采用**是路线图里的选择。**已安装**是 `.venv` 里实际有的包。两件事分开写。采用 NautilusTrader 不等于已经安装。

## 当前主线

用户已有稳定盈利的手工交易方法，主要瓶颈是盯盘。希望 AI 作为助手，而不是完全替代。交易本质是数学游戏。币安官方 CSV 已经下够，准备做回测。

这一轮仍然先做 crypto 回测。A 股继续先放下。仓库里还没有回测脚本，也还没有跑过一次回测。这次只更新路线图，不开始写回测代码。

**当前采用的主引擎是 NautilusTrader（开源，Rust 内核 + Python 策略层）。** 用它做这条多品种截面、事件驱动回测。它适合多品种截面，性能较好。2026-12-10 核对：本机 `.venv` 里没有 `nautilus_trader`，尚未安装。

Backtrader 已安装（`1.9.78.123`），也能做模拟盯盘。规模扩大后性能会下降。路线图里保留它为已安装、可对照，不再作为 250 品种截面的下一步主引擎。

**下一步：先搭 NautilusTrader 的回测框架，接入本地币安 30 分钟 CSV；再做截面权重策略；再做固定权重指数的可视化。** 这三步都服务于「规律 + 案例 → 外推 → 回测验证」。

趋势温度和相对强弱的公式仍未定义。指标公式没确认前不自行补公式。

## 工作方式

外推是核心工作方式之一。链路是：

**规律 + 案例 → 外推 → 回测验证。**

用户带来自己发现的规律和案例。AI 在此基础上外推更多可能的规律变体或目标，再用回测验证。回测框架、截面权重策略、固定权重指数的可视化，这三步都为这条链路服务。

## 回测需求（2026-12-09 晚）

- 250 个品种的 30 分钟 K 线。
- 每出来一根新的对齐 K 线，就整体重新计算一次截面权重，再在这些 K 线中重新选择和判断。
- 不是简单的几根 K 线反复交易，而是全市场截面重新评估。
- 未来可能扩展到 5000 个标的。
- 需要模拟盯盘：事件驱动、严格时间顺序。
- 想合成固定权重指数，并用眼睛看效果。

## 工具结论（2026-12-09 晚口述；安装状态为 2026-12-10 本机核对）

「采用」表示这条回测路径当前选定它。「已安装 / 尚未安装」只表示 Mac mini `/Users/hantian/tradingbot` 的 `.venv` 里有没有这个包。

| 工具 | 路线图角色 | 本机 `.venv`（2026-12-10） |
| --- | --- | --- |
| NautilusTrader | 采用。多品种截面、事件驱动回测的主选。开源，Rust 内核 + Python 策略层。适合多品种截面，性能较好。 | 尚未安装。没有 `nautilus_trader`。 |
| Backtrader | 已安装，可对照。也能做模拟盯盘。规模扩大后性能会下降。250 品种截面的下一步主引擎是 NautilusTrader。 | 已安装，`backtrader 1.9.78.123`。 |
| Plotly（HTML Tearsheet） | Nautilus 没有原生图形界面，主要靠 HTML Tearsheet（Plotly）和策略内计算。 | 尚未安装。没有 `plotly`。 |
| numpy | 策略层用来算固定权重指数。 | 已安装，`2.5.5`。 |
| pandas | 读 CSV、整理 K 线。 | 已安装，`2.3.3`。 |

币安 CSV 的导入路径是 Nautilus 的 `BarDataWrangler` + Parquet catalog。这是采用的接法。Nautilus 尚未安装，这条导入还没有在本机跑过。

250 个成分的固定权重指数，在策略层用 numpy 自己算，例如 `np.dot(prices, weights)`，不依赖 `SyntheticInstrument`。

已有骨架，这里只记录，这次不实现：

- 币安 CSV 加载到 Nautilus 的示例。
- `UniverseWeightStrategy`：`on_bar` 收集各品种最新 bar，同一时间戳都更新后触发 `recalculate_weights_and_trade`。
- `weights = np.array([0.004] * 250)`。

## hunter 方法

本机有 `docs/hunter方法.md`。GitHub `main` 的 `docs/` 里没有这份文件。这次不把它新增进仓库，路线图只指向它。

其中「1. 核心思路」新增了 d 点。原话：「这种模式会在所有的事件尺度上都存在，月线，周线，日线，30min，5min，根据交易持仓预期的不同，在不同的时间周期上操作。」「事件尺度」按原文保留。

## 分工与位置

- **Grok Build**：写代码、改脚本。
- **trading bot**：定范围、核对结果、和用户对齐交易逻辑。
- **用户（Mac mini）**：本机运行、保存密钥、保存全量数据。

本地目录是 `/Users/hantian/tradingbot`。2026-12-10 再核对：这个目录仍然不是 git 仓库。代码和文档以 GitHub `main` 为准，数据留在本机 `data/`，不进 git。

`MAIRUI_LICENCE`、`TUSHARE_TOKEN` 只放本机 `.env`，不进聊天，不进 git。

## 全局状态（2026-12-10）

| 事项 | 状态 | 位置 |
| --- | --- | --- |
| 架构：主程序和数据仓在 Mac mini | 已完成 | `docs/ARCHITECTURE.md` |
| 代码和文档同步到 GitHub | 已完成 | `main`，不含 `data/`、`.venv`、`.env` |
| 本机目录是 git 仓库 | 否 | `/Users/hantian/tradingbot`，2026-12-10 仍不是 |
| Backtrader | 已安装，可对照 | 本机 `.venv`，`backtrader 1.9.78.123`。250 品种截面的下一步主引擎是 NautilusTrader |
| numpy | 已安装 | 本机 `.venv`，`2.5.5` |
| pandas | 已安装 | 本机 `.venv`，`2.3.3` |
| NautilusTrader | 采用为主选，尚未安装 | 本机 `.venv` 里没有 `nautilus_trader` |
| plotly | 尚未安装 | 本机 `.venv` 里没有 `plotly`。HTML Tearsheet 要用它 |
| Crypto 本地数据 | 已下载 | `data/binance-top200-data/`，其下有 `spot_klines_30m`、`spot_klines_15m`、`um_klines_30m` |
| U 本位 30 分钟线 | 已下载 | `um_klines_30m/`，226 个 CSV。抽查 `0GUSDT_30m.csv` 无持仓量列 |
| Crypto 回测 | 未做 | 没有回测脚本。这次不写回测代码 |
| 2026-12-09 的 BTC 最小回测 | 未做，保留为历史 | 当时的下一步是 Backtrader 读 BTC 现货 30 分钟线 |
| 麦蕊日线、15 分钟线小样本 | 已完成 | `data/mairui/` |
| 麦蕊概念指数 `*.BKZS` 行情 | 阻塞 | `index_history` 返回 HTTP 503 |
| 申万三级日线（AkShare） | 已落盘 | `data/akshare/bars/d/sw3/`，337 个 Parquet |
| 申万三级日线（Tushare） | 未形成行情库 | 只有清单和错误记录 |
| 趋势温度、相对强弱公式 | 未定义 | 不写这两个指标的计算代码 |
| `docs/hunter方法.md` | 只在本机 | GitHub `main` 的 `docs/` 里没有。这次不新增进仓库 |

## Crypto：本轮要测的部分

数据目录：`data/binance-top200-data/`（已从项目根目录挪到 `data/` 下）。

2026-12-10 核对，这个目录下有 `spot_klines_30m`、`spot_klines_15m`、`um_klines_30m`。下面现货表仍是 2026-12-09 的实测，本版没有重数现货文件。

| 内容 | 实测（2026-12-09） |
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

按 2026-12-09 的清点，可用的 30 分钟现货样本是 174 个满额加 6 个新上线，共 180 个。12 个没有可用 K 线，先不要算进回测池。

### U 本位 30 分钟线（2026-12-10 抽查）

`um_klines_30m/` 有 226 个 CSV。抽查 `0GUSDT_30m.csv`，表头是：

`open_time,open,high,low,close,volume,close_time,quote_volume,count,taker_buy_volume,taker_buy_quote_volume,ignore`

没有持仓量列。

### 仍然成立的数据约束

- 10 个空 CSV、两个中文交易对的整理另做。需要时再补下、再清理。
- 15 分钟线目前只有 BTC 的长历史。不要把它当成前 100 或前 200 的 15 分钟库。
- 现货文件现在是 CSV。Nautilus 的导入路径是 `BarDataWrangler` + Parquet catalog。转 Parquet 属于以后搭框架时的事，这次不做。

## 当前下一步

顺序固定，三步都服务于「规律 + 案例 → 外推 → 回测验证」。这次不写回测代码。

1. 先搭 NautilusTrader 的回测框架，接入本地币安 30 分钟 CSV。导入用 `BarDataWrangler` + Parquet catalog。NautilusTrader 当前尚未安装，搭框架时再装，装上之前不能把它写成已安装。
2. 再做截面权重策略。目标是 250 个品种的 30 分钟线：每出来一根新的对齐 K 线，就整体重新计算一次截面权重，再在这些 K 线中重新选择和判断。事件驱动，严格时间顺序，用来模拟盯盘。骨架 `UniverseWeightStrategy` 只记录在上面，这次不实现。
3. 再做固定权重指数的可视化。250 个成分在策略层用 numpy 算，例如 `np.dot(prices, weights)`，不依赖 `SyntheticInstrument`。Nautilus 没有原生图形界面，主要靠 HTML Tearsheet（Plotly）和策略内计算。plotly 当前尚未安装。

未来品种可能扩到 5000 个。主选放在 NautilusTrader 上，是为了这条截面在规模变大之后仍然按事件、按时间顺序重算。Backtrader 留在本机作对照。

## 历史：2026-12-09 的下一步

下面是 2026-12-09 路线图里的原结论，保留为历史。当前主引擎和「当前下一步」以本版（2026-12-10）为准。这条最小回测没有做。

这一轮先用 crypto 做回测测试，不先做 A 股策略。

本地 crypto 数据已经下好，Backtrader 已装在 Mac mini 的 `.venv` 里（`backtrader 1.9.78.123`）。仓库里还没有回测脚本，也还没有跑过一次回测。

**下一步：用 Backtrader 读本地 BTC 现货 30 分钟线，跑通一次最小回测，并用 Analyzers 导出可核对的绩效。**

趋势温度和相对强弱的公式仍未定义。crypto 最小回测先只验证数据接入和回测链路，不自行假设这两个公式。

### Crypto 下一步（2026-12-09 原文）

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

A 股继续先放下。当前先走 crypto 的 NautilusTrader 三步，除非用户改优先级。

## 现在不要做的事

- 不要把 `data/`、`binance-top200-data`、`.venv`、`.env` 同步到 GitHub。
- 不要把 licence 或 token 写进仓库或聊天。
- 不要把正式数据湖放在助手电脑上。
- 指标公式没确认前，不要写趋势温度和相对强弱的计算代码。
- 不下单。任何实盘或改仓都要用户本人先批准。
- 本版（2026-12-10）只改路线图，不附带回测代码。`UniverseWeightStrategy` 和币安 CSV 加载示例只记录；开始搭框架时再写代码。
- 不要把本机 `docs/hunter方法.md` 新增进仓库。
- 不要把「采用」或「主选」写成「已经安装」。NautilusTrader 和 plotly 目前都还没装。
