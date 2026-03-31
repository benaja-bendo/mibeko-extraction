import re
from loguru import logger

class MarkdownCleaner:
    """Nettoyeur de Markdown issu de l'extraction PDF."""
    
    @staticmethod
    def clean(markdown_text: str) -> str:
        """Nettoie le markdown extrait des artefacts, normalise la structure."""
        logger.debug("Début du nettoyage du Markdown...")
        if not markdown_text:
            return ""

        # Remplacer les retours à la ligne multiples par un seul
        text = re.sub(r'\n{3,}', '\n\n', markdown_text)
        
        # Supprimer les artefacts communs d'OCR ou d'extraction PDF
        # Ex: "Page 1 of 10", "1/10", en-têtes/pieds de page répétés
        text = re.sub(r'(?i)\bpage\s+\d+\s+(?:of|sur)\s+\d+\b', '', text)
        text = re.sub(r'^\s*\d+/\d+\s*$', '', text, flags=re.MULTILINE)
        
        # Nettoyer les blocs mathématiques LaTeX insérés par MinerU (ex: $\mathbf{n}^{\circ}$ pour n°)
        def clean_latex_math(match):
            inner = match.group(1)
            # Remplacements spécifiques
            inner = inner.replace(r'\circ', '°')
            inner = inner.replace(r'\Omega', 'n')
            inner = inner.replace(r'\rangle', '>')
            
            # Supprimer les commandes latex
            inner = re.sub(r'\\[a-zA-Z]+', '', inner)
            
            # Supprimer les symboles de formatage mathématique et les antislashs restants
            inner = re.sub(r'[\{\}\$\^\~_\\]', '', inner)
            
            # Supprimer les espaces superflus
            inner = re.sub(r'\s+', '', inner)
            
            # Formater correctement "n°" suivi de chiffres
            inner = re.sub(r'^n°(\d)', r'n° \1', inner)
            
            # Séparer "du" si présent
            inner = inner.replace('du', ' du ')
            
            return inner
            
        text = re.sub(r'\$([^$]*)\$', clean_latex_math, text)
        
        # Normaliser les listes (ex: "- " ou "* " ou "1. ")
        text = re.sub(r'^[\*\-]\s+', '- ', text, flags=re.MULTILINE)
        
        # Supprimer les espaces de fin de ligne
        text = re.sub(r'[ \t]+$', '', text, flags=re.MULTILINE)
        
        # Normaliser les titres (S'assurer qu'il y a un espace après le #)
        text = re.sub(r'^(#+)([^#\s])', r'\1 \2', text, flags=re.MULTILINE)
        
        logger.debug(f"Nettoyage du Markdown terminé (longueur: {len(text)}).")
        return text.strip()

markdown_cleaner = MarkdownCleaner()
