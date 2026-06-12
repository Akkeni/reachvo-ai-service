# Reachvo AI Service

A FastAPI-based microservice that centralizes all LLM orchestration, text processing (spaCy, KeyBERT), sentence embeddings, and NLP processing pipelines for the Reachvo platform.

## Architecture & Compliance

In accordance with our core engineering rules:
- **Centralized AI:** All LLM interactions (Claude, OpenAI, Gemini) and prompt management must run strictly inside this service (Next.js server-side does not call LLMs directly).
- **Data Isolation & Minimization:** Multi-tenancy is enforced. Input data must be sanitized and PII minimized before sending payloads to LLMs or external APIs.
- **Strict Validation:** All endpoints validate inputs using `Pydantic`.

## Setup & Local Development

### 1. Prerequisites
- Python 3.12+

### 2. Set Up Virtual Environment & Dependencies
The virtual environment should already be configured inside the `.venv` folder.

To manually create it:
```bash
python -m venv .venv
```

To activate it:
- **Windows (PowerShell):**
  ```powershell
  .venv\Scripts\Activate.ps1
  ```
- **Windows (CMD):**
  ```cmd
  .venv\Scripts\activate.bat
  ```
- **macOS / Linux:**
  ```bash
  source .venv/bin/activate
  ```

Install requirements:
```bash
pip install -r requirements.txt
```

### 3. Running the Service
To start the FastAPI development server:
```bash
uvicorn main:app --reload --port 8000
```
The API will be available at `http://127.0.0.1:8000`. Documentation can be viewed at `/docs` or `/redoc`.

### 4. Running Tests
Run pytest to verify compliance and correctness:
```bash
pytest
```

