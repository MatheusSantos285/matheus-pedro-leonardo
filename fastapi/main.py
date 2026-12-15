from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from config.rate_limiter import limiter
from routes.health import router as health_router
from routes.auth import router as auth_router
from routes.predict import router as predict_router
from routes.classify import router as classify_router
from security.middlewares import SecurityHeadersMiddleware
from sqlite_database import seed_database

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Iniciando a API: Verificando Banco de Dados...")
    seed_database()
    yield
    print("Desligando a API de forma segura...")

# docs_url/redoc_url desativados: a documentação interativa é servida localmente
# (correção Finding ZAP Medium — Sub Resource Integrity Attribute Missing).
app = FastAPI(
    title="Customer Support AI - Secure API",
    description="API com infraestrutura de segurança: Validação Pydantic, JWT e SQLite (SQLModel).",
    version="2.0.0",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
)

# Assets estáticos self-hosted (Swagger UI local, sem CDN de terceiros)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/docs", include_in_schema=False)
async def custom_swagger_ui_html() -> HTMLResponse:
    """
    Swagger UI self-hosted (correção Finding ZAP Medium: SRI ausente em /docs).

    Todos os recursos (JS/CSS/favicon) e a inicialização vêm de /static/swagger-ui,
    mesma origem da API. Nenhum <script> ou <style> inline é usado, então a página
    funciona normalmente sob a CSP estrita `default-src 'self'`.
    """
    return HTMLResponse(
        """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Customer Support AI - Swagger UI</title>
<link rel="stylesheet" href="/static/swagger-ui/swagger-ui.css">
<link rel="icon" type="image/png" href="/static/swagger-ui/favicon-32x32.png">
</head>
<body>
<div id="swagger-ui"></div>
<script src="/static/swagger-ui/swagger-ui-bundle.js"></script>
<script src="/static/swagger-ui/swagger-initializer.js"></script>
</body>
</html>"""
    )

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# 1. CORS com Allowlist Explícita
origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "https://seu-front-end-confiavel.com"
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)

# 2. Injeção dos Cabeçalhos de Segurança
app.add_middleware(SecurityHeadersMiddleware)

# Registro das Rotas Modulares
app.include_router(health_router)
app.include_router(auth_router)
app.include_router(predict_router)
app.include_router(classify_router)

@app.get("/")
async def root():
    return {
        "message": "API de Atendimento ao Cliente ativa!",
        "docs": "Acesse https://127.0.0.1:8000/docs (HTTPS local) para testar os endpoints."
    }