# Backend

API FastAPI del Generador de eBooks IA.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

La API key se coloca solo en `backend/.env`.

