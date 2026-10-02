# Despliegue gratuito: Render + Vercel + Neon

La arquitectura recomendada es:

- Frontend Astro estático: Vercel Hobby.
- API FastAPI: Render Web Service Free.
- PostgreSQL persistente: Neon Free.
- Generación de contenido: API de OpenAI (de pago por uso).

Docker no participa en el despliegue. Puede seguir usándose localmente solo para PostgreSQL.

## 1. Publicar los repositorios

`backend` y `frontend` son repositorios Git separados. Confirma y sube los cambios de cada uno a GitHub. Render necesita ver `render.yaml` en la raíz del repositorio del backend y Vercel necesita ver `vercel.json` en la raíz del repositorio del frontend.

No confirmes ningún archivo `.env` ni una clave de OpenAI.

## 2. Crear PostgreSQL gratuito en Neon

1. Crea una cuenta y un proyecto en Neon.
2. En el panel del proyecto, abre **Connect**.
3. Selecciona la cadena de conexión **pooled** y cópiala completa. Debe empezar con `postgresql://` y normalmente incluye `sslmode=require`.
4. Guarda ese valor para la variable `DATABASE_URL` de Render.

Las tablas y las columnas de compatibilidad se crean automáticamente al iniciar la API. No hay que ejecutar SQL manualmente.

## 3. Crear el backend gratuito en Render

### Opción recomendada: Blueprint

1. En Render elige **New > Blueprint**.
2. Conecta el repositorio GitHub del backend.
3. Render leerá `render.yaml` y propondrá el servicio `ebook-generathor-api` con plan Free.
4. Completa las variables secretas solicitadas:

   - `OPENAI_API_KEY`: tu clave de OpenAI.
   - `OPENAI_MODEL`: el mismo modelo válido que utilizas localmente.
   - `DATABASE_URL`: la cadena pooled de Neon.
   - `FRONTEND_ORIGINS`: la URL exacta del frontend de producción, por ejemplo `https://mi-ebook.vercel.app`, sin `/` final.

5. Crea el Blueprint y espera a que finalicen build y deploy.

### Configuración manual equivalente

Si prefieres **New > Web Service**, usa:

- Runtime: `Python 3`.
- Plan: `Free`.
- Build Command: `pip install -r requirements.txt`.
- Start Command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1`.
- Health Check Path: `/api/v1/health`.
- Root Directory: vacío si el repositorio contiene directamente `app/` y `requirements.txt`; usa `backend` solo si GitHub contiene todo el monorepositorio.

Además de los cuatro secretos anteriores, configura:

```env
PYTHON_VERSION=3.14.3
APP_ENV=production
LOG_LEVEL=info
WEB_RESEARCH_ENABLED=true
EXPORTS_DIR=/tmp/ebook-generator/exports
TMP_DIR=/tmp/ebook-generator/tmp
```

Al terminar, visita:

```text
https://NOMBRE-DEL-SERVICIO.onrender.com/api/v1/health
```

La respuesta esperada contiene `"status":"ok"`.

## 4. Conectar el frontend ya desplegado en Vercel

1. Copia la URL pública asignada por Render.
2. En Vercel abre el proyecto del frontend.
3. Ve a **Settings > Environment Variables**.
4. Crea esta variable para **Production**:

```env
PUBLIC_API_BASE_URL=https://NOMBRE-DEL-SERVICIO.onrender.com/api/v1
```

5. Ve a **Deployments**, abre el menú del último despliegue de producción y selecciona **Redeploy**. Cambiar la variable no modifica despliegues anteriores.
6. No coloques `OPENAI_API_KEY` ni `DATABASE_URL` en Vercel.

## 5. Prueba posterior al despliegue

1. Abre directamente `/api/v1/health` en Render.
2. Abre la URL de Vercel y entra a Configuración; debe indicar que OpenAI está configurado.
3. Crea un eBook pequeño de prueba.
4. Espera a que termine y descarga PDF y EPUB.
5. Comprueba el filtro de **Mis eBooks**.
6. Pasados más de 15 minutos de inactividad, vuelve a abrir la aplicación y repite una descarga. El primer acceso puede tardar por el arranque en frío; si Render perdió los archivos locales, la API debe regenerarlos usando PostgreSQL.

## Límites que debes conocer

- Render Free suspende el backend después de un periodo sin tráfico y el primer acceso posterior puede tardar alrededor de un minuto.
- El disco de Render es efímero. Esta aplicación conserva en PostgreSQL todo lo necesario y reconstruye los archivos exportables, por lo que no requiere un disco persistente.
- La generación se ejecuta dentro del único proceso gratuito. Mantén abierta la pantalla de progreso. Si Render se reinicia durante una generación, al arrancar la API marca el trabajo como interrumpido para que puedas reintentarlo.
- La base PostgreSQL gratuita de Render caduca; por eso esta guía usa Neon en lugar de Render Postgres Free.
- Vercel Hobby, Render Free y Neon Free permiten iniciar sin pagar hosting, sujetos a sus cuotas. La API de OpenAI no es gratuita y se cobra según el uso del modelo.
