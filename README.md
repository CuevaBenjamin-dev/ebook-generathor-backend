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

La generación educativa usa investigación web desde el backend:

```env
WEB_RESEARCH_ENABLED=true
OPENAI_RESEARCH_MODEL=
```

Si `OPENAI_RESEARCH_MODEL` está vacío, se usa `OPENAI_MODEL`. Las fuentes investigadas se guardan en la base de datos y también se crea una copia local en `exports/{ebook_id}/research.json`.

El PDF exportado contiene exactamente `total_content_pages + 4` páginas físicas: carátula, introducción/índice, páginas de contenido, referencias y anexo práctico.

`ebook_type` admite `standard`, `teacher_training`, `law`, `public_management`, `office`, `health`, `technology`, `civil_engineering` y `agronomy`. Todos excepto `standard` crean `exports/{ebook_id}/cover.svg` y usan una portada editorial híbrida como primera hoja A4 del PDF y portada del EPUB. El tipo solo afecta la carátula: no cambia la investigación, los módulos ni el contenido. La versión de plantilla se controla mediante marcadores para regenerar exportaciones antiguas. Los registros creados antes de esta opción se migran automáticamente a `standard` al iniciar el backend.

Los tres archivos de cada ebook se generan bajo `EXPORTS_DIR`. En Render Free esta carpeta puede ser temporal: PostgreSQL conserva el contenido y la investigación necesarios, y la API regenera automáticamente el PDF o EPUB cuando el archivo ya no existe.

La guía completa para desplegar el backend en Render, la base de datos en Neon y conectar el frontend de Vercel está en [DEPLOYMENT_RENDER_VERCEL.md](DEPLOYMENT_RENDER_VERCEL.md).

Para permitir el frontend de Vercel, configura:

```env
FRONTEND_ORIGIN=https://tu-frontend.vercel.app
FRONTEND_ORIGINS=https://tu-frontend.vercel.app,http://localhost:4321
```

Si usas PostgreSQL con el `docker-compose.yml` de la raíz:

```env
DATABASE_URL=postgresql://ebook_user:ebook_password@127.0.0.1:5434/ebook_generathor_db
```
