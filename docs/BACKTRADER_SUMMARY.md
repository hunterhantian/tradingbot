# Backtrader 项目总结

- **仓库地址**：[mementum/backtrader](https://github.com/mementum/backtrader)
- **官网文档**：[backtrader.com](https://www.backtrader.com)
- **语言 / 协议**：Python，GPL-3.0
- **社区热度与状态**：约 23.9k Stars / 5.3k Forks；最后一次代码推送为 `2024-08-19`，Issues 已关闭。属于成熟稳定、但不再高频迭代的经典事件驱动回测框架。

---

## 1. 核心定位

`backtrader` 是一个纯 Python 编写的**事件驱动（Event-Driven）**量化回测与实盘框架，不依赖外部核心库（仅绘图需要 `matplotlib`），主打“开箱即用”和“策略逻辑与数据/撮合解耦”。

---

## 2. 核心架构与组件

| 组件 | 作用 |
| :--- | :--- |
| **`Cerebro`** | 回测引擎大脑，负责组装数据、策略、经纪商、分析器并驱动执行（`cerebro.run()` / `cerebro.plot()`）。 |
| **`Data Feeds`** | 数据源接口，支持 CSV、Pandas DataFrame（`bt.feeds.PandasData`）、在线源等；支持多标的、多周期同时输入。 |
| **`Strategy` / `SignalStrategy`** | 策略基类，在 `__init__` 中定义指标，在 `next()` 中按每根 K 线推进执行买卖逻辑。 |
| **`Indicators`** | 内置 **122 个**常用技术指标（SMA、EMA、RSI、MACD、ATR、Bollinger Bands 等），支持自定义指标及 `TA-Lib` 集成。 |
| **`Broker`** | 模拟撮合与资金账户，支持市价单、限价单、止损单、追踪止损、OCO、Bracket 组合单，以及手续费、滑点、成交量撮合规则。 |
| **`Sizers`** | 仓位管理模块，用于自动计算每次下单数量（如固定金额、按资金比例等）。 |
| **`Analyzers`** | 绩效分析器，内置 `TimeReturn`、`SharpeRatio`、`DrawDown`、`TradeAnalyzer`、`SQN` 等。 |
| **Resampling / Replaying** | 内置重采样（如将 `30m` 合成 `1h`/`4h`/`1d`）和回放功能。 |

---

## 3. 主要特性

1. **多标的 & 多周期回测**：一次回测可同时加载多个币种、多个时间周期（如 `30m` + `4h` 趋势过滤）。
2. **完整的订单与交易成本模拟**：支持 `Market`、`Close`、`Limit`、`Stop`、`StopLimit`、`StopTrail`、`OCO`、`Bracket` 等订单类型，可自定义手续费模型与滑点。
3. **撮合时机控制**：默认在下一根 K 线开盘价成交（防未来函数），也支持 `Cheat-on-Close`（收盘价成交）和 `Cheat-on-Open`。
4. **参数优化**：内置 `cerebro.optstrategy()`，支持多进程遍历策略参数。
5. **实盘接口（偏传统市场）**：原生仅集成 Interactive Brokers、Oanda、Visual Chart，**不原生支持币安实盘**（加密货币通常只用它做回测，实盘用 `ccxt` 或交易所官方 SDK）。

---

## 4. 安装与最小示例

```bash
pip install backtrader
# 如需绘图
pip install "backtrader[plotting]"
```

```python
import backtrader as bt
import pandas as pd

class SmaCross(bt.SignalStrategy):
    def __init__(self):
        sma1, sma2 = bt.ind.SMA(period=10), bt.ind.SMA(period=30)
        crossover = bt.ind.CrossOver(sma1, sma2)
        self.signal_add(bt.SIGNAL_LONG, crossover)

cerebro = bt.Cerebro()
cerebro.addstrategy(SmaCross)

# 加载本地已下载的 Binance 30m CSV
df = pd.read_csv("binance-top200-data/spot_klines_30m/BTCUSDT_30m.csv")
df["datetime"] = pd.to_datetime(df["open_time"], unit="ms", utc=True).dt.tz_localize(None)
df = df.set_index("datetime")[["open", "high", "low", "close", "volume"]]

data = bt.feeds.PandasData(dataname=df)
cerebro.adddata(data)
cerebro.broker.setcash(10000.0)
cerebro.broker.setcommission(commission=0.001)  # 币安现货 0.1% 手续费

cerebro.run()
print("Final Value:", cerebro.broker.getvalue())
```

---

## 5. 结合本项目（Binance Top 现货 30m 回测）的注意事项

1. **数据接入方式**：推荐用 `pandas` 读取 `binance-top200-data/spot_klines_30m/*.csv`，把 13 位毫秒 `open_time` 转成 `datetime` 索引后，通过 `bt.feeds.PandasData` 喂给 `Cerebro`。
2. **小数仓位支持**：加密货币支持小数份买卖（如 `0.01 BTC`），在 `backtrader` 中默认允许浮点数 `size`，但自定义 `Sizer` 时注意不要用 `int()` 截断。
3. **180 币种批量回测性能**：`backtrader` 是纯 Python 逐 bar 循环，单币种 8,784 根 K 线极快（<1 秒）；但如果在一个 `Cerebro` 里同时塞 180 个标的做横截面轮动，速度会明显下降，建议先筛选流动性/子集验证，或用向量化方式做初筛再用 `backtrader` 做精细撮合回测。
4. **`matplotlib` 版本兼容**：`backtrader` 年代较早，新版 `matplotlib`（3.7+）下直接调用 `cerebro.plot()` 偶尔会报兼容性错误；建议回测指标直接用 `Analyzers` 导出数值，图表用 `matplotlib`/`plotly` 单独画。
5. **协议注意**：`backtrader` 采用 **GPL-3.0** 协议，如果是个人内部研究/自用回测无影响；若对外分发闭源商业软件需留意传染性条款。
