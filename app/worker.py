import json
import asyncio
import os
import tempfile
import pika
import signal
import sys
from loguru import logger
from app.core.config import settings
from app.services.minio_client import minio_client
from app.services.rabbitmq_client import rabbitmq_client
from app.services.mineru_client import mineru_client
from app.services.markdown_cleaner import markdown_cleaner
from app.services.json_transformer import json_transformer

def get_base_name(filename: str) -> str:
    """Retourne le nom du fichier sans extension."""
    return os.path.splitext(os.path.basename(filename))[0]

async def process_task(task_id: str, filename: str):
    """
    Traite la tâche d'extraction d'un PDF :
    1. Télécharge le PDF depuis MinIO.
    2. Lance l'extraction via MinerU.
    3. Nettoie et transforme le résultat.
    4. Upload le JSON et MD vers MinIO.
    5. Envoie un statut de succès avec les chemins vers Laravel.
    """
    logger.info(f"Début du traitement pour la tâche {task_id} et le fichier {filename}")
    
    # Notifie que le traitement a commencé
    rabbitmq_client.publish_status(
        task_id=task_id, 
        status="processing", 
        message="Le PDF est en cours de traitement par MinerU."
    )
    
    try:
        # 1. Télécharger le PDF depuis MinIO (bucket source) en mode streaming
        logger.debug(f"Téléchargement du fichier {filename} depuis MinIO")
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp_file:
            temp_path = tmp_file.name
            
        try:
            minio_client.download_pdf_to_file(filename, temp_path)
            
            # 2. Extraire via MinerU en passant le chemin du fichier (streaming)
            logger.debug(f"Extraction via MinerU pour {filename}")
            mineru_response = await mineru_client.extract_pdf(temp_path, filename)
            
        finally:
            # S'assurer de supprimer le fichier temporaire
            if os.path.exists(temp_path):
                os.remove(temp_path)
                logger.debug(f"Fichier temporaire supprimé : {temp_path}")
        
        raw_markdown = mineru_response.get("markdown", "")
        metadata = mineru_response.get("metadata", {})
        
        # 3. Nettoyer et transformer le Markdown
        logger.debug("Nettoyage du markdown et transformation JSON")
        cleaned_markdown = markdown_cleaner.clean(raw_markdown)
        base_name = get_base_name(filename)
        title = base_name
        
        result_json = json_transformer.transform(
            markdown_text=cleaned_markdown,
            title=title,
            metadata=metadata
        )
        
        # 4. Upload vers MinIO (bucket destination)
        md_filename = f"documents/extractions/{base_name}.md"
        json_filename = f"documents/jsons/{base_name}.json"
        
        # Upload Markdown
        minio_client.upload_result(
            object_name=md_filename,
            content=cleaned_markdown.encode('utf-8'),
            content_type="text/markdown"
        )
        
        # Upload JSON (gérer le dict ou Pydantic model)
        if hasattr(result_json, "model_dump_json"):
            json_bytes = result_json.model_dump_json().encode('utf-8')
        elif hasattr(result_json, "dict"):
            json_bytes = json.dumps(result_json.dict(), ensure_ascii=False).encode('utf-8')
        else:
            json_bytes = json.dumps(result_json, ensure_ascii=False).encode('utf-8')
            
        minio_client.upload_result(
            object_name=json_filename,
            content=json_bytes,
            content_type="application/json"
        )
        
        # 5. Notifier le succès
        result_paths = {
            "markdown": md_filename,
            "json": json_filename,
            "bucket": minio_client.bucket_dest
        }
        
        rabbitmq_client.publish_status(
            task_id=task_id,
            status="completed",
            message="L'extraction s'est terminée avec succès.",
            result_paths=result_paths
        )
        logger.info(f"Tâche {task_id} complétée avec succès.")
        
    except Exception as e:
        logger.error(f"Erreur lors du traitement de la tâche {task_id}: {e}")
        # Notifier l'échec
        rabbitmq_client.publish_status(
            task_id=task_id,
            status="failed",
            message=f"Erreur lors de l'extraction: {str(e)}"
        )
        raise e

def on_message_callback(ch, method, properties, body):
    """Callback appelé à chaque réception d'un message RabbitMQ."""
    try:
        data = json.loads(body.decode("utf-8"))
        task_id = data.get("task_id")
        filename = data.get("filename")  # Le nom/chemin du fichier dans MinIO
        
        if not task_id or not filename:
            logger.error("Message invalide: task_id ou filename manquant")
            ch.basic_ack(delivery_tag=method.delivery_tag)
            return
            
        logger.info(f"Message reçu pour la tâche {task_id}, fichier {filename}")
        
        # On utilise asyncio.run pour exécuter la coroutine dans un process bloquant (RabbitMQ pika)
        asyncio.run(process_task(task_id, filename))
        
        # Confirmer que le message a été traité
        ch.basic_ack(delivery_tag=method.delivery_tag)
        
    except json.JSONDecodeError:
        logger.error(f"Impossible de décoder le message JSON: {body}")
        ch.basic_ack(delivery_tag=method.delivery_tag)
    except Exception as e:
        logger.error(f"Erreur inattendue dans le callback: {e}")
        # En cas d'erreur inattendue, on remet le message dans la file (DLQ via nack avec requeue=False)
        ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)

def handle_sigterm(signum, frame):
    """Gère le signal SIGTERM envoyé par Docker pour un arrêt propre."""
    logger.info("Signal de terminaison reçu (SIGTERM/SIGINT). Arrêt propre du worker...")
    rabbitmq_client.close()
    sys.exit(0)

def start_worker():
    """Démarre le worker qui écoute la file d'attente RabbitMQ en permanence."""
    # Capture des signaux pour le graceful shutdown
    signal.signal(signal.SIGTERM, handle_sigterm)
    signal.signal(signal.SIGINT, handle_sigterm)
    
    try:
        rabbitmq_client.connect()
        logger.info(f"Worker en attente de messages sur la queue '{settings.RABBITMQ_QUEUE_TASKS}'...")
        
        # S'assurer de ne prendre qu'un message à la fois
        rabbitmq_client.channel.basic_qos(prefetch_count=1)
        
        rabbitmq_client.channel.basic_consume(
            queue=settings.RABBITMQ_QUEUE_TASKS,
            on_message_callback=on_message_callback
        )
        
        rabbitmq_client.channel.start_consuming()
    except KeyboardInterrupt:
        logger.info("Arrêt du worker...")
        rabbitmq_client.close()
    except Exception as e:
        logger.error(f"Erreur fatale du worker: {e}")
        rabbitmq_client.close()

if __name__ == "__main__":
    start_worker()
