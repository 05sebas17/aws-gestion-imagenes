import logging
import uuid
import boto3
from botocore.exceptions import ClientError
from werkzeug.utils import secure_filename
from config import Config

logger = logging.getLogger(__name__)

class S3Service:
    def __init__(self, bucket_name=None, region=None):
        self.bucket_name = bucket_name or Config.S3_BUCKET_NAME
        self.region = region or Config.AWS_REGION
        self._client = None

    @property
    def client(self):
        if self._client is None:
            self._client = boto3.client('s3', region_name=self.region)
        return self._client

    def generate_s3_key(self, user_id: str, original_filename: str) -> tuple[str, str]:
        """
        Genera un identificador único y una clave S3 estructurada y segura.
        Estructura: usuarios/{userId}/{imageId}-{nombreSeguro}
        """
        image_id = str(uuid.uuid4())
        safe_name = secure_filename(original_filename) or "image.png"
        s3_key = f"usuarios/{user_id}/{image_id}-{safe_name}"
        return image_id, s3_key, safe_name

    def upload_file(self, file_obj, s3_key: str, content_type: str) -> bool:
        """
        Sube un archivo a S3 con cifrado del lado del servidor SSE-S3.
        """
        try:
            logger.info("Subiendo archivo a S3. Key: %s | Bucket: %s", s3_key, self.bucket_name)
            self.client.upload_fileobj(
                file_obj,
                self.bucket_name,
                s3_key,
                ExtraArgs={
                    'ContentType': content_type,
                    'ServerSideEncryption': 'AES256'
                }
            )
            return True
        except ClientError as e:
            logger.error("Error al subir archivo a S3 (Key: %s): %s", s3_key, e.response.get('Error', {}).get('Message', str(e)))
            raise

    def generate_presigned_url(self, s3_key: str, expiration: int = None, download: bool = False, original_filename: str = None) -> str:
        """
        Genera una URL prefirmada temporal para visualizar o descargar el archivo.
        """
        expiration = expiration or Config.PRESIGNED_URL_EXPIRATION
        params = {
            'Bucket': self.bucket_name,
            'Key': s3_key
        }
        if download and original_filename:
            safe_name = secure_filename(original_filename)
            params['ResponseContentDisposition'] = f'attachment; filename="{safe_name}"'

        try:
            url = self.client.generate_presigned_url(
                'get_object',
                Params=params,
                ExpiresIn=expiration
            )
            return url
        except ClientError as e:
            logger.error("Error al generar URL prefirmada para S3 Key %s: %s", s3_key, e.response.get('Error', {}).get('Message', str(e)))
            raise

    def delete_file(self, s3_key: str) -> bool:
        """
        Elimina un objeto de S3 (utilizado también para rollback o borrado manual).
        """
        try:
            logger.info("Eliminando objeto de S3. Key: %s", s3_key)
            self.client.delete_object(Bucket=self.bucket_name, Key=s3_key)
            return True
        except ClientError as e:
            logger.error("Error al eliminar objeto de S3 (Key: %s): %s", s3_key, e.response.get('Error', {}).get('Message', str(e)))
            raise
