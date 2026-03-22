# Finance Analyzer

Privacy-first local finance analyzer built from the first idea document in `ideas/`.

The app accepts a bank statement CSV or PDF, extracts transactions, categorises spending, detects anomalies, and generates a monthly HTML report.

## Features

- FastAPI backend with Swagger UI
- CSV and PDF upload support
- Local Ollama integration for transaction extraction and fallback categorisation
- IsolationForest-based anomaly detection
- Notebook-driven HTML monthly report
- Sample bank statements included in `data/`
- Docker and local run support

## Project Structure

```text
project_01_finance_analyzer/
|-- app/
|-- data/
|-- docker/
|-- notebooks/
|-- tests/
|-- .dockerignore
|-- .gitignore
|-- requirements.txt
`-- README.md
```

## Quick Start

### Option 1: Run Locally

If you want a fresh environment:

```powershell
cd C:\Users\hassa\Desktop\up\project_01_finance_analyzer
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python data/generate_samples.py
uvicorn app.main:app --reload
```

If the bundled `venv` is already there and working:

```powershell
cd C:\Users\hassa\Desktop\up\project_01_finance_analyzer
venv\Scripts\activate
uvicorn app.main:app --reload
```

Open:

- FastAPI docs: `http://127.0.0.1:8000/docs`
- Ollama API: `http://127.0.0.1:11434`

### Option 2: Run With Docker

If the app image was already built before:

```powershell
cd C:\Users\hassa\Desktop\up\project_01_finance_analyzer
docker compose -f docker/docker-compose.yml up
```

If the app image has not been built yet, build it once first:

```powershell
cd C:\Users\hassa\Desktop\up\project_01_finance_analyzer
docker compose -f docker/docker-compose.yml build app
docker compose -f docker/docker-compose.yml up
```

To run in the background:

```powershell
docker compose -f docker/docker-compose.yml up -d
```

To stop containers:

```powershell
docker compose -f docker/docker-compose.yml down
```

## Ollama Notes

- The Docker Compose file assumes you already have the `ollama/ollama` image locally.
- Image download and model download are different things.
- The `llama3.2` model must exist inside the Ollama container volume before PDF extraction can work.
- If needed, pull the model one time after the Ollama container starts:

```powershell
docker compose -f docker/docker-compose.yml up -d ollama
docker compose -f docker/docker-compose.yml exec ollama ollama pull llama3.2
```

## What Works Without Ollama

- Uploading the bundled sample CSV files
- Summary endpoint
- Anomalies endpoint
- Report generation for the verified sample CSV flow

## What Needs Ollama

- PDF upload processing
- Any fallback categorisation when a transaction description does not match the keyword rules
- Notebook-generated natural language summary when the Ollama service is available

## Sample Files

These sample files are already included:

- `data/sample_jan.csv`
- `data/sample_jan.pdf`
- `data/sample_feb.csv`
- `data/sample_feb.pdf`
- `data/sample_mar.csv`
- `data/sample_mar.pdf`

## API Endpoints

- `POST /upload`
- `GET /summary`
- `GET /anomalies`
- `GET /report/{month}`

Recommended first test from Swagger UI:

1. Start the app.
2. Open `http://127.0.0.1:8000/docs`.
3. Call `POST /upload` with `data/sample_jan.csv`.
4. Call `GET /summary`.
5. Call `GET /anomalies`.
6. Call `GET /report/2024-01`.

## Run Tests

```powershell
cd C:\Users\hassa\Desktop\up\project_01_finance_analyzer
pytest tests -v
```

Fallback command:

```powershell
cd C:\Users\hassa\Desktop\up\project_01_finance_analyzer
python -m pytest tests -v
```

## Windows Note

The report endpoint sets Jupyter runtime env vars automatically so notebook execution is more reliable on Windows.
