import os
from dotenv import load_dotenv

# Cargar variables de entorno desde archivo .env local si existe
load_dotenv()

class Config:
    """Configuración centralizada de la aplicación."""
    SECRET_KEY = os.getenv('FLASK_SECRET_KEY', 'academic-dev-secret-key-change-in-prod')
    
    # AWS Settings
    AWS_REGION = os.getenv('AWS_REGION', 'us-east-1')
    S3_BUCKET_NAME = os.getenv('S3_BUCKET_NAME', '')
    DYNAMODB_TABLE_NAME = os.getenv('DYNAMODB_TABLE_NAME', '')
    
    # Parámetros de validación de archivos
    MAX_FILE_SIZE_MB = int(os.getenv('MAX_FILE_SIZE_MB', '5'))
    MAX_CONTENT_LENGTH = MAX_FILE_SIZE_MB * 1024 * 1024  # En bytes para Flask
    ALLOWED_EXTENSIONS = {'jpg', 'jpeg', 'png', 'webp'}
    ALLOWED_MIME_TYPES = {
        'image/jpeg',
        'image/png',
        'image/webp'
    }
    
    # Tiempo de expiración de URL prefirmada (en segundos) - 15 minutos
    PRESIGNED_URL_EXPIRATION = int(os.getenv('PRESIGNED_URL_EXPIRATION', '900'))

    @classmethod
    def validate_aws_config(cls):
        """Verifica si las variables esenciales de AWS están configuradas."""
        missing = []
        if not cls.S3_BUCKET_NAME:
            missing.append('S3_BUCKET_NAME')
        if not cls.DYNAMODB_TABLE_NAME:
            missing.append('DYNAMODB_TABLE_NAME')
        return missing
