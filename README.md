# Gestión Segura y Escalable de Imágenes de Perfil de Usuarios en AWS

Aplicación web académica desarrollada con **Python 3, Flask y AWS Boto3** para el almacenamiento seguro de imágenes en **Amazon S3**, registro estructurado de metadatos en **Amazon DynamoDB** y control de acceso basado en el principio de **mínimo privilegio con AWS IAM**.

---

## Diagrama de Arquitectura

```mermaid
flowchart TD
    subgraph Cliente["Cliente / Frontend"]
        A["Navegador Web (HTML5/CSS3/JS)"]
    end

    subgraph Backend["Backend (Flask / Python 3)"]
        B["app.py (Rutas & Middlewares)"]
        AUTH["auth_service.py (Aislamiento por userId)"]
        S3S["s3_service.py (Subida, Rollback & Presigned URLs)"]
        DYNS["dynamodb_service.py (Partición PK: userId, SK: imageId)"]
    end

    subgraph AWS["Servicios Cloud de AWS"]
        S3[("Amazon S3 (Bucket Privado)\n- SSE-S3 AES256\n- Block Public Access: ON\n- Key: usuarios/{userId}/{imageId}-{filename}")]
        DDB[("Amazon DynamoDB (Table)\n- PK: userId (String)\n- SK: imageId (String)\n- Billing: On-Demand")]
        IAM["AWS IAM\n- App Least Privilege Policy\n- Admin Scan/Manage Policy"]
    end

    A -->|"1. Autenticación / Selección Usuario"| AUTH
    A -->|"2. POST /upload (Imagen <= 5MB)"| B
    B -->|"3. Validar MIME & Extensión"| B
    B -->|"4. Subir Objeto Cifrado"| S3S
    S3S -->|"5. PutObject (SSE-S3)"| S3
    B -->|"6. Guardar Metadatos"| DYNS
    DYNS -->|"7. PutItem (PK=userId)"| DDB
    DYNS -.->|"Si Falla DynamoDB:\nRollback Compensatorio"| S3S
    S3S -.->|"DeleteObject"| S3
    A -->|"8. GET /image/view (Pre-signed URL)"| S3S
    S3S -->|"9. Generar URL temporal (15 min)"| S3
    A -->|"10. Carga directa segura"| S3
```

---

## Requisitos Previos

1. **Python 3.10+** instalado en el sistema.
2. **Cuenta de AWS** activa con permisos para crear recursos S3, DynamoDB e IAM.
3. **AWS CLI** instalado y configurado (`aws configure`).

---

## Configuración del Entorno

### 1. Clonar o ingresar al proyecto

```bash
cd aws-gestion-imagenes
```

### 2. Crear y activar el entorno virtual en Windows

- En **PowerShell**:
  ```powershell
  python -m venv venv
  .\venv\Scripts\Activate.ps1
  ```
- En **CMD**:
  ```cmd
  python -m venv venv
  venv\Scripts\activate.bat
  ```

### 3. Instalar dependencias

```bash
pip install -r requirements.txt
```

### 4. Configurar variables de entorno

Copia la plantilla `.env.example` como `.env`:

```powershell
Copy-Item .env.example .env
```

Edita `.env` con los nombres de tus recursos AWS reales (o tras desplegar CloudFormation):

```ini
AWS_REGION=us-east-1
S3_BUCKET_NAME=
DYNAMODB_TABLE_NAME=
MAX_FILE_SIZE_MB=5
FLASK_SECRET_KEY=
```

---

## Despliegue de Infraestructura como Código (CloudFormation)

El proyecto incluye la plantilla `iac/cloudformation.yaml` que aprovisiona automáticamente:

- **Bucket S3** con bloqueo público total, cifrado `AES256` y ciclo de vida de aborto multipart.
- **Tabla DynamoDB** particionada por `userId` y ordenada por `imageId` (modo On-Demand).
- **Rol IAM** (`aws-gestion-imagenes-app-role-dev`) con permisos de mínimo privilegio.

### Desplegar con AWS CLI:

```bash
aws cloudformation deploy `
  --template-file iac/cloudformation.yaml `
  --stack-name aws-gestion-imagenes-stack `
  --capabilities CAPABILITY_NAMED_IAM `
  --parameter-overrides EnvironmentName=dev ProjectTag=aws-gestion-imagenes
```

### Consultar los nombres de los recursos creados:

```bash
aws cloudformation describe-stacks `
  --stack-name aws-gestion-imagenes-stack `
  --query "Stacks[0].Outputs"
```

Copia el `S3BucketName` y `DynamoDBTableName` devueltos en tu archivo `.env`.

---

## Despliegue en AWS App Runner

La aplicación está configurada para desplegarse directamente desde código fuente utilizando **AWS App Runner** en la región `us-east-1` con el runtime **Python 3.11**.

### 1. Archivo de Configuración (`apprunner.yaml`)

El repositorio contiene el archivo `apprunner.yaml` en su raíz con la siguiente especificación:

```yaml
version: 1.0
runtime: python311
build:
  commands:
    build:
      - echo "Build de la aplicación Flask"
run:
  runtime-version: 3.11
  pre-run:
    - pip3 install -r requirements.txt
  command: gunicorn app:app --bind 0.0.0.0:8080 --workers 2 --threads 2 --timeout 120
  network:
    port: 8080
    env: PORT
```

### 2. Autenticación e IAM Instance Role

- **Rol de Instancia**: `aws-gestion-imagenes-app-role-dev`.
- **Trust Policy**: Confía exclusivamente en la entidad de servicio `tasks.apprunner.amazonaws.com`.
- **Seguridad**: La aplicación obtiene credenciales temporales automáticamente mediante la cadena de credenciales por defecto de AWS Boto3 a través del rol de instancia asignado. **Nunca deben configurarse `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` ni tokens estáticos.**

### 3. Variables de Entorno en App Runner

Configura únicamente las siguientes variables de entorno en la consola o despliegue de App Runner:

- `AWS_REGION`: Región de AWS (ej. `us-east-1`).
- `S3_BUCKET_NAME`: Nombre del bucket S3 creado previamente.
- `DYNAMODB_TABLE_NAME`: Nombre de la tabla DynamoDB creada previamente.
- `MAX_FILE_SIZE_MB`: Límite máximo de tamaño de archivo (ej. `5`).
- `FLASK_SECRET_KEY`: Clave secreta segura para sesiones de Flask (generar una clave aleatoria fuerte para producción).

### 4. Health Check

App Runner debe configurarse para monitorear el endpoint público de estado:

- **Ruta**: `GET /health`
- **Respuesta esperada**: HTTP 200 OK con payload JSON `{"status": "healthy"}`.
- **Puerto**: `8080`.

---

## Ejecución Local de la Aplicación

Con el entorno virtual activo y el archivo `.env` configurado:

```bash
python app.py
```

Abre en tu navegador [http://127.0.0.1:5000](http://127.0.0.1:5000).

### Autenticación Académica con Usuario y Contraseña:

La aplicación implementa un inicio de sesión local mediante formulario (`username` y `password`):

- Las contraseñas se verifican con hashes seguros utilizando `werkzeug.security.check_password_hash`.
- Los valores reales de los hashes permanecen exclusivamente en el archivo local `.env` (excluido en `.gitignore`).
- Para generar contraseñas locales temporales de demostración y sus hashes, ejecuta:
  ```bash
  python scripts/generate_demo_passwords.py
  ```

### Usuarios Académicos Predefinidos:

- **Luis Suárez** (`user_luis` / `usr_luis_101` / `lsuarez31@unisalle.edu.co`): Usuario estándar.
- **Leidy Arboleda** (`user_leidy` / `usr_leidy_102` / `lmunoz24@unisalle.edu.co`): Usuario estándar.
- **Sebastián Martín** (`user_sebastian` / `usr_sebastian_103` / `smartin14@unisalle.edu.co`): Usuario estándar.
- **Administrador AWS** (`admin_aws` / `adm_aws_999` / `sebasmartin.17@hotmail.com`): Rol administrador con acceso a la ruta `/admin`.

> [!NOTE]
> **Notas de Arquitectura y Seguridad:**
>
> 1. La autenticación mediante formulario y Werkzeug sirve como demostración para el entorno académico. En una implementación empresarial en producción, debería utilizarse **Amazon Cognito User Pools**.
> 2. Los usuarios de la aplicación (`user_luis`, `admin_aws`, etc.) son identidades de aplicación y **NO son usuarios de AWS IAM**.
> 3. Las credenciales del usuario IAM local se utilizan exclusivamente en el servidor backend (vía Boto3) para autorizar las operaciones hacia S3 y DynamoDB.

---

## Políticas de Seguridad y Mínimo Privilegio

1. **Bucket S3 Privado y Cifrado**:
   - Bloqueo total de acceso público (`BlockPublicAcls`, `BlockPublicPolicy`, etc.).
   - Cifrado en reposo SSE-S3 (`AES256`).
   - Las imágenes solo se visualizan mediante **URLs prefirmadas temporales** generadas en el backend con caducidad de 15 minutos (`PRESIGNED_URL_EXPIRATION=900`).
2. **Validación del `userId` en Servidor**:
   - El cliente nunca decide la ruta del objeto ni el `userId`.
   - La clave se construye en el backend: `usuarios/{userId}/{imageId}-{secure_filename}`.
3. **Manejo de Errores Huérfanos (Rollback)**:
   - Si la subida a S3 tiene éxito pero DynamoDB arroja un error, el backend ejecuta inmediatamente `s3_service.delete_file` para evitar datos huérfanos.
4. **Políticas IAM**:
   - [iam/app-policy.json](iam/app-policy.json): Limita a `s3:PutObject`, `s3:GetObject`, `s3:DeleteObject` sobre `usuarios/*` y `dynamodb:PutItem`, `GetItem`, `Query`, `DeleteItem`.
   - [iam/admin-policy.json](iam/admin-policy.json): Permite `dynamodb:Scan` y administración transversal.

---

## Pruebas Automatizadas

Ejecuta la suite de pruebas con `pytest` (utiliza `moto` para simular S3 y DynamoDB localmente sin costo):

```bash
pytest -v
```

---

## Advertencias de Costos y Buenas Prácticas

- **DynamoDB**: Configurado en modo `PAY_PER_REQUEST` (On-Demand), sin cobros por hora cuando la app está inactiva. Dentro de la capa gratuita de AWS (_Free Tier_).
- **Amazon S3**: Almacenamiento Standard dentro de los 5 GB del Free Tier de AWS.
- **Evitar costos residuales**: Elimina los recursos cuando finalices las pruebas académicas.

---

## Eliminación de Recursos (Clean-up)

Para eliminar todos los recursos y evitar cobros futuros:

### 1. Vaciar el Bucket S3 (Requisito de AWS antes de borrar el stack):

```bash
aws s3 rm s3://<TU_BUCKET_NAME> --recursive
```

### 2. Eliminar el Stack de CloudFormation:

```bash
aws cloudformation delete-stack --stack-name aws-gestion-imagenes-stack
```

### 3. Verificar la eliminación:

```bash
aws cloudformation wait stack-delete-complete --stack-name aws-gestion-imagenes-stack
```

---

## Evidencias para Informe

Consulta el archivo [EVIDENCIAS.md](EVIDENCIAS.md) para la lista completa de capturas de pantalla organizadas que debes incluir en tu memoria o informe de laboratorio.

.\venv\Scripts\Activate.ps1
$env:AWS_PROFILE="aws-gestion-imagenes-local"
python app.py
