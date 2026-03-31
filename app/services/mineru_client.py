import httpx
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from app.core.config import settings
from app.core.exceptions import ExternalServiceError

class MinerUClient:
    """
    Client pour interagir avec l'API MinerU.
    Gère l'authentification, les retentatives (retry logic), et les timeouts.
    """
    
    def __init__(self):
        self.api_url = settings.MINERU_API_URL
        self.api_key = settings.MINERU_API_KEY
        self.timeout = httpx.Timeout(settings.MINERU_TIMEOUT)

    async def extract_pdf(self, file_content: bytes, filename: str) -> dict:
        """
        Wrapper pour l'appel avec retentatives afin de capturer et formater
        les exceptions persistantes.
        """
        try:
            return await self._extract_pdf_with_retry(file_content, filename)
        except httpx.HTTPStatusError as e:
            logger.error(f"Erreur HTTP persistante {e.response.status_code} de MinerU: {e.response.text}")
            raise ExternalServiceError(f"Erreur de l'API MinerU (HTTP {e.response.status_code}): {e.response.text}")
        except httpx.RequestError as e:
            logger.error(f"Erreur réseau persistante vers MinerU: {str(e)}")
            raise ExternalServiceError(f"Impossible de se connecter à l'API MinerU: {str(e)}")
        except ExternalServiceError:
            raise
        except Exception as e:
            logger.error(f"Erreur inattendue après retentatives: {str(e)}")
            raise ExternalServiceError(f"Erreur inattendue: {str(e)}")

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((httpx.RequestError, httpx.HTTPStatusError)),
        reraise=True
    )
    async def _extract_pdf_with_retry(self, file_content: bytes, filename: str) -> dict:
        """
        Envoie le fichier PDF à l'API MinerU et retourne le résultat de l'extraction.
        Effectue jusqu'à 3 tentatives en cas d'erreur réseau ou HTTP 5xx.
        """
        headers = {
            "Authorization": f"Bearer {self.api_key}"
        }
        
        files = {
            "file": (filename, file_content, "application/pdf")
        }

        logger.info(f"Envoi du fichier {filename} à l'API MinerU ({self.api_url})...")
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    self.api_url,
                    headers=headers,
                    files=files
                )
                
                # Lever une exception pour les codes d'erreur HTTP (4xx, 5xx)
                response.raise_for_status()
                
                data = response.json()
                logger.info(f"Extraction réussie pour {filename} via MinerU.")
                return data
                
        except httpx.HTTPStatusError as e:
            status_code = e.response.status_code
            logger.error(f"Erreur HTTP {status_code} de MinerU: {e.response.text}")
            if status_code >= 500:
                raise  # Laisse Tenacity réessayer
            else:
                raise ExternalServiceError(f"Erreur de l'API MinerU (HTTP {status_code}): {e.response.text}")
                
        except httpx.RequestError as e:
            logger.error(f"Erreur de requête vers MinerU: {str(e)}")
            raise  # Laisse Tenacity réessayer
            
        except Exception as e:
            logger.error(f"Erreur inattendue lors de la communication avec MinerU: {str(e)}")
            raise ExternalServiceError(f"Erreur inattendue: {str(e)}")

mineru_client = MinerUClient()
