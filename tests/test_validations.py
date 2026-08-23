from app import is_allowed_file
from services.s3_service import S3Service

def test_allowed_extensions():
    """Valida que solo se permitan formatos JPEG, PNG y WebP."""
    assert is_allowed_file('perfil.jpg', 'image/jpeg') is True
    assert is_allowed_file('avatar.jpeg', 'image/jpeg') is True
    assert is_allowed_file('foto.png', 'image/png') is True
    assert is_allowed_file('banner.webp', 'image/webp') is True

def test_disallowed_extensions():
    """Valida que se rechacen archivos potencialmente maliciosos o no soportados."""
    assert is_allowed_file('script.js', 'application/javascript') is False
    assert is_allowed_file('malware.exe', 'application/x-msdownload') is False
    assert is_allowed_file('documento.pdf', 'application/pdf') is False
    assert is_allowed_file('icono.svg', 'image/svg+xml') is False
    assert is_allowed_file('shell.php', 'application/x-php') is False
    assert is_allowed_file('sin_extension', '') is False

def test_s3_key_structure_and_sanitization():
    """Verifica que la clave S3 cumpla la estructura y neutralice path traversal."""
    s3_svc = S3Service(bucket_name='test-bucket', region='us-east-1')
    user_id = 'usr_maria_101'
    
    # Caso 1: Archivo normal
    image_id, s3_key, safe_name = s3_svc.generate_s3_key(user_id, 'mi foto de perfil.png')
    assert s3_key.startswith(f"usuarios/{user_id}/{image_id}-")
    assert safe_name == 'mi_foto_de_perfil.png'
    
    # Caso 2: Intento de Path Traversal
    _, s3_key_malicious, safe_name_malicious = s3_svc.generate_s3_key(user_id, '../../etc/passwd.jpg')
    assert '..' not in safe_name_malicious
    assert s3_key_malicious.startswith(f"usuarios/{user_id}/")
    assert safe_name_malicious == 'etc_passwd.jpg'

def test_app_backend_role_trust_policy_static():
    """
    Comprueba estáticamente en iac/cloudformation.yaml que AppBackendRole:
    - Contiene 'tasks.apprunner.amazonaws.com' como Principal Service.
    - No contiene 'ecs-tasks.amazonaws.com', 'apprunner.amazonaws.com' ni 'ec2.amazonaws.com'.
    """
    import yaml
    from pathlib import Path

    class CfnLoader(yaml.SafeLoader):
        pass

    def _cfn_constructor(loader, node):
        if isinstance(node, yaml.ScalarNode):
            return loader.construct_scalar(node)
        elif isinstance(node, yaml.SequenceNode):
            return loader.construct_sequence(node)
        elif isinstance(node, yaml.MappingNode):
            return loader.construct_mapping(node)
        return None

    for tag in ['!Sub', '!Ref', '!GetAtt', '!Equals', '!If', '!And', '!Or', '!Not', '!Join', '!Select', '!Split', '!FindInMap']:
        yaml.add_constructor(tag, _cfn_constructor, Loader=CfnLoader)

    cfn_path = Path(__file__).parent.parent / 'iac' / 'cloudformation.yaml'
    assert cfn_path.exists(), f"El archivo {cfn_path} no existe."

    with open(cfn_path, 'r', encoding='utf-8') as f:
        content = f.read()
        cfn_dict = yaml.load(content, Loader=CfnLoader)

    role = cfn_dict['Resources']['AppBackendRole']
    policy_doc = role['Properties']['AssumeRolePolicyDocument']
    statements = policy_doc['Statement']

    services = []
    for stmt in statements:
        assert stmt.get('Effect') == 'Allow'
        action = stmt.get('Action')
        assert action == 'sts:AssumeRole' or action == ['sts:AssumeRole']

        principal = stmt.get('Principal', {})
        svc = principal.get('Service')
        if isinstance(svc, str):
            services.append(svc)
        elif isinstance(svc, list):
            services.extend(svc)

    # 1. Comprobar que existe tasks.apprunner.amazonaws.com
    assert 'tasks.apprunner.amazonaws.com' in services

    # 2. Comprobar que NO existen los tres principales anteriores
    obsolete_principals = ['ecs-tasks.amazonaws.com', 'apprunner.amazonaws.com', 'ec2.amazonaws.com']
    for obsolete in obsolete_principals:
        assert obsolete not in services, f"Se encontró el principal obsoleto: {obsolete}"


def test_health_endpoint(client):
    """
    Verifica que la ruta pública GET /health:
    - Retorne HTTP 200 OK.
    - Devuelva exactamente JSON {'status': 'healthy'}.
    - No requiera autenticación ni credenciales AWS.
    """
    response = client.get('/health')
    assert response.status_code == 200
    assert response.is_json
    assert response.get_json() == {'status': 'healthy'}


