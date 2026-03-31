from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger
import time

from app.core.config import settings
from app.core.logging import setup_logging
from app.api import api_router
from app.core.exceptions import (
    ExtractionError, FileValidationError, 
    FileTooLargeError, VirusDetectedError, ExternalServiceError
)

# Configuration du logging
setup_logging()

app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    description="Microservice d'extraction de contenu PDF utilisant l'API MinerU",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Middleware pour mesurer le temps de traitement et logger
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    logger.info(f"{request.method} {request.url.path} - Status: {response.status_code} - Time: {process_time:.3f}s")
    return response

# Gestionnaires d'exceptions personnalisés
@app.exception_handler(FileValidationError)
async def validation_exception_handler(request: Request, exc: FileValidationError):
    logger.warning(f"Erreur de validation: {exc.detail}")
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

@app.exception_handler(FileTooLargeError)
async def file_too_large_exception_handler(request: Request, exc: FileTooLargeError):
    logger.warning(f"Fichier trop volumineux: {exc.detail}")
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

@app.exception_handler(VirusDetectedError)
async def virus_detected_exception_handler(request: Request, exc: VirusDetectedError):
    logger.error(f"Virus détecté: {exc.detail}")
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

@app.exception_handler(ExternalServiceError)
async def external_service_exception_handler(request: Request, exc: ExternalServiceError):
    logger.error(f"Erreur de service externe: {exc.detail}")
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Erreur interne inattendue: {str(exc)}")
    return JSONResponse(status_code=500, content={"detail": "Erreur interne du serveur."})

# Intégration des routes API
app.include_router(api_router, prefix=settings.API_V1_STR)

@app.get("/health", tags=["health"])
@app.get(f"{settings.API_V1_STR}/health", tags=["health"])
async def health_check():
    """Vérification de l'état de santé du service."""
    return {"status": "ok"}
