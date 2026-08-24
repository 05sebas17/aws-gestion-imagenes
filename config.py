import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.getenv('FLASK_SECRET_KEY', 'academic-dev-secret-key-change-in-prod')
    
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    SESSION_COOKIE_SECURE = os.getenv('FLASK_COOKIE_SECURE', 'False').lower() in ('true', '1')
    
    USER_LUIS_PASSWORD_HASH = os.getenv('USER_LUIS_PASSWORD_HASH', '')
    USER_LEIDY_PASSWORD_HASH = os.getenv('USER_LEIDY_PASSWORD_HASH', '')
    USER_SEBASTIAN_PASSWORD_HASH = os.getenv('USER_SEBASTIAN_PASSWORD_HASH', '')
    ADMIN_AWS_PASSWORD_HASH = os.getenv('ADMIN_AWS_PASSWORD_HASH', '')

    AWS_REGION = os.getenv('AWS_REGION', 'us-east-1')
    S3_BUCKET_NAME = os.getenv('S3_BUCKET_NAME', '')
    DYNAMODB_TABLE_NAME = os.getenv('DYNAMODB_TABLE_NAME', '')
    
    MAX_FILE_SIZE_MB = int(os.getenv('MAX_FILE_SIZE_MB', '5'))
    MAX_CONTENT_LENGTH = MAX_FILE_SIZE_MB * 1024 * 1024
    ALLOWED_EXTENSIONS = {'jpg', 'jpeg', 'png', 'webp'}
    ALLOWED_MIME_TYPES = {
        'image/jpeg',
        'image/png',
        'image/webp'
    }
    
    PRESIGNED_URL_EXPIRATION = int(os.getenv('PRESIGNED_URL_EXPIRATION', '900'))

    @classmethod
    def validate_aws_config(cls):
        missing = []
        if not cls.S3_BUCKET_NAME:
            missing.append('S3_BUCKET_NAME')
        if not cls.DYNAMODB_TABLE_NAME:
            missing.append('DYNAMODB_TABLE_NAME')
        return missing

