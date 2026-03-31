import re
from loguru import logger
from app.models.schemas import ExtractionResponse, Section, ExtractionMetadata
from typing import List

class JSONTransformer:
    """Transformateur JSON convertissant le Markdown nettoyé en structure JSON hiérarchique avec métadonnées."""
    
    @staticmethod
    def transform(markdown_text: str, title: str, metadata: dict) -> ExtractionResponse:
        """
        Convertit un texte Markdown en structure de sections JSON.
        - markdown_text: le contenu texte nettoyé
        - title: le nom du fichier ou titre extrait
        - metadata: métadonnées additionnelles de MinerU
        """
        logger.debug(f"Début de la transformation JSON pour le document: {title}")
        sections: List[Section] = []
        
        # Regex pour trouver les en-têtes (ex: # Titre)
        # ^(#{1,6})\s+(.*)$ capture les hashtags et le titre
        header_pattern = re.compile(r'^(#{1,6})\s+(.+)$', flags=re.MULTILINE)
        
        # Trouver tous les en-têtes
        matches = list(header_pattern.finditer(markdown_text))
        
        if not matches:
            # Pas d'en-tête trouvé, on crée une seule section avec tout le contenu
            logger.info("Aucun titre Markdown trouvé, création d'une section globale.")
            sections.append(Section(heading="Contenu global", content=markdown_text.strip(), level=1))
        else:
            # S'il y a du texte avant le premier en-tête
            first_match_start = matches[0].start()
            if first_match_start > 0:
                pre_text = markdown_text[:first_match_start].strip()
                if pre_text:
                    sections.append(Section(heading="Introduction", content=pre_text, level=1))
            
            # Parcourir les en-têtes et extraire le contenu suivant
            for i, match in enumerate(matches):
                level = len(match.group(1))
                heading = match.group(2).strip()
                
                start_content = match.end()
                if i + 1 < len(matches):
                    end_content = matches[i+1].start()
                else:
                    end_content = len(markdown_text)
                
                content = markdown_text[start_content:end_content].strip()
                
                sections.append(Section(
                    heading=heading,
                    content=content,
                    level=level
                ))
                
        # Construction des métadonnées
        meta = ExtractionMetadata(
            page_count=metadata.get("page_count", 0),
            confidence_score=metadata.get("confidence_score", 1.0)
        )
        
        logger.debug(f"Transformation JSON terminée. {len(sections)} sections générées.")
        return ExtractionResponse(
            title=title,
            sections=sections,
            metadata=meta
        )

json_transformer = JSONTransformer()
