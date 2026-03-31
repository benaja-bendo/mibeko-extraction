from fastapi import APIRouter, UploadFile, File, Depends
from loguru import logger
import os
from app.models.schemas import ExtractionResponse, ErrorResponse
from app.services.security import security_service
from app.services.mineru_client import mineru_client
from app.services.markdown_cleaner import markdown_cleaner
from app.services.json_transformer import json_transformer
from app.services.storage import storage_service
from app.core.exceptions import (
    FileValidationError, FileTooLargeError, 
    VirusDetectedError, ExternalServiceError
)

router = APIRouter()

@router.post(
    "/pdf", 
    response_model=ExtractionResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Fichier invalide"},
        406: {"model": ErrorResponse, "description": "Virus détecté"},
        413: {"model": ErrorResponse, "description": "Fichier trop volumineux"},
        502: {"model": ErrorResponse, "description": "Erreur d'un service externe (MinerU)"},
    },
    summary="Extrait le contenu d'un fichier PDF"
)
async def extract_pdf(file: UploadFile = File(..., description="Le fichier PDF à extraire")):
    """
    Accepte un fichier PDF en entrée et retourne son contenu extrait et structuré en JSON.
    - Valide le fichier (format, taille, antivirus).
    - Interroge l'API MinerU pour l'extraction.
    - Nettoie le Markdown retourné.
    - Transforme le résultat en JSON hiérarchique avec métadonnées.
    """
    logger.info(f"Nouvelle requête d'extraction pour le fichier: {file.filename}")
    
    # 1. Validation de sécurité (Taille, Extension, Antivirus)
    file_content = await security_service.validate_file(file)
    
    # 1.5 Sauvegarde du PDF original
    storage_service.save_pdf(file.filename, file_content)
    
    # 2. Appel à l'API MinerU
    mineru_response = await mineru_client.extract_pdf(file_content, file.filename)
    
    # 3. Extraction des données utiles de la réponse MinerU
    # On suppose que MinerU renvoie {"markdown": "...", "metadata": {"page_count": X, "confidence_score": Y}}
    raw_markdown = mineru_response.get("markdown", "")
    metadata = mineru_response.get("metadata", {})
    
    if not raw_markdown:
        logger.warning(f"Aucun contenu markdown retourné par MinerU pour {file.filename}")
        
    # 4. Nettoyage du Markdown
    cleaned_markdown = markdown_cleaner.clean(raw_markdown)
    
    # 4.5 Sauvegarde du Markdown
    base_name = os.path.splitext(file.filename)[0]
    storage_service.save_md(f"{base_name}.md", cleaned_markdown)
    
    # 5. Transformation en JSON hiérarchique
    # On utilise le nom du fichier (sans extension) comme titre par défaut
    title = base_name
    
    result = json_transformer.transform(
        markdown_text=cleaned_markdown,
        title=title,
        metadata=metadata
    )
    
    # 5.5 Sauvegarde du JSON
    storage_service.save_json(f"{base_name}.json", result)
    
    logger.info(f"Extraction terminée avec succès pour: {file.filename}")
    return result
