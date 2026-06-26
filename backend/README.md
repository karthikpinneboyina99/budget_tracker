# SpendLens Backend

FastAPI + SQLAlchemy + SQLite (WAL mode)

## System Dependencies

```bash
# macOS
brew install libheif libmagic

# Ubuntu/Debian
sudo apt install libheif-dev libmagic-dev
```

## Setup

```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then add OPENROUTER_API_KEY
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

## Tests

```bash
pytest
pytest tests/test_money.py -v
```

## API

Base URL: `http://localhost:8000/api/v1`

- `GET /api/v1/health` — liveness + DB check
