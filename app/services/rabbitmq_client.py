import json
import pika
from loguru import logger
from app.core.config import settings

class RabbitMQClient:
    """
    Client pour gérer les connexions à RabbitMQ.
    Permet de publier des messages d'état (producer) et de consommer des tâches (consumer).
    """

    def __init__(self):
        """Initialise le client RabbitMQ."""
        self.credentials = pika.PlainCredentials(settings.RABBITMQ_USER, settings.RABBITMQ_PASS)
        self.parameters = pika.ConnectionParameters(
            host=settings.RABBITMQ_HOST,
            port=settings.RABBITMQ_PORT,
            credentials=self.credentials,
            heartbeat=60
        )
        self.connection = None
        self.channel = None

    def connect(self):
        """Établit la connexion avec le serveur RabbitMQ et déclare les files d'attente."""
        try:
            self.connection = pika.BlockingConnection(self.parameters)
            self.channel = self.connection.channel()
            
            # Déclarer les queues pour s'assurer qu'elles existent
            self.channel.queue_declare(queue=settings.RABBITMQ_QUEUE_TASKS, durable=True)
            self.channel.queue_declare(queue=settings.RABBITMQ_QUEUE_STATUS, durable=True)
            logger.info("Connecté avec succès à RabbitMQ.")
        except Exception as e:
            logger.error(f"Erreur de connexion à RabbitMQ: {e}")
            raise

    def publish_status(self, task_id: str, status: str, message: str = "", result_paths: dict = None):
        """
        Publie un message de statut pour informer Laravel de l'avancement.
        
        :param task_id: Identifiant unique de la tâche/fichier (ex: id du PDF dans la BDD Laravel)
        :param status: Statut de la tâche (ex: 'started', 'processing', 'completed', 'failed')
        :param message: Message optionnel décrivant le statut
        :param result_paths: Dictionnaire contenant les chemins MinIO des fichiers générés
        """
        if not self.channel or self.channel.is_closed:
            self.connect()

        payload = {
            "task_id": task_id,
            "status": status,
            "message": message,
            "result_paths": result_paths or {}
        }
        
        try:
            self.channel.basic_publish(
                exchange='',
                routing_key=settings.RABBITMQ_QUEUE_STATUS,
                body=json.dumps(payload),
                properties=pika.BasicProperties(
                    delivery_mode=2,  # Rendre le message persistant
                    content_type='application/json'
                )
            )
            logger.info(f"Statut publié pour la tâche {task_id}: {status}")
        except Exception as e:
            logger.error(f"Erreur lors de la publication du statut pour la tâche {task_id}: {e}")

    def close(self):
        """Ferme la connexion proprement."""
        if self.connection and not self.connection.is_closed:
            self.connection.close()
            logger.info("Connexion RabbitMQ fermée.")

rabbitmq_client = RabbitMQClient()
