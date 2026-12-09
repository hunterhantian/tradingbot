# tradingbot 开发规划

更新日期：2026-12-09（北京时间）

这份清单用来看整体开发事项：已经做完什么、现在卡在哪、后面按什么顺序做。技术方案仍以 [tools/mairui-backtrader-plan.md](../tools/mairui-backtrader-plan.md) 为准，运行位置以 [docs/ARCHITECTURE.md](ARCHITECTURE.md) 为准。

## 目标

用麦蕊智数拉取 A 股概念指数和行业指数，先做日线，再做 15 分钟线，在本地用 Backtrader 回测「趋势温度 + 相对强弱」双重过滤。

- 只在趋势温度较好的区间考虑交易（方案举例：温 / 热 / 沸）。
- 同一时点按相对强弱做截面排名，优先排名靠前的标的。
- 两个条件同时满足才入选。
- 日线定期调仓，方案建议 5～10 日。
- 先用 20～50 个指数验证，再扩大。
- 不下单。任何实盘或改仓都要用户本人先批准。

## 分工

- **Grok Build**：写代码、改脚本，通过 pull request 提交。
- **trading bot**：定范围、核对结果、和用户对齐交易逻辑。不重做基本面。
- **用户（Mac mini）**：本机运行、保存 licence、保存全量数据。合并 pull request 由用户决定。

运行机器是常开的 Mac mini。本地目录是 `/Users/hantian/tradingbot`。`MAIRUI_LICENCE` 只放这台机器的 `.env`，不进聊天，不进 git。

## 当前状态（2026-12-09）

| 事项 | 状态 | 位置 |
| --- | --- | --- |
| 架构约定：主程序和数据仓在用户的 Mac mini | 已完成 | `docs/ARCHITECTURE.md`，[PR #1](https://github.com/hunterhantian/tradingbot/pull/1) 已合并 |
| 技术方案入库 | 已完成 | `tools/mairui-backtrader-plan.md` |
| Python 环境骨架、依赖、小样本拉取脚本 | 已完成 | PR #2、#3 已合并进 `main`；本机已 zip 同步 |
| 麦蕊 licence | 已完成 | 本机 `.env`（不进 git） |
| Mac mini 项目目录 | 部分完成 | 文件已齐；仍不是 git 仓库（无 CLT）。可用 zip 同步 |
| Python / `.venv` / 官方 SDK | 已完成 | Python 3.13.18 + `mairui==1.2.1` 等 |
| 麦蕊数据验证（日线小样本） | 已完成 | `data/mairui/bars/d/adjust-index/` |
| 15 分钟线小样本 | 已完成 | `data/mairui/bars/15/adjust-n/`（不复权 `n`） |
| 概念指数 `*.BKZS` 行情 | 阻塞 | `index_history` 返回 HTTP 503；改用 `index_list` 代码验证链路 |
| 趋势温度、相对强弱的计算公式 | 未定义 | 方案只有档位名称，无窗口/阈值 |
| Backtrader 策略与最小回测 | 未做 | |

**当前下一步：第 5 步（定义趋势温度与相对强弱公式，需用户确认）。**

## 开发顺序

按顺序做。前一项的完成标准没达到，不开始后一项的策略部分。

### 1. 把骨架合进 main，并同步到 Mac mini

- [x] 审阅并合并 [PR #2](https://github.com/hunterhantian/tradingbot/pull/2)（以及 roadmap PR #3）。
- [x] 让 Mac mini 上的 `/Users/hantian/tradingbot` 拿到合并后的文件（zip 同步；保留 `.env`）。
- [x] 确认 `.env` 仍在项目根目录，且没有被提交。

完成标准：Mac mini 的项目里有 `requirements.txt`、`tools/fetch_mairui_sample.py`、`tools/README.md`，并且 `.env` 还在。**已达成。**

### 2. 在 Mac mini 装环境

- [x] Python 3.10 或更高（本机 3.13.18，经 `uv` 安装）。
- [x] 创建 `.venv`，安装 `requirements.txt`（`mairui`、`backtrader`、`pandas`、`pyarrow`、`duckdb`）。

完成标准：能 import 这些包。**已达成。** 数据调用统一用官方 SDK [MaiRuiApi/mairui](https://github.com/MaiRuiApi/mairui) `1.2.1`。

### 3. 麦蕊数据验证

- [x] 运行：`python tools/fetch_mairui_sample.py --limit 20 --bars 120`（概念码日线失败，清单已落盘）。
- [x] 概念指数清单、申万一级行业清单已落下（2257 / 31 行）。
- [x] 概念指数代码（`*.BKZS`）用 `index_history` **不可用**（HTTP 503）。
- [x] 改跑 `--bars-from index --limit 20 --bars 120`，沪深指数日线成功。
- [x] 记下实际字段名与复权标记（见下表；`adjust=index`）。
- [x] 再跑一次确认增量：带 `st>=最近一天`，按 `(code, t)` 去重后行数仍为 120。

完成标准：至少有一小批真实日线 Parquet，字段清单写回本文件或 `tools/README.md`。申万一级 `sw_*` 是分类代码，不拿去拉 K 线。**已达成。**

| 落盘 | 结果 |
| --- | --- |
| `catalog/concept_indices.parquet` | 2257 行 |
| `catalog/industry_sw1.parquet` | 31 行（`sw_*`，不拉 K 线） |
| `catalog/hs_indices.parquet` | 612 行 |
| `bars/d/adjust-index/*.parquet` | 20 个指数 × 120 根日线 |
| `meta/watermarks.parquet` | 20 行水位 |

日线字段（`index_history`，官方 SDK）：

| 字段 | 含义 |
| --- | --- |
| `t` | 交易日 |
| `o` / `h` / `l` / `c` | 开 / 高 / 低 / 收 |
| `pc` | 昨收 |
| `v` / `a` | 成交量 / 成交额 |
| `sf` | 实测为 0.0 |
| `code` / `name` / `period` / `adjust` / `source_method` | 脚本附加；`period=d`，`adjust=index`，`source_method=index_history` |

更多说明见 [tools/README.md](../tools/README.md)、[docs/MAIRUI_API.md](MAIRUI_API.md)。

### 4. 补 15 分钟线的小样本

- [x] 日线字段确认后，用官方 SDK 拉 15 分钟线：`python tools/fetch_mairui_sample.py --bars-from index --period 15 --limit 20 --bars 120`。
- [x] 分钟线按官方口径记为不复权 `n`（目录 `bars/15/adjust-n/`，列 `adjust=n`）。
- [x] 记录前复权缺口：方案建议前复权；股票日线可用 `f`；**分钟线官方只有不复权**，指数 `index_history` 本身也无除权参数。本阶段**不做**本地分钟前复权换算器。

完成标准：15 分钟样本落盘，并写明它是不复权。**已达成。**

| 落盘 | 结果 |
| --- | --- |
| `bars/15/adjust-n/*.parquet` | 20 个指数 × 120 根 |
| `t` 形态 | 含时分，如 `2026-12-09 11:30:00` |
| 字段 | 与日线相同：`t,o,h,l,c,pc,v,a,sf` + 脚本附加列；`period=15`，`adjust=n` |

### 5. 定义两个指标（写策略之前 · 下一步）

这两项需要用户确认，代码不要自行假设公式。

- [ ] **趋势温度**：用什么价格、什么窗口、七档（冻 / 寒 / 凉 / 平 / 温 / 热 / 沸）的分界，哪几档算「趋势较好」。
- [ ] **相对强弱**：相对谁（指数池内部，还是某个基准）、什么窗口、用排名还是分位数、靠前取前多少。
- [ ] 写明避免未来函数：当天信号只能用当天收盘前已经知道的数据。
- [ ] 写明幸存者偏差：指数池用当时存在的成分，不用事后才知道的名单回填。

完成标准：公式、窗口、阈值写成一页说明，用户同意后再写代码。

### 6. 最小回测

- [ ] 用 pandas 预计算 `trend_temp` 和 `rs_rank`，作为额外列传入 Backtrader。
- [ ] 策略里只做信号判断和调仓。
- [ ] 多标的同时回测。
- [ ] 日线调仓周期先用 5～10 日中的一个固定值，并写在结果里。
- [ ] 输出绩效：收益、回撤、换手，以及每次调仓选中了哪些指数。
- [ ] 样本仍是 20～50 个指数。

完成标准：Mac mini 上能跑通一次日线回测，结果可核对。

### 7. 扩大，仍不做实盘

- [ ] 从日线扩到 15 分钟线回测。
- [ ] 扩大指数数量。
- [ ] 在 Mac mini 上做定时增量更新。脚本跑在这台机器上。
- [ ] 参数优化、资金流、成交量，放到策略稳定之后。
- [ ] 实盘、QMT、vn.py 不在当前范围。没有用户本人批准，不下单、不改仓。

## 现在不要做的事

- 不要再开一个重复的骨架线程。骨架在 [Scaffold tools and Mairui fetch](https://cursor.com/agents/bc-d3d1184e-0e1c-5872-b556-1aaedf3dd961)，对应 PR #2。
- 不要把 licence 写进仓库或聊天。
- 不要把正式数据湖放在助手电脑上。
- 指标公式没确认前，不要写趋势温度和相对强弱的计算代码。
