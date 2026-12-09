# Crypto 模块开发进度

更新日期：2026-12-09

## 1. 数据源调研与选型

- **调研项目**：
  - [aoki-h-jp/binance-bulk-downloader](https://github.com/aoki-h-jp/binance-bulk-downloader)：第三方封装，并发下载 + 自动解压，但不支持日期范围过滤。
  - [binance/binance-public-data](https://github.com/binance/binance-public-data)：币安官方公开历史数据站（`data.binance.vision`）文档与脚本，支持按月/按日归档、带 `.CHECKSUM` 校验，数据源最权威。
- **最终方案**：基于 `data.binance.vision` 官方归档自写并发下载脚本，解决官方脚本串行慢、不自动解压、以及 **2025-01-01 起现货时间戳由毫秒变为微秒** 的格式差异问题。

---

## 2. 币种清单构建（市值 Top 500）

- **脚本**：`binance-top200-data/fetch_top200_list.py`
- **方法**：通过 CoinGecko 实时市值 API 拉取 Top 500 币种，与 Binance Vision S3 桶内可用的 `USDT` 交易对进行匹配（包含 `1000*USDT` 映射）。
- **匹配结果**（保存于本地 `binance-top200-data/top500_market_cap.csv`）：
  - 市值 Top 500 币种：500 个
  - Binance Vision U 本位合约（`futures/um`）匹配：231 个
  - Binance Vision 现货（`spot`）匹配：213 个
  - 剔除稳定币与代币化股票后的有效现货目标：**192 个**

---

## 3. 现货 30m 历史数据下载与审查

- **脚本**：`binance-top200-data/download_spot_klines.py`
- **下载配置**：
  - 市场 / 周期：Binance 现货（`spot`）`30m` K 线
  - 时间范围：`2026-06-09` → `2026-12-08`（UTC，最近半年，共 183 天）
  - 统一处理：全部时间戳归一化为 **13 位毫秒**，去重并按 `open_time` 升序排列
- **批量下载与审查结果**（耗时 42.3 秒，总大小 207.6 MB，共 1,560,186 根 K 线）：
  - **完全满额且无缺口**（8,784 行，0 内部断档）：**174 个**
  - **新上线币种**（自上线日起连续至今，0 内部断档）：**6 个**（`MUBUSDT`、`GRAMUSDT`、`AEROUSDT`、`MARSCOINUSDT`、`HYPEUSDT`、`MONUSDT`）
  - **数据质量**：0 条时间戳异常、0 条价格/成交量异常、0 处内部断档
  - **无数据 / 待清理**：10 个已下架空文件（`XMRUSDT`、`LITUSDT`、`BTTUSDT`、`BEAMUSDT`、`AUTOUSDT`、`PROSUSDT`、`HNTUSDT`、`ELFUSDT`、`GALUSDT`、`PDAUSDT`）+ 2 个中文符号（`币安人生USDT`、`牛来USDT`，需 URL 编码补下）

---

## 4. 回测框架调研

- 已完成 [mementum/backtrader](https://github.com/mementum/backtrader) 调研与使用总结，保存于 [docs/BACKTRADER_SUMMARY.md](BACKTRADER_SUMMARY.md)。
- 明确了通过 `bt.feeds.PandasData` 接入本地 `spot_klines_30m/*.csv` 的方案及注意事项（小数仓位、手续费配置、`matplotlib` 兼容性、多标的批量性能）。

---

## 5. 下一步计划

- [ ] 清理 10 个空 CSV 文件，按需补下 2 个中文交易对或补充更长历史周期（如 3 年 `15m`/`30m`）
- [ ] 将现货 K 线统一转换为 Parquet 格式，纳入 `data/binance/` 数据目录规范
- [ ] 使用 `backtrader` 基于 `BTCUSDT_30m.csv` 跑通最小化回测模板与绩效分析（`Analyzers`）
- [ ] 构建多币种策略回测与参数评估流程
