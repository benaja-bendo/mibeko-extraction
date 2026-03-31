from pydantic import BaseModel, Field
from typing import List, Optional, Union, Literal, ForwardRef
from datetime import datetime

class ExtractionMetadata(BaseModel):
    """Métadonnées de l'extraction PDF."""
    page_count: int = Field(default=0, description="Nombre de pages du PDF")
    extraction_date: datetime = Field(default_factory=datetime.utcnow, description="Date et heure de l'extraction")
    confidence_score: float = Field(default=1.0, description="Score de confiance de l'extraction")

# Types pour le contenu d'un article
class ArticleContentItem(BaseModel):
    type: Literal["alinea", "enumeration"]
    content: str
    marker: Optional[str] = Field(default=None, description="Marqueur pour l'énumération (ex: '1°', 'a)')")

class Reference(BaseModel):
    type: Literal["loi", "decret", "arrete", "constitution", "autre"]
    id: Optional[str] = Field(default=None, description="UUID ou identifiant unique du texte cité")
    texte_cite: str = Field(description="Texte brut de la référence")

class Article(BaseModel):
    """Article de loi"""
    type: Literal["Article"] = "Article"
    numero: str = Field(description="Numéro de l'article")
    texte: List[ArticleContentItem] = Field(description="Contenu de l'article divisé en alinéas ou points")
    nature: Optional[str] = Field(default=None, description="Nature de l'article")
    references: Optional[List[Reference]] = Field(default=None, description="Références juridiques citées")

DivisionElement = ForwardRef('Union[DivisionHierarchique, Article]')

class DivisionHierarchique(BaseModel):
    """Division de texte (Titre, Chapitre, etc.)"""
    type: Literal["Partie", "Titre", "Chapitre", "Section", "Sous-section", "Paragraphe"]
    intitule: str = Field(description="L'intitulé de la division")
    elements: List[DivisionElement] = Field(description="Éléments inclus dans cette division")

DivisionHierarchique.update_forward_refs()

class DocumentJournalOfficiel(BaseModel):
    """Texte légal individuel extrait du Journal Officiel"""
    numero_texte: str = Field(description="Numéro d'identification du texte")
    date_publication: Optional[str] = Field(default=None, description="Date de publication au format YYYY-MM-DD")
    intitule_long: str = Field(description="Intitulé complet du texte")
    formule_promulgation: Optional[str] = Field(default=None, description="Phrase de promulgation")
    contenu: List[Union[DivisionHierarchique, Article]] = Field(description="Contenu structuré du texte")
    signatures: Optional[List[str]] = Field(default=None, description="Liste des signataires du texte")

class ExtractionResponse(BaseModel):
    """Réponse normalisée de l'API d'extraction."""
    id: str = Field(description="Identifiant de l'extraction (ex: nom du fichier)")
    source_file: str = Field(description="Nom du fichier source")
    metadata: ExtractionMetadata = Field(description="Métadonnées associées à l'extraction")
    textes: List[DocumentJournalOfficiel] = Field(description="Liste des textes de loi extraits")

class ErrorResponse(BaseModel):
    """Modèle standardisé pour les erreurs API."""
    detail: str = Field(description="Description de l'erreur")
