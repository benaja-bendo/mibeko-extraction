import httpx
from loguru import logger
import asyncio
import zipfile
import io
import os
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from app.core.config import settings
from app.core.exceptions import ExternalServiceError

class MinerUClient:
    """
    Client pour interagir avec l'API MinerU v4.
    """
    
    def __init__(self):
        self.api_key = settings.MINERU_API_KEY
        
        # MinerU v4 API
        base_url = settings.MINERU_API_URL
        if "/api/kie" in base_url:
            base_url = base_url.replace("/api/kie", "/api/v4")
        elif not base_url.endswith("/api/v4"):
            if "mineru.net" in base_url:
                base_url = "https://mineru.net/api/v4"
                
        self.base_url = base_url
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        logger.info(f"MinerU Client initialisé avec base_url: {self.base_url}")

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((httpx.HTTPError, ExternalServiceError)),
        reraise=True
    )
    async def extract_pdf(self, file_path_or_content, filename: str) -> dict:
        """
        Envoie le fichier PDF à l'API MinerU et retourne le résultat.
        Accepte soit le contenu brut (bytes), soit un chemin de fichier local (str) pour le streaming.
        """
        if not self.api_key:
            raise ExternalServiceError("La clé API MinerU n'est pas configurée.")
            
        logger.info(f"Extraction du fichier {filename} via MinerU API...")
        
        async with httpx.AsyncClient(timeout=settings.MINERU_TIMEOUT) as client:
            try:
                # 1. Demander une URL d'upload
                logger.debug(f"Demande d'URL d'upload pour {filename}...")
                payload = {"files": [{"name": filename, "is_ocr": True}]}
                resp = await client.post(f"{self.base_url}/file-urls/batch", headers=self.headers, json=payload)
                resp.raise_for_status()
                
                data = resp.json()
                if data.get("code") != 0:
                    raise ExternalServiceError(f"Erreur API: {data.get('msg')}")
                
                batch_id = data["data"]["batch_id"]
                upload_url = data["data"]["file_urls"][0]
                
                # 2. Uploader le fichier
                logger.debug(f"Upload du fichier {filename} vers l'URL signée...")
                if isinstance(file_path_or_content, str) and os.path.exists(file_path_or_content):
                    # Mode streaming avec fichier temporaire local
                    with open(file_path_or_content, "rb") as f:
                        file_data = f.read()
                    upload_resp = await client.put(upload_url, content=file_data)
                else:
                    # Mode bytes (en RAM)
                    upload_resp = await client.put(upload_url, content=file_path_or_content)
                upload_resp.raise_for_status()
                
                # 3. Polling du statut
                logger.debug(f"Attente des résultats pour batch_id: {batch_id}...")
                poll_interval = 5
                max_retries = 60 # 5 minutes max
                
                result_data = None
                for _ in range(max_retries):
                    poll_resp = await client.get(f"{self.base_url}/extract-results/batch/{batch_id}", headers=self.headers)
                    poll_resp.raise_for_status()
                    poll_data = poll_resp.json()
                    
                    if poll_data.get("code") != 0:
                        raise ExternalServiceError(f"Erreur API lors du polling: {poll_data.get('msg')}")
                        
                    extract_results = poll_data["data"]["extract_result"]
                    if not extract_results:
                        raise ExternalServiceError("Aucun résultat dans la réponse de polling.")
                        
                    file_result = extract_results[0]
                    state = file_result.get("state")
                    
                    if state == "done":
                        result_data = file_result
                        break
                    elif state == "failed":
                        err_msg = file_result.get("err_msg", "Erreur inconnue")
                        raise ExternalServiceError(f"L'extraction a échoué: {err_msg}")
                        
                    await asyncio.sleep(poll_interval)
                    
                if not result_data:
                    raise ExternalServiceError("Le traitement a expiré.")
                    
                # 4. Télécharger le résultat (zip)
                zip_url = result_data.get("full_zip_url")
                if not zip_url:
                    raise ExternalServiceError("Aucune URL de téléchargement (full_zip_url) retournée.")
                    
                logger.debug("Téléchargement de l'archive de résultats...")
                async with httpx.AsyncClient(timeout=120.0) as zip_client:
                    zip_resp = await zip_client.get(zip_url)
                    zip_resp.raise_for_status()
                    
                # 5. Extraire le markdown du zip
                markdown_content = ""
                try:
                    with zipfile.ZipFile(io.BytesIO(zip_resp.content)) as z:
                        md_files = [f for f in z.namelist() if f.endswith('.md')]
                        if not md_files:
                            logger.warning("Aucun fichier markdown trouvé dans l'archive.")
                        else:
                            target_md = "full.md" if "full.md" in md_files else md_files[0]
                            markdown_content = z.read(target_md).decode("utf-8")
                except zipfile.BadZipFile:
                    raise ExternalServiceError("L'archive téléchargée est corrompue.")
                except Exception as e:
                    raise ExternalServiceError(f"Erreur lors de la lecture de l'archive: {str(e)}")

                logger.info(f"Extraction réussie pour {filename}.")
                
                formatted_result = {
                    "markdown": markdown_content,
                    "metadata": {
                        "batch_id": batch_id,
                        "status": "done",
                        "raw_data": result_data
                    }
                }
                
                return formatted_result
                
            except httpx.HTTPError as e:
                logger.error(f"Erreur HTTP lors de l'utilisation de l'API MinerU: {str(e)}")
                raise ExternalServiceError(f"Erreur réseau avec l'API MinerU: {str(e)}")
            except Exception as e:
                logger.error(f"Erreur inattendue: {str(e)}")
                if isinstance(e, ExternalServiceError):
                    raise
                raise ExternalServiceError(f"Erreur de l'API MinerU: {str(e)}")

mineru_client = MinerUClient()
