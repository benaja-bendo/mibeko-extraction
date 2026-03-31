import httpx
from loguru import logger
import tempfile
import os
from mineru_kie_sdk import MineruKIEClient
from app.core.config import settings
from app.core.exceptions import ExternalServiceError

class MinerUClient:
    """
    Client pour interagir avec l'API MinerU via le SDK officiel.
    """
    
    def __init__(self):
        # Utilisation de la clé d'API (pipeline_id) pour initialiser le SDK
        self.api_key = settings.MINERU_API_KEY
        # On peut surcharger l'URL si elle est définie, sinon le SDK utilise l'URL par défaut
        base_url = settings.MINERU_API_URL
        # On s'assure que l'URL a le bon format pour le SDK (sans le /extract final si présent)
        if base_url.endswith('/extract'):
            base_url = base_url.replace('/extract', '')
            
        try:
            self.client = MineruKIEClient(
                pipeline_id=self.api_key,
                base_url=base_url,
                timeout=settings.MINERU_TIMEOUT
            )
            logger.info(f"MinerU KIE SDK initialisé avec base_url: {base_url}")
        except Exception as e:
            logger.error(f"Erreur lors de l'initialisation du SDK MinerU: {str(e)}")
            self.client = None

    async def extract_pdf(self, file_content: bytes, filename: str) -> dict:
        """
        Envoie le fichier PDF à l'API MinerU via le SDK et retourne le résultat.
        Le SDK gère l'upload et le polling pour récupérer les résultats.
        """
        if not self.client:
            raise ExternalServiceError("Le client MinerU n'a pas pu être initialisé.")
            
        logger.info(f"Extraction du fichier {filename} via MinerU SDK...")
        
        # Le SDK nécessite un chemin de fichier physique, on doit donc créer un fichier temporaire
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as temp_file:
            temp_path = temp_file.name
            temp_file.write(file_content)
            
        try:
            # 1. Upload du fichier
            logger.debug(f"Upload du fichier {filename}...")
            file_ids = self.client.upload_file(temp_path)
            
            if not file_ids:
                raise ExternalServiceError("Échec de l'upload: aucun file_id retourné.")
                
            # 2. Récupération des résultats (le SDK gère le polling)
            logger.debug(f"Attente des résultats pour les file_ids: {file_ids}...")
            # timeout et poll_interval peuvent être ajustés si nécessaire
            results = self.client.get_result(
                file_ids=file_ids, 
                timeout=300, 
                poll_interval=10
            )
            
            if not results:
                raise ExternalServiceError("Aucun résultat retourné par l'API.")
                
            # Extraire le résultat du premier fichier (on n'en envoie qu'un seul)
            file_id = str(file_ids[0])
            if file_id not in results or results[file_id] is None:
                raise ExternalServiceError(f"Le traitement a échoué ou a expiré pour le fichier {filename}.")
                
            result_data = results[file_id]
            logger.info(f"Extraction réussie pour {filename} via MinerU SDK.")
            
            # Formater le résultat pour correspondre aux attentes du reste de l'application
            # Le SDK retourne un format spécifique, on s'assure d'avoir au moins le markdown
            formatted_result = {
                "markdown": result_data.get("markdown", ""),
                "metadata": {
                    "file_id": file_id,
                    "status": result_data.get("status"),
                    "raw_data": result_data
                }
            }
            
            return formatted_result
            
        except Exception as e:
            logger.error(f"Erreur lors de l'utilisation du SDK MinerU: {str(e)}")
            raise ExternalServiceError(f"Erreur de l'API MinerU: {str(e)}")
            
        finally:
            # Nettoyage du fichier temporaire
            if os.path.exists(temp_path):
                os.remove(temp_path)

mineru_client = MinerUClient()
