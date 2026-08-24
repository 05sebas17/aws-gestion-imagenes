import os
from unittest.mock import patch
import pytest
from werkzeug.security import generate_password_hash
from services.auth_service import AuthService, get_academic_users
from services.dynamodb_service import DynamoDBService

TEST_LUIS_PASSWORD = "TestLuisPassword123!"
TEST_LEIDY_PASSWORD = "TestLeidyPassword123!"
TEST_SEBASTIAN_PASSWORD = "TestSebastianPassword123!"
TEST_ADMIN_PASSWORD = "TestAdminPassword123!"

@pytest.fixture(autouse=True)
def setup_test_password_hashes(monkeypatch):
    monkeypatch.setattr('config.Config.USER_LUIS_PASSWORD_HASH', generate_password_hash(TEST_LUIS_PASSWORD))
    monkeypatch.setattr('config.Config.USER_LEIDY_PASSWORD_HASH', generate_password_hash(TEST_LEIDY_PASSWORD))
    monkeypatch.setattr('config.Config.USER_SEBASTIAN_PASSWORD_HASH', generate_password_hash(TEST_SEBASTIAN_PASSWORD))
    monkeypatch.setattr('config.Config.ADMIN_AWS_PASSWORD_HASH', generate_password_hash(TEST_ADMIN_PASSWORD))

def test_1_login_correcto_luis(client):
    response = client.post('/login', data={
        'username': 'user_luis',
        'password': TEST_LUIS_PASSWORD
    }, follow_redirects=True)
    assert response.status_code == 200
    with client.session_transaction() as sess:
        assert 'user' in sess
        assert sess['user']['userId'] == 'usr_luis_101'
        assert sess['user']['username'] == 'user_luis'
        assert sess['user']['displayName'] == 'Luis Suárez'

def test_2_rechazo_contrasena_incorrecta(client):
    response = client.post('/login', data={
        'username': 'user_luis',
        'password': 'WrongPassword123!'
    }, follow_redirects=True)
    assert response.status_code == 200
    assert 'Usuario o contraseña incorrectos' in response.get_data(as_text=True)
    with client.session_transaction() as sess:
        assert 'user' not in sess

def test_3_rechazo_username_inexistente_mensaje_generico(client):
    response = client.post('/login', data={
        'username': 'user_inexistente_999',
        'password': TEST_LUIS_PASSWORD
    }, follow_redirects=True)
    assert response.status_code == 200
    assert 'Usuario o contraseña incorrectos' in response.get_data(as_text=True)
    with client.session_transaction() as sess:
        assert 'user' not in sess

def test_4_acceso_luis_galeria_despues_login(client):
    client.post('/login', data={'username': 'user_luis', 'password': TEST_LUIS_PASSWORD})
    response = client.get('/')
    assert response.status_code == 200
    assert b'Luis Su' in response.data or b'usr_luis_101' in response.data

def test_5_redireccion_login_sin_sesion(client):
    response = client.get('/')
    assert response.status_code == 302
    assert '/login' in response.headers['Location']

def test_6_prohibicion_acceso_luis_admin(client):
    client.post('/login', data={'username': 'user_luis', 'password': TEST_LUIS_PASSWORD})
    response = client.get('/admin', follow_redirects=True)
    assert response.status_code == 200
    assert b'Acceso denegado' in response.data

def test_7_acceso_correcto_admin_aws(client):
    client.post('/login', data={'username': 'admin_aws', 'password': TEST_ADMIN_PASSWORD})
    response = client.get('/admin')
    assert response.status_code == 200
    assert b'Panel Administrador' in response.data

def test_8_cierre_sesion_limpieza_completa(client):
    client.post('/login', data={'username': 'user_luis', 'password': TEST_LUIS_PASSWORD})
    response = client.get('/logout', follow_redirects=True)
    assert response.status_code == 200
    with client.session_transaction() as sess:
        assert 'user' not in sess
        assert len(sess) == 0 or 'user' not in sess

def test_9_aislamiento_entre_usuarios(setup_aws_resources):
    db_svc = DynamoDBService(table_name='test-academic-image-table', region='us-east-1')
    
    db_svc.save_image_metadata('usr_luis_101', 'img_l1', 'luis.jpg', 1024, 'image/jpeg', 'usuarios/usr_luis_101/img_l1-luis.jpg')
    db_svc.save_image_metadata('usr_leidy_102', 'img_le1', 'leidy.png', 2048, 'image/png', 'usuarios/usr_leidy_102/img_le1-leidy.png')
    db_svc.save_image_metadata('usr_sebastian_103', 'img_s1', 'seba.webp', 3072, 'image/webp', 'usuarios/usr_sebastian_103/img_s1-seba.webp')

    luis_imgs = db_svc.get_images_by_user('usr_luis_101')
    leidy_imgs = db_svc.get_images_by_user('usr_leidy_102')
    seba_imgs = db_svc.get_images_by_user('usr_sebastian_103')

    assert len(luis_imgs) == 1 and luis_imgs[0]['imageId'] == 'img_l1'
    assert len(leidy_imgs) == 1 and leidy_imgs[0]['imageId'] == 'img_le1'
    assert len(seba_imgs) == 1 and seba_imgs[0]['imageId'] == 'img_s1'

def test_10_userid_obtenido_desde_sesion_no_cliente(client):
    client.post('/login', data={'username': 'user_luis', 'password': TEST_LUIS_PASSWORD})
    
    with client.session_transaction() as sess:
        server_user_id = sess['user']['userId']
        assert server_user_id == 'usr_luis_101'

    with patch('app.dynamodb_service.get_images_by_user', return_value=[]) as mock_get_images:
        response = client.get('/api/images?userId=usr_leidy_102')
        assert response.status_code == 200
        json_data = response.get_json()
        assert json_data['userId'] == 'usr_luis_101'
        mock_get_images.assert_called_once_with('usr_luis_101')

def test_11_endpoint_health_publico(client):
    response = client.get('/health')
    assert response.status_code == 200
    assert response.get_json() == {'status': 'healthy'}

def test_12_ausencia_contrasenas_texto_plano_en_git():
    forbidden_terms = ["supersecret123", "password12345", "real_password_key_123"]
    from pathlib import Path
    root_dir = Path(__file__).parent.parent
    
    for path in root_dir.rglob('*'):
        if path.is_file() and path.suffix in ['.py', '.html', '.md', '.json', '.yaml', '.yml']:
            if '.venv' in str(path) or 'venv' in str(path) or '.git' in str(path) or path == Path(__file__):
                continue
            content = path.read_text(encoding='utf-8', errors='ignore')
            for term in forbidden_terms:
                assert term not in content, f"Se encontró término sensible '{term}' en {path}"
