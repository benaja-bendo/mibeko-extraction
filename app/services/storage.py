import os
import json
from pathlib import Path
from loguru import logger

class StorageService:
    def __init__(self, base_dir: str = None):
        if base_dir is None:
            # Récupère le dossier racine du projet de manière dynamique (2 dossiers plus haut que ce fichier)
            project_root = Path(__file__).parent.parent.parent
            self.base_dir = project_root / "data"
        else:
            self.base_dir = Path(base_dir)
            
        self.pdf_dir = self.base_dir / "pdf"
        self.md_dir = self.base_dir / "md"
        self.json_dir = self.base_dir / "json"
        
        self._ensure_directories()
        
    def _ensure_directories(self):
        """Crée les répertoires nécessaires s'ils n'existent pas."""
        for directory in [self.pdf_dir, self.md_dir, self.json_dir]:
            directory.mkdir(parents=True, exist_ok=True)
            
    def save_pdf(self, filename: str, content: bytes):
        """Sauvegarde le fichier PDF d'origine."""
        filepath = self.pdf_dir / filename
        with open(filepath, "wb") as f:
            f.write(content)
        logger.debug(f"PDF sauvegardé: {filepath}")
        return filepath
        
    def save_md(self, filename: str, content: str):
        """Sauvegarde le contenu Markdown extrait."""
        filepath = self.md_dir / filename
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)
        logger.debug(f"Markdown sauvegardé: {filepath}")
        return filepath
        
    def save_json(self, filename: str, content):
        """Sauvegarde le résultat JSON."""
        filepath = self.json_dir / filename
        
        # Convertir les modèles Pydantic en dict si nécessaire
        if hasattr(content, "model_dump"):
            data_to_save = content.model_dump(mode='json')
        elif hasattr(content, "dict"):
            data_to_save = content.dict()
        else:
            data_to_save = content
            
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data_to_save, f, ensure_ascii=False, indent=2)
        logger.debug(f"JSON sauvegardé: {filepath}")
        return filepath

storage_service = StorageService()
