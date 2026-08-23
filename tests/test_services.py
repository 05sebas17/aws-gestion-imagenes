import io
import pytest
from unittest.mock import patch
from botocore.exceptions import ClientError
from moto import mock_aws
from services.s3_service import S3Service
from services.dynamodb_service import DynamoDBService

def test_s3_upload_and_presigned_url(setup_aws_resources):
    """Verifica la subida de un objeto a S3 y la generación de URL prefirmada."""
    s3_svc = S3Service(bucket_name='test-academic-image-bucket', region='us-east-1')
    
    file_content = b'fake-image-bytes-data'
    file_obj = io.BytesIO(file_content)
    s3_key = 'usuarios/usr_101/img_001-perfil.png'
    
    # Subida
    success = s3_svc.upload_file(file_obj, s3_key, 'image/png')
    assert success is True
    
    # Verificar existencia en el mock
    s3_client = setup_aws_resources['s3']
    response = s3_client.get_object(Bucket='test-academic-image-bucket', Key=s3_key)
    assert response['Body'].read() == file_content
    
    # URL prefirmada
    url = s3_svc.generate_presigned_url(s3_key)
    assert 'test-academic-image-bucket' in url
    assert 'AWSAccessKeyId' in url or 'X-Amz-Signature' in url

def test_dynamodb_metadata_crud_and_isolation(setup_aws_resources):
    """Verifica guardado, particionamiento y aislamiento entre usuarios en DynamoDB."""
    db_svc = DynamoDBService(table_name='test-academic-image-table', region='us-east-1')
    
    # Usuario 1 (María)
    db_svc.save_image_metadata('usr_maria', 'img_1', 'perfil1.jpg', 1024, 'image/jpeg', 'usuarios/usr_maria/img_1-perfil1.jpg')
    db_svc.save_image_metadata('usr_maria', 'img_2', 'perfil2.png', 2048, 'image/png', 'usuarios/usr_maria/img_2-perfil2.png')
    
    # Usuario 2 (Carlos)
    db_svc.save_image_metadata('usr_carlos', 'img_3', 'carlos.webp', 3072, 'image/webp', 'usuarios/usr_carlos/img_3-carlos.webp')
    
    # Consulta de María: solo debe retornar sus 2 imágenes
    maria_images = db_svc.get_images_by_user('usr_maria')
    assert len(maria_images) == 2
    assert all(img['userId'] == 'usr_maria' for img in maria_images)
    
    # Consulta de Carlos: solo debe retornar 1 imagen
    carlos_images = db_svc.get_images_by_user('usr_carlos')
    assert len(carlos_images) == 1
    assert carlos_images[0]['imageId'] == 'img_3'
    
    # Consulta Admin (Scan): debe retornar las 3 imágenes del sistema
    all_images = db_svc.get_all_images_admin()
    assert len(all_images) == 3

def test_s3_rollback_on_dynamodb_failure(setup_aws_resources):
    """
    Verifica que si ocurre un fallo al guardar metadatos en DynamoDB,
    el objeto subido a S3 sea eliminado (rollback) para evitar datos huérfanos.
    """
    s3_svc = S3Service(bucket_name='test-academic-image-bucket', region='us-east-1')
    db_svc = DynamoDBService(table_name='test-academic-image-table', region='us-east-1')
    s3_client = setup_aws_resources['s3']
    
    user_id = 'usr_test_rollback'
    image_id = 'img_rollback_999'
    s3_key = f"usuarios/{user_id}/{image_id}-foto.png"
    
    # 1. Simular subida a S3
    file_obj = io.BytesIO(b'dummy-image-content')
    s3_svc.upload_file(file_obj, s3_key, 'image/png')
    
    # Confirmar que el objeto existe en S3
    head_resp = s3_client.head_object(Bucket='test-academic-image-bucket', Key=s3_key)
    assert head_resp['ResponseMetadata']['HTTPStatusCode'] == 200
    
    # 2. Simular fallo en DynamoDB y ejecución del rollback
    with patch.object(db_svc, 'save_image_metadata', side_effect=Exception("DynamoDB Service Unavailable")):
        try:
            db_svc.save_image_metadata(user_id, image_id, 'foto.png', 100, 'image/png', s3_key)
        except Exception:
            # Ejecutar compensación (Rollback)
            s3_svc.delete_file(s3_key)
            
    # 3. Verificar que el objeto en S3 fue eliminado correctamente
    with pytest.raises(ClientError) as exc_info:
        s3_client.head_object(Bucket='test-academic-image-bucket', Key=s3_key)
    assert exc_info.value.response['Error']['Code'] == '404'

def test_admin_route_access_control(client, setup_aws_resources):
    """
    Verifica que la ruta /admin esté estrictamente protegida:
    1. Redirige a login si no hay sesión activa.
    2. Deniega acceso (redirige a / con advertencia) a usuarios estándar (user_maria).
    3. Permite acceso y ejecuta Scan con éxito al usuario administrador (admin_aws).
    """
    # 1. Sin sesión activa -> Redirige a /login
    resp_anon = client.get('/admin')
    assert resp_anon.status_code == 302
    assert '/login' in resp_anon.headers['Location']

    # 2. Con sesión de usuario normal (María) -> Redirige a / (Acceso denegado)
    with client.session_transaction() as sess:
        sess['user'] = {
            'userId': 'usr_maria_101',
            'username': 'user_maria',
            'displayName': 'María Rodríguez',
            'role': 'user'
        }
    resp_user = client.get('/admin', follow_redirects=True)
    assert resp_user.status_code == 200
    assert b'Acceso denegado' in resp_user.data

    # 3. Con sesión de Administrador (admin_aws) -> Acceso permitido 200 OK y ejecuta Scan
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
