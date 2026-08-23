import os
import pytest
import boto3
from moto import mock_aws
from app import app as flask_app
from config import Config

# Establecer credenciales falsas para pruebas locales con moto
os.environ['AWS_ACCESS_KEY_ID'] = 'testing_mock_key'
os.environ['AWS_SECRET_ACCESS_KEY'] = 'testing_mock_secret'
os.environ['AWS_SECURITY_TOKEN'] = 'testing_mock_token'
os.environ['AWS_SESSION_TOKEN'] = 'testing_mock_session'
os.environ['AWS_DEFAULT_REGION'] = 'us-east-1'
os.environ['AWS_REGION'] = 'us-east-1'
os.environ['S3_BUCKET_NAME'] = 'test-academic-image-bucket'
os.environ['DYNAMODB_TABLE_NAME'] = 'test-academic-image-table'

@pytest.fixture
def app():
    flask_app.config.update({
        'TESTING': True,
        'SECRET_KEY': 'test-secret-key',
        'WTF_CSRF_ENABLED': False
    })
    return flask_app

@pytest.fixture
def client(app):
    return app.test_client()

@pytest.fixture
def runner(app):
    return app.test_cli_runner()

@pytest.fixture
def aws_credentials():
    """Mocked AWS Credentials for moto."""
    os.environ['AWS_ACCESS_KEY_ID'] = 'testing'
    os.environ['AWS_SECRET_ACCESS_KEY'] = 'testing'
    os.environ['AWS_SECURITY_TOKEN'] = 'testing'
    os.environ['AWS_SESSION_TOKEN'] = 'testing'
    os.environ['AWS_DEFAULT_REGION'] = 'us-east-1'

@pytest.fixture
def setup_aws_resources(aws_credentials):
    """Crea los recursos mockeados de S3 y DynamoDB para los tests."""
    with mock_aws():
        s3 = boto3.client('s3', region_name='us-east-1')
        s3.create_bucket(Bucket='test-academic-image-bucket')

        dynamodb = boto3.resource('dynamodb', region_name='us-east-1')
        table = dynamodb.create_table(
            TableName='test-academic-image-table',
            KeySchema=[
                {'AttributeName': 'userId', 'KeyType': 'HASH'},
                {'AttributeName': 'imageId', 'KeyType': 'RANGE'}
            ],
            AttributeDefinitions=[
                {'AttributeName': 'userId', 'AttributeType': 'S'},
                {'AttributeName': 'imageId', 'AttributeType': 'S'}
            ],
            BillingMode='PAY_PER_REQUEST'
        )
        table.wait_until_exists()

        yield {
            's3': s3,
            'dynamodb': dynamodb,
            'table': table
        }
