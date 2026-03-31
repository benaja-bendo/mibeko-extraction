from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime

class ExtractionMetadata(BaseModel):
    """Métadonnées de l'extraction PDF."""
    page_count: int = Field(default=0, description="Nombre de pages du PDF")
    extraction_date: datetime = Field(default_factory=datetime.utcnow, description="Date et heure de l'extraction")
    confidence_score: float = Field(default=1.0, description="Score de confiance de l'extraction")

class Section(BaseModel):
    """Une section extraite du document."""
    heading: str = Field(description="Titre de la section")
    content: str = Field(description="Contenu texte de la section")
    level: int = Field(default=1, description="Niveau hiérarchique (ex: 1 pour h1, 2 pour h2)")

class ExtractionResponse(BaseModel):
    """Réponse normalisée de l'API d'extraction."""
    title: str = Field(description="Titre du document (souvent le nom du fichier ou extrait du contenu)")
    sections: List[Section] = Field(description="Liste des sections extraites et structurées")
    metadata: ExtractionMetadata = Field(description="Métadonnées associées à l'extraction")

class ErrorResponse(BaseModel):
    """Modèle standardisé pour les erreurs API."""
    detail: str = Field(description="Description de l'erreur")
