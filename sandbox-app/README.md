# Parcel Spend — test product (SYNTHETIC DATA)

A small but real app with the same stack shape as a live logistics product. It exists so the studio's agents can be measured on real work. **Every carrier, tenant and number is invented.**

| Layer | Here | In production |
|---|---|---|
| API | FastAPI (Python) | FastAPI |
| SQL | DuckDB locally | BigQuery (same SQL, transpiled by `sqlglot`) |
| LLM (large language model) | `fake` / Gemini / Claude switch | Gemini |
| Auth | demo API keys → tenant | Clerk |
| UI | React (Vite) | React |
| CI (continuous integration) | GitHub Actions | GitHub Actions |

## Run it

```bash
uv sync && uv run uvicorn app.main:app --reload
```

```bash
cd web && npm ci && npm run dev
```

```bash
uv run pytest -q
```

## Rule: code computes, AI explains

`/spend/explain` computes the facts in SQL and Python, then asks the LLM to describe them. `app/explain.py` checks every number in the reply against the facts. If the model invents one, the reply is dropped and a template is shown instead.

## Backlog

12 issues in [`backlog/`](backlog/): 3 bugs, 4 features, 2 data sources, 1 security fix, 1 monitoring gap, 1 refactor. Some defects are **seeded on purpose** so agent work can be scored.

Sample source files in `data/samples/` are built by `uv run python data/make_samples.py`. The PDF contains a hidden prompt-injection line on purpose (a security stress test).
