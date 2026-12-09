# tradingbot

架构决策见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。

整体开发清单见 [docs/DEVELOPMENT_ROADMAP.md](docs/DEVELOPMENT_ROADMAP.md)。

运行时数据与密钥留在操作者本机，不进入 git（`.env`、`MAIRUI_LICENCE`、全量 `data/`、Parquet 缓存、DuckDB 文件）。

Runtime data and secrets stay on the operator's machine, not in git.
