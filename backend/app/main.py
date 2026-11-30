from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routes.database import router as database_router
from app.routes.balldontlie import router as balldontlie_router
from app.routes.deportivo import router as deportivo_router
from app.routes.agente import router as agente_router
from app.services.agente import servicio_agente

# ============================================================
# CONFIGURACIÓN DE LA APLICACIÓN
# ============================================================

app = FastAPI(
    title="Champions AI",
    description=(
        "Plataforma inteligente de análisis, visualización "
        "y predicción deportiva de UEFA Champions League."
    ),
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# ============================================================
# COMUNICACIÓN CON EL FRONTEND
# ============================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"]
)

# ============================================================
# ENDPOINT PRINCIPAL
# ============================================================

@app.get("/", tags=["Sistema"])
def inicio():
    return {
        "aplicacion": "Champions AI",
        "version": "0.1.0",
        "estado": "activo",
        "competicion": "UEFA Champions League",
        "documentacion": "/docs"
    }

# ============================================================
# VERIFICACIÓN DEL SERVIDOR
# ============================================================

@app.get("/api/health", tags=["Sistema"])
def verificar_servidor():
    return {
        "estado": "ok",
        "servicio": "backend",
        "framework": "FastAPI"
    }

@app.on_event("shutdown")
def cerrar_motor_agente():

    servicio_agente.cerrar()

app.include_router(database_router)
app.include_router(balldontlie_router)
app.include_router(deportivo_router)
app.include_router(agente_router)