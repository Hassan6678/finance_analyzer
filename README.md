# Project 01: Finance Analyzer

This folder contains the implementation for the first idea document in `ideas/`.

Current progress:

- Project folder scaffold created
- Steps 1-10 implemented
- FastAPI upload, anomaly, summary, and report endpoints are wired
- Pytest coverage added for parser, categoriser, and anomaly logic
- Docker and Docker Compose setup added for the app and Ollama

Run locally:

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python data/generate_samples.py
uvicorn app.main:app --reload
```

If the bundled `venv` already exists in your copy of the folder, you can reuse it:

```powershell
venv\Scripts\activate
uvicorn app.main:app --reload
```

Generated sample files:

- `data/sample_jan.csv`
- `data/sample_jan.pdf`
- `data/sample_feb.csv`
- `data/sample_feb.pdf`
- `data/sample_mar.csv`
- `data/sample_mar.pdf`

Run tests:

```powershell
pytest tests -v
```

If `pytest` resolves imports incorrectly on your machine, this also works:

```powershell
python -m pytest tests -v
```

Run with Docker:

```powershell
docker compose -f docker/docker-compose.yml up
```

Services:

- FastAPI app: `http://localhost:8000`
- Swagger docs: `http://localhost:8000/docs`
- Ollama API: `http://localhost:11434`

Notes:

- The Compose file now assumes you already have the `ollama/ollama` image locally.
- If the app image was already built once, use `docker compose -f docker/docker-compose.yml up` instead of `--build` for faster startup.
- If `llama3.2` is not already inside the Ollama container volume, run `docker exec -it <ollama-container> ollama pull llama3.2` one time.
- The `/report/{month}` endpoint sets Jupyter runtime env vars automatically so notebook execution works more reliably on Windows.
