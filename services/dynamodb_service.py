import logging
from datetime import datetime, timezone
import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError
from config import Config

logger = logging.getLogger(__name__)

class DynamoDBService:
    def __init__(self, table_name=None, region=None):
        self.table_name = table_name or Config.DYNAMODB_TABLE_NAME
        self.region = region or Config.AWS_REGION
        self._resource = None
        self._table = None

    @property
    def table(self):
        if self._table is None:
            self._resource = boto3.resource('dynamodb', region_name=self.region)
            self._table = self._resource.Table(self.table_name)
        return self._table

    def save_image_metadata(self, user_id: str, image_id: str, file_name: str,
                            file_size: int, content_type: str, s3_key: str) -> dict:
        """
        Registra los metadatos de una imagen en DynamoDB.
        """
        upload_date = datetime.now(timezone.utc).isoformat()
        item = {
            'userId': user_id,
            'imageId': image_id,
            'fileName': file_name,
            'uploadDate': upload_date,
            'fileSize': int(file_size),
            'contentType': content_type,
            's3Key': s3_key
        }

        try:
            logger.info("Guardando metadatos en DynamoDB. PK (userId): %s | SK (imageId): %s", user_id, image_id)
            self.table.put_item(Item=item)
            return item
        except ClientError as e:
            logger.error("Error al guardar metadatos en DynamoDB (userId: %s, imageId: %s): %s",
                         user_id, image_id, e.response.get('Error', {}).get('Message', str(e)))
            raise

    def get_images_by_user(self, user_id: str) -> list[dict]:
        """
        Consulta únicamente las imágenes pertenecientes al userId especificado.
        """
        try:
            logger.info("Consultando imágenes en DynamoDB para userId: %s", user_id)
            response = self.table.query(
                KeyConditionExpression=Key('userId').eq(user_id)
            )
            items = response.get('Items', [])
            # Ordenar por fecha descendente
            items.sort(key=lambda x: x.get('uploadDate', ''), reverse=True)
            return items
        except ClientError as e:
            logger.error("Error al consultar imágenes del usuario %s en DynamoDB: %s",
                         user_id, e.response.get('Error', {}).get('Message', str(e)))
            raise

    def get_image_metadata(self, user_id: str, image_id: str) -> dict | None:
        """
        Obtiene los metadatos de una imagen específica por PK y SK.
        """
        try:
            response = self.table.get_item(
                Key={
                    'userId': user_id,
                    'imageId': image_id
                }
            )
            return response.get('Item')
        except ClientError as e:
            logger.error("Error al obtener metadatos de imagen (userId: %s, imageId: %s): %s",
                         user_id, image_id, e.response.get('Error', {}).get('Message', str(e)))
            raise

    def get_all_images_admin(self) -> list[dict]:
        """
        Operación de administrador para consultar todas las imágenes en la tabla.
        """
        try:
            logger.info("Operación Admin: Escaneando todas las imágenes en DynamoDB")
            response = self.table.scan()
            items = response.get('Items', [])
            items.sort(key=lambda x: x.get('uploadDate', ''), reverse=True)
            return items
        except ClientError as e:
            logger.error("Error al escanear imágenes en DynamoDB (Admin): %s",
                         e.response.get('Error', {}).get('Message', str(e)))
            raise

    def delete_image_metadata(self, user_id: str, image_id: str) -> bool:
        """
        Elimina el registro de metadatos de una imagen en DynamoDB.
        """
        try:
            logger.info("Eliminando metadatos en DynamoDB. userId: %s | imageId: %s", user_id, image_id)
            self.table.delete_item(
                Key={
                    'userId': user_id,
                    'imageId': image_id
                }
            )
            return True
        except ClientError as e:
            logger.error("Error al eliminar metadatos en DynamoDB: %s",
                         e.response.get('Error', {}).get('Message', str(e)))
            raise
