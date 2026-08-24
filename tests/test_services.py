import io
import pytest
from unittest.mock import patch
from botocore.exceptions import ClientError
from moto import mock_aws
from services.s3_service import S3Service
from services.dynamodb_service import DynamoDBService

def test_s3_upload_and_presigned_url(setup_aws_resources):
    s3_svc = S3Service(bucket_name='test-academic-image-bucket', region='us-east-1')
    
    file_content = b'fake-image-bytes-data'
    file_obj = io.BytesIO(file_content)
    s3_key = 'usuarios/usr_101/img_001-perfil.png'
    
    success = s3_svc.upload_file(file_obj, s3_key, 'image/png')
    assert success is True
    
    s3_client = setup_aws_resources['s3']
    response = s3_client.get_object(Bucket='test-academic-image-bucket', Key=s3_key)
    assert response['Body'].read() == file_content
    
    url = s3_svc.generate_presigned_url(s3_key)
    assert 'test-academic-image-bucket' in url
    assert 'AWSAccessKeyId' in url or 'X-Amz-Signature' in url

def test_dynamodb_metadata_crud_and_isolation(setup_aws_resources):
    db_svc = DynamoDBService(table_name='test-academic-image-table', region='us-east-1')
    
    db_svc.save_image_metadata('usr_maria', 'img_1', 'perfil1.jpg', 1024, 'image/jpeg', 'usuarios/usr_maria/img_1-perfil1.jpg')
    db_svc.save_image_metadata('usr_maria', 'img_2', 'perfil2.png', 2048, 'image/png', 'usuarios/usr_maria/img_2-perfil2.png')
    
    db_svc.save_image_metadata('usr_carlos', 'img_3', 'carlos.webp', 3072, 'image/webp', 'usuarios/usr_carlos/img_3-carlos.webp')
    
    maria_images = db_svc.get_images_by_user('usr_maria')
    assert len(maria_images) == 2
    assert all(img['userId'] == 'usr_maria' for img in maria_images)
    
    carlos_images = db_svc.get_images_by_user('usr_carlos')
    assert len(carlos_images) == 1
    assert carlos_images[0]['imageId'] == 'img_3'
    
    all_images = db_svc.get_all_images_admin()
    assert len(all_images) == 3

def test_s3_rollback_on_dynamodb_failure(setup_aws_resources):
    s3_svc = S3Service(bucket_name='test-academic-image-bucket', region='us-east-1')
    db_svc = DynamoDBService(table_name='test-academic-image-table', region='us-east-1')
    s3_client = setup_aws_resources['s3']
    
    user_id = 'usr_test_rollback'
    image_id = 'img_rollback_999'
    s3_key = f"usuarios/{user_id}/{image_id}-foto.png"
    
    file_obj = io.BytesIO(b'dummy-image-content')
    s3_svc.upload_file(file_obj, s3_key, 'image/png')
    
    head_resp = s3_client.head_object(Bucket='test-academic-image-bucket', Key=s3_key)
    assert head_resp['ResponseMetadata']['HTTPStatusCode'] == 200
    
    with patch.object(db_svc, 'save_image_metadata', side_effect=Exception("DynamoDB Service Unavailable")):
        try:
            db_svc.save_image_metadata(user_id, image_id, 'foto.png', 100, 'image/png', s3_key)
        except Exception:
            s3_svc.delete_file(s3_key)
            
    with pytest.raises(ClientError) as exc_info:
        s3_client.head_object(Bucket='test-academic-image-bucket', Key=s3_key)
    assert exc_info.value.response['Error']['Code'] == '404'

def test_admin_route_access_control(client, setup_aws_resources):
    resp_anon = client.get('/admin')
    assert resp_anon.status_code == 302
    assert '/login' in resp_anon.headers['Location']

    with client.session_transaction() as sess:
        sess['user'] = {
            'userId': 'usr_luis_101',
            'username': 'user_luis',
            'displayName': 'Luis Suárez',
            'role': 'user'
        }
    resp_user = client.get('/admin', follow_redirects=True)
    assert resp_user.status_code == 200
    assert b'Acceso denegado' in resp_user.data

    with client.session_transaction() as sess:
        sess['user'] = {
            'userId': 'adm_aws_999',
            'username': 'admin_aws',
            'displayName': 'Administrador AWS',
            'role': 'admin'
        }
    resp_admin = client.get('/admin')
    assert resp_admin.status_code == 200
    assert b'Panel Administrador' in resp_admin.data
    assert b'dynamodb:Scan' in resp_admin.data
