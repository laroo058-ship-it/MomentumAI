# MomentumAI
mkdir -p app/{config,core,database,regime,scanner,scoring,strategy,planner,risk,paper,dashboard,utils}
mkdir -p tests docs data/logs
touch app/__init__.py
touch app/main.py
touch app/config/__init__.py
touch app/core/__init__.py
touch app/regime/__init__.py
touch tests/__init__.py
MomentumAI
│
├── app
│   ├── main.py
│   ├── config
│   ├── core
│   ├── database
│   ├── regime
│   ├── scanner
│   ├── scoring
│   ├── strategy
│   ├── planner
│   ├── risk
│   ├── paper
│   ├── dashboard
│   └── utils
│
├── tests
├── docs
├── data
│   └── logs
│
├── pyproject.toml
└── README.md
poetry add pandas numpy sqlalchemy pydantic typer rich loguru streamlit plotly yfinance python-dotenv
poetry add --group dev pytest ruff black
app/config/settings.py
app/core/models.py
app/core/logger.py
app/database/database.py
app/regime/engine.py
app/main.py
poetry run python -m app.main regime
MomentumAI v0.1.0

Market Regime Report

Score: 75/100
State: NEUTRAL
Trading Allowed: YES
poetry --version
