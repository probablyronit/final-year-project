# CinePredict AI

A local Indian theatrical forecasting and research application. Next.js serves the Hindi and regional cinema workspaces. FastAPI loads a trained, versioned artifact and joins the input film to historically eligible evidence. The primary target is lifetime India net across all language versions, in nominal INR crore.

## Run the verified pilot

From the project root, use Python 3.13 and Node 22. The historical pilot and manual entry work without external API keys.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
export PYTHONPATH=backend DATA_MODE=verified
alembic upgrade head
python scripts/import_data.py data/curated
python scripts/train.py --as-of 2026-01-08 --splits data/pilot-splits.json
python scripts/evaluate.py var/verified/lifetime_india_net.joblib --output var/verified/evaluation.json
uvicorn cine.api:app --host 127.0.0.1 --port 8000
```

In a second terminal:

```sh
cd frontend
npm ci
npm run build -- --webpack
npm start -- --hostname 127.0.0.1
```

Open [the dashboard](http://127.0.0.1:3000) and select **Hindi cinema** or **Regional cinema**. Enter an upcoming film and a prediction date on or after the artifact’s as-of date and before release. A title, original language and release date suffice. Optional inputs improve data completeness. The result shows the interval, comparable film records, evidence gaps, and selected model explanation. The scenario form reuses the same model. For frontend development use `npm run dev`.

## Real pilot experiment

The source-reviewed pilot has 60 films from 2015–2025, 60 prerelease snapshots and 94 dated revenue reports. Multiple reports for a film represent dated evidence revisions. The experiment compared global median, similarity-weighted median, Ridge, random forest and CatBoost. Rolling validation selected the similarity-weighted median.

| Held-out measurement | Result |
|---|---:|
| Films in fitting / calibration / test cohorts | 35 / 5 / 8 |
| Mean absolute error | ₹189.43 crore |
| Median absolute error | ₹77.62 crore |
| Root mean squared error | ₹304.37 crore |
| WAPE | 127.65% |
| Empirical coverage of nominal 80% interval | 6 of 8 films |

In the controlled CatBoost ablation, metadata alone gave ₹142.11 crore test MAE. Adding similarity gave ₹153.77 crore. The pilot has no linked, dated audience comments. It cannot establish the incremental value of sentiment. The test set is small, market coverage is uneven, and most numeric production inputs are missing. Treat individual forecasts as exploratory. See the [full experiment](docs/pilot-evaluation.json), [model card](docs/MODEL_CARD.md), and [curation notes](data/curated/README.md).

## Data and NLP

- Import your own bundles using the [CSV data contract](docs/DATA.md). Migrations support SQLite for a credential-free local run and PostgreSQL for Compose.
- Optional current metadata search uses `TMDB_READ_TOKEN`; live YouTube sampling uses `YOUTUBE_API_KEY`. Keep credentials in the backend environment. TMDB-derived budgets are excluded because their currency differs from the input contract.
- Enable the pinned multilingual classifier with the commands in [sentiment research](docs/SENTIMENT.md). The API serves a clear unavailable state when local weights or dependencies are missing.
- Hybrid retrieval uses structured similarities and plot cosine similarity. The reproducible offline default uses hashed character n-grams. To enable semantic retrieval, install `requirements-nlp.txt`, place a trusted local Sentence Transformer snapshot (e.g. paraphrase-multilingual-MiniLM-L12-v2) in a directory, set `EMBEDDING_MODEL_PATH` and retrain. The artifact checks the embedding fingerprint. The pilot lacks verified plot text for evaluating the semantic contribution.
- To train a secondary outcome, supply correctly dimensioned labels and add `--target opening_day_india_net`, `opening_weekend_india_net` or `worldwide_gross`. Each successful run creates its own evaluated artifact. The pilot supports lifetime India net only.

## Isolated fictional demonstration

```sh
source .venv/bin/activate
export PYTHONPATH=backend DATA_MODE=demo
unset DATABASE_URL ARTIFACT_DIR
alembic upgrade head
python scripts/make_demo.py
python scripts/import_data.py var/demo-csv
python scripts/train.py --as-of 2025-12-31
uvicorn cine.api:app --port 8000
```

Stop the other API process before switching modes on the same port. Use the default separate SQLite files, or supply a distinct database URL and artifact directory per mode. The demo generates fictional titles and measurements for software verification.

## PostgreSQL and Docker Compose

Set a unique URL-safe `POSTGRES_PASSWORD` in `.env` and leave `DATA_MODE=verified`. From the project root:

```sh
docker compose up --build -d
docker compose exec api python scripts/import_data.py data/curated
docker compose exec api python scripts/train.py --as-of 2026-01-08 --splits data/pilot-splits.json
docker compose exec api python scripts/evaluate.py var/verified/lifetime_india_net.joblib --output var/verified/evaluation.json
```

The API runs Alembic on startup. Database and artifacts live in named volumes. The base image includes forecasting dependencies. Install the optional NLP requirements and provision local weights separately for a sentiment-enabled image. The services bind to localhost. A public deployment would additionally require an access policy, TLS, request limits, backups and monitoring. Docker was unavailable on the implementation host; the exercised deployment uses SQLite and native processes.

## Verification and API

```sh
source .venv/bin/activate
pytest -q
cd frontend
npm run typecheck
npm run build -- --webpack
```

[OpenAPI documentation](http://127.0.0.1:8000/docs) includes request and response schemas. [API examples](docs/API.md) show exact inputs. [Implementation plan](IMPLEMENTATION_PLAN.md) describes the architecture and risks. Local databases and Joblib files are ignored by Git and can be regenerated. Only load locally trusted Joblib artifacts.

The dashboard camera artwork was generated using the built-in imagegen tool. The [workspace asset](frontend/public/camera.webp) depicts a vintage 35 mm camera, brass lens mount and amber studio lighting, aligned to the right against a dark background.
