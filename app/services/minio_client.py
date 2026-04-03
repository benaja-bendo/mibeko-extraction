import io
from minio import Minio
from minio.error import S3Error
from loguru import logger
from app.core.config import settings

class MinioClient:
    """
    Client pour interagir avec le stockage MinIO.
    Permet de télécharger les PDF et d'uploader les résultats.
    """

    def __init__(self):
        """Initialise le client MinIO avec les paramètres de configuration."""
        self.client = Minio(
            endpoint=settings.MINIO_ENDPOINT,
            access_key=settings.MINIO_ACCESS_KEY,
            secret_key=settings.MINIO_SECRET_KEY,
            secure=settings.MINIO_SECURE,
        )
        self.bucket_source = settings.MINIO_BUCKET_SOURCE
        self.bucket_dest = settings.MINIO_BUCKET_DEST
        self._ensure_buckets()

    def _ensure_buckets(self):
        """S'assure que les buckets source et destination existent dans MinIO."""
        try:
            if not self.client.bucket_exists(self.bucket_source):
                self.client.make_bucket(self.bucket_source)
                logger.info(f"Bucket MinIO créé : {self.bucket_source}")
            
            if not self.client.bucket_exists(self.bucket_dest):
                self.client.make_bucket(self.bucket_dest)
                logger.info(f"Bucket MinIO créé : {self.bucket_dest}")
        except S3Error as err:
            logger.error(f"Erreur lors de la vérification/création des buckets MinIO: {err}")
        except Exception as e:
            logger.error(f"Erreur de connexion à MinIO: {e}")

    def download_pdf(self, object_name: str) -> bytes:
        """
        Télécharge un fichier PDF depuis le bucket source de MinIO.
        
        :param object_name: Le nom du fichier dans MinIO
        :return: Le contenu du fichier en bytes
        """
        try:
            response = self.client.get_object(self.bucket_source, object_name)
            content = response.read()
            response.close()
            response.release_conn()
            logger.info(f"Fichier téléchargé avec succès depuis MinIO: {object_name}")
            return content
        except S3Error as err:
            logger.error(f"Erreur S3 lors du téléchargement de {object_name}: {err}")
            raise
        except Exception as e:
            logger.error(f"Erreur inattendue lors du téléchargement de {object_name}: {e}")
            raise

    def download_pdf_to_file(self, object_name: str, file_path: str) -> None:
        """
        Télécharge un fichier PDF depuis le bucket source de MinIO directement vers un fichier local.
        Permet d'éviter de charger de gros fichiers en mémoire (OOM).
        
        :param object_name: Le nom du fichier dans MinIO
        :param file_path: Le chemin local où sauvegarder le fichier
        """
        try:
            self.client.fget_object(self.bucket_source, object_name, file_path)
            logger.info(f"Fichier téléchargé avec succès depuis MinIO vers le disque: {object_name} -> {file_path}")
        except S3Error as err:
            logger.error(f"Erreur S3 lors du téléchargement de {object_name}: {err}")
            raise
        except Exception as e:
            logger.error(f"Erreur inattendue lors du téléchargement de {object_name}: {e}")
            raise

    def upload_result(self, object_name: str, content: bytes, content_type: str = "application/json"):
        """
        Upload un fichier résultat (JSON ou MD) vers le bucket destination de MinIO.
        
        :param object_name: Le nom du fichier cible dans MinIO
        :param content: Le contenu du fichier en bytes
        :param content_type: Le type MIME du fichier (ex: application/json)
        """
        try:
            content_stream = io.BytesIO(content)
            self.client.put_object(
                bucket_name=self.bucket_dest,
                object_name=object_name,
                data=content_stream,
                length=len(content),
                content_type=content_type
            )
            logger.info(f"Fichier uploadé avec succès sur MinIO: {object_name}")
        except S3Error as err:
            logger.error(f"Erreur S3 lors de l'upload de {object_name}: {err}")
            raise
        except Exception as e:
            logger.error(f"Erreur inattendue lors de l'upload de {object_name}: {e}")
            raise

minio_client = MinioClient()
