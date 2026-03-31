import io
from fastapi import UploadFile
from loguru import logger
import clamd
from app.core.config import settings
from app.core.exceptions import FileValidationError, FileTooLargeError, VirusDetectedError, ExternalServiceError

class SecurityService:
    """Service gérant la validation des fichiers et l'analyse antivirus."""
    
    def __init__(self):
        self.cd = None
        if settings.CLAMAV_ENABLED:
            try:
                # Setup ClamAV connection
                self.cd = clamd.ClamdNetworkSocket(
                    settings.CLAMAV_HOST, 
                    settings.CLAMAV_PORT
                )
                logger.info(f"ClamAV activé. Hôte: {settings.CLAMAV_HOST}:{settings.CLAMAV_PORT}")
            except Exception as e:
                logger.warning(f"Impossible de se connecter à ClamAV : {e}")
                self.cd = None
        else:
            logger.info("Analyse antivirus (ClamAV) désactivée via la configuration.")

    async def validate_file(self, file: UploadFile) -> bytes:
        """
        Valide l'extension, le type MIME, la taille, et scanne le fichier pour les virus.
        Retourne le contenu du fichier en bytes si valide.
        """
        logger.debug(f"Début de la validation pour le fichier : {file.filename}")
        
        # 1. Validation de l'extension et du type MIME
        if not file.filename.lower().endswith('.pdf'):
            raise FileValidationError("Seuls les fichiers PDF sont acceptés.")
        
        if file.content_type and file.content_type != "application/pdf":
            raise FileValidationError("Le type MIME du fichier doit être application/pdf.")
            
        # 2. Lecture et validation de la taille
        content = await file.read()
        size = len(content)
        
        if size == 0:
            raise FileValidationError("Le fichier est vide.")
            
        if size > settings.MAX_UPLOAD_SIZE:
            max_mb = settings.MAX_UPLOAD_SIZE / (1024 * 1024)
            raise FileTooLargeError(f"Le fichier dépasse la taille maximale autorisée de {max_mb} MB.")
            
        # 3. Analyse Antivirus (si activée)
        if self.cd and settings.CLAMAV_ENABLED:
            logger.debug("Début du scan antivirus...")
            try:
                # Utilise instream pour envoyer les bytes directement
                scan_result = self.cd.instream(io.BytesIO(content))
                # scan_result format: {'stream': ('OK', None)} ou {'stream': ('FOUND', 'Eicar-Test-Signature')}
                if scan_result and scan_result.get('stream', [None])[0] == 'FOUND':
                    virus_name = scan_result['stream'][1]
                    logger.warning(f"Virus détecté : {virus_name} dans {file.filename}")
                    raise VirusDetectedError(f"Menace détectée dans le fichier : {virus_name}")
                logger.debug("Scan antivirus terminé, fichier sain.")
            except clamd.BufferTooLongError:
                logger.error("Fichier trop grand pour ClamAV.")
                raise FileTooLargeError("Le fichier est trop grand pour être analysé par l'antivirus.")
            except VirusDetectedError:
                raise
            except Exception as e:
                logger.error(f"Erreur lors du scan antivirus : {str(e)}")
                # Selon la politique, on pourrait rejeter ou accepter. Ici on log l'erreur mais on peut continuer ou bloquer.
                # Pour plus de sécurité, on lève une exception
                raise ExternalServiceError(f"Le service d'analyse antivirus est indisponible: {str(e)}")

        # Repositionner le curseur au début du fichier (utile si réutilisé, bien qu'on retourne les bytes)
        await file.seek(0)
        
        logger.info(f"Fichier {file.filename} validé avec succès ({size} bytes).")
        return content

security_service = SecurityService()
