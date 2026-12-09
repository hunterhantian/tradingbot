# tradingbot

架构决策见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。

整体开发清单见 [docs/DEVELOPMENT_ROADMAP.md](docs/DEVELOPMENT_ROADMAP.md)。

运行时数据与密钥留在操作者本机，不进入 git（`.env`、`MAIRUI_LICENCE`、全量 `data/`、Parquet 缓存、DuckDB 文件）。

Runtime data and secrets stay on the operator's machine, not in git.

麦蕊小样本拉取（环境与数据格式验证，不含策略、不下单）见 [tools/README.md](tools/README.md)。麦蕊 API / SDK / Postman 本机使用说明见 [docs/MAIRUI_API.md](docs/MAIRUI_API.md)。方案说明仍是 [tools/mairui-backtrader-plan.md](tools/mairui-backtrader-plan.md)。
