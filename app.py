import os
import logging
import mimetypes
from flask import (
    Flask, render_template, request, redirect,
    url_for, flash, jsonify, abort
)
from config import Config
from services.s3_service import S3Service
from services.dynamodb_service import DynamoDBService
from services.auth_service import (
    AuthService, login_required, admin_required, ACADEMIC_USERS
)

# Configurar logging seguro
logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] [%(levelname)s] in %(module)s: %(message)s'
)
logger = logging.getLogger('aws_gestion_imagenes')

app = Flask(__name__)
app.config.from_object(Config)

# Inicializar servicios AWS
s3_service = S3Service()
dynamodb_service = DynamoDBService()


def is_allowed_file(filename: str, content_type: str) -> bool:
    """Valida la extensión y tipo MIME del archivo."""
    if not filename or '.' not in filename:
        return False
    ext = filename.rsplit('.', 1)[1].lower()
    if ext not in Config.ALLOWED_EXTENSIONS:
        return False
    
    # Determinar tipo MIME si el navegador envía genérico
    guessed_type, _ = mimetypes.guess_type(filename)
    mime = content_type or guessed_type or ''
    return mime in Config.ALLOWED_MIME_TYPES or ext in Config.ALLOWED_EXTENSIONS


@app.context_processor
def inject_globals():
    """Inyecta variables globales en las plantillas Jinja."""
    return {
        'current_user': AuthService.get_current_user(),
        'is_admin': AuthService.is_admin(),
        'max_file_size_mb': Config.MAX_FILE_SIZE_MB,
        'academic_users': ACADEMIC_USERS
    }


@app.route('/')
def index():
    """Página principal o galería del usuario autenticado."""
    user = AuthService.get_current_user()
    if not user:
        return redirect(url_for('login'))
    
    images = []
    aws_configured = len(Config.validate_aws_config()) == 0
    aws_error = None

    if aws_configured:
        try:
            images = dynamodb_service.get_images_by_user(user['userId'])
        except Exception as e:
            logger.error("Error al consultar DynamoDB para usuario %s: %s", user['userId'], str(e))
            aws_error = "No se pudieron cargar las imágenes desde DynamoDB. Verifica los permisos IAM o la conexión a AWS."
    
    return render_template(
        'index.html',
        images=images,
        aws_configured=aws_configured,
        aws_error=aws_error
    )


@app.route('/login', methods=['GET', 'POST'])
def login():
    """Selector de usuario académico para simulación de autenticación."""
    if request.method == 'POST':
        username = request.form.get('username')
        user = AuthService.login_user(username)
        if user:
            flash(f'Sesión iniciada como {user["displayName"]} ({user["role"].upper()}).', 'success')
            return redirect(url_for('index'))
        flash('Usuario no válido.', 'danger')
    return render_template('login.html')


@app.route('/logout')
def logout():
    """Cierra la sesión del usuario."""
    AuthService.logout_user()
    flash('Has cerrado sesión correctamente.', 'info')
    return redirect(url_for('login'))


@app.route('/upload', methods=['POST'])
@login_required
def upload_image():
    """
    Ruta para cargar una imagen de perfil.
    Aplica:
    1. Validación de tamaño y tipo de archivo.
    2. Identificador único y nombre seguro.
    3. Almacenamiento en S3 (SSE-S3).
    4. Registro de metadatos en DynamoDB.
    5. Rollback en S3 si falla DynamoDB.
    """
    user = AuthService.get_current_user()
    user_id = user['userId']  # userId validado desde la sesión en el servidor

    if 'image' not in request.files:
        flash('No se seleccionó ningún archivo de imagen.', 'danger')
        return redirect(url_for('index'))

    file = request.files['image']
    if not file or file.filename == '':
        flash('Nombre de archivo vacío.', 'danger')
        return redirect(url_for('index'))

    # Validar extensión y MIME
    if not is_allowed_file(file.filename, file.content_type):
        flash(f'Formato no permitido. Solo se aceptan: {", ".join(Config.ALLOWED_EXTENSIONS).upper()}', 'danger')
        return redirect(url_for('index'))

    # Validar tamaño del archivo
    file.seek(0, os.SEEK_END)
    file_size = file.tell()
    file.seek(0)

    if file_size > Config.MAX_CONTENT_LENGTH:
        flash(f'El archivo excede el tamaño máximo permitido de {Config.MAX_FILE_SIZE_MB} MB.', 'danger')
        return redirect(url_for('index'))

    if file_size == 0:
        flash('El archivo seleccionado está vacío.', 'danger')
        return redirect(url_for('index'))

    # Generar identificador único y clave S3
    image_id, s3_key, safe_filename = s3_service.generate_s3_key(user_id, file.filename)
    content_type = file.content_type or 'image/png'

    # Paso 1: Subida a Amazon S3
    try:
        s3_service.upload_file(file, s3_key, content_type)
        logger.info("Imagen subida a S3 exitosamente: %s", s3_key)
    except Exception as e:
        logger.error("Fallo al subir a S3: %s", str(e))
        flash('Error al almacenar la imagen en Amazon S3. Verifica credenciales y permisos IAM.', 'danger')
        return redirect(url_for('index'))

    # Paso 2: Registro en Amazon DynamoDB con Rollback de S3 en caso de error
    try:
        dynamodb_service.save_image_metadata(
            user_id=user_id,
            image_id=image_id,
            file_name=safe_filename,
            file_size=file_size,
            content_type=content_type,
            s3_key=s3_key
        )
        logger.info("Metadatos registrados en DynamoDB para imagen %s", image_id)
        flash('¡Imagen cargada y registrada exitosamente en AWS!', 'success')
    except Exception as e:
        logger.error("Error al registrar en DynamoDB. Iniciando ROLLBACK en S3. Detalle: %s", str(e))
        # ROLLBACK: Eliminar el objeto de S3 para evitar datos huérfanos
        try:
            s3_service.delete_file(s3_key)
            logger.info("Rollback exitoso: Objeto S3 eliminado (%s).", s3_key)
        except Exception as rb_err:
            logger.critical("Error crítico en Rollback S3 para %s: %s", s3_key, str(rb_err))
        
        flash('Error al registrar metadatos en DynamoDB. Se ejecutó rollback y se eliminó la imagen de S3.', 'danger')

    return redirect(url_for('index'))


@app.route('/image/<image_id>/view')
@login_required
def view_image(image_id: str):
    """Genera URL prefirmada temporal para visualizar la imagen."""
    user = AuthService.get_current_user()
    user_id = user['userId']

    # Si es admin, puede consultar metadatos de cualquier usuario; si no, solo los propios
    metadata = None
    if AuthService.is_admin():
        # En modo admin buscamos primero con el user_id solicitado si viene por query param, o escaneando
        target_user = request.args.get('userId', user_id)
        metadata = dynamodb_service.get_image_metadata(target_user, image_id)
    else:
        metadata = dynamodb_service.get_image_metadata(user_id, image_id)

    if not metadata:
        flash('Imagen no encontrada o no tienes permisos para verla.', 'warning')
        return redirect(url_for('index'))

    try:
        presigned_url = s3_service.generate_presigned_url(metadata['s3Key'], download=False)
        return redirect(presigned_url)
    except Exception as e:
        logger.error("Error al generar URL prefirmada: %s", str(e))
        flash('No se pudo generar la URL de visualización segura.', 'danger')
        return redirect(url_for('index'))


@app.route('/image/<image_id>/download')
@login_required
def download_image(image_id: str):
    """Genera URL prefirmada temporal configurada para forzar la descarga."""
    user = AuthService.get_current_user()
    user_id = user['userId']

    target_user = request.args.get('userId', user_id) if AuthService.is_admin() else user_id
    metadata = dynamodb_service.get_image_metadata(target_user, image_id)

    if not metadata:
        flash('Imagen no encontrada o acceso no autorizado.', 'warning')
        return redirect(url_for('index'))

    try:
        presigned_url = s3_service.generate_presigned_url(
            metadata['s3Key'],
            download=True,
            original_filename=metadata.get('fileName', 'imagen.png')
        )
        return redirect(presigned_url)
    except Exception as e:
        logger.error("Error al generar URL de descarga: %s", str(e))
        flash('No se pudo generar la URL de descarga segura.', 'danger')
        return redirect(url_for('index'))


@app.route('/image/<image_id>/delete', methods=['POST'])
@login_required
def delete_image(image_id: str):
    """Elimina la imagen de S3 y sus metadatos en DynamoDB."""
    user = AuthService.get_current_user()
    user_id = user['userId']

    target_user = request.form.get('userId', user_id) if AuthService.is_admin() else user_id
    metadata = dynamodb_service.get_image_metadata(target_user, image_id)

    if not metadata:
        flash('La imagen a eliminar no existe o no tienes permisos.', 'warning')
        return redirect(url_for('index'))

    # Eliminar de S3
    try:
        s3_service.delete_file(metadata['s3Key'])
    except Exception as e:
        logger.error("Error al eliminar objeto de S3 (%s): %s", metadata['s3Key'], str(e))

    # Eliminar de DynamoDB
    try:
        dynamodb_service.delete_image_metadata(target_user, image_id)
        flash('Imagen eliminada correctamente de S3 y DynamoDB.', 'success')
    except Exception as e:
        logger.error("Error al eliminar metadatos en DynamoDB: %s", str(e))
        flash('Error al eliminar el registro en DynamoDB.', 'danger')

    if AuthService.is_admin() and request.referrer and 'admin' in request.referrer:
        return redirect(url_for('admin_panel'))
    return redirect(url_for('index'))


@app.route('/admin')
@admin_required
def admin_panel():
    """Panel de administración para consultar todas las imágenes del sistema."""
    images = []
    aws_error = None
    try:
        images = dynamodb_service.get_all_images_admin()
    except Exception as e:
        logger.error("Error en panel admin al escanear DynamoDB: %s", str(e))
        aws_error = "Error al consultar la totalidad de imágenes en DynamoDB."

    return render_template('admin.html', images=images, aws_error=aws_error)


@app.route('/api/images')
@login_required
def api_list_images():
    """API endpoint para listar imágenes del usuario autenticado en formato JSON."""
    user = AuthService.get_current_user()
    try:
        images = dynamodb_service.get_images_by_user(user['userId'])
        # Generar URLs prefirmadas para cada imagen
        for img in images:
            img['viewUrl'] = s3_service.generate_presigned_url(img['s3Key'])
        return jsonify({'userId': user['userId'], 'count': len(images), 'images': images})
    except Exception as e:
        logger.error("Error en API list_images: %s", str(e))
        return jsonify({'error': 'Error al consultar imágenes en AWS.'}), 500


@app.route('/health')
def health():
    """Ruta pública de health check para AWS App Runner."""
    return jsonify({'status': 'healthy'}), 200


@app.errorhandler(413)
def request_entity_too_large(error):
    flash(f'El archivo seleccionado supera el límite máximo de {Config.MAX_FILE_SIZE_MB} MB.', 'danger')
    return redirect(url_for('index'))


if __name__ == '__main__':
    port = int(os.getenv('PORT', 5000))
    debug_mode = os.getenv('FLASK_DEBUG', 'False').lower() in ('true', '1')
    app.run(host='0.0.0.0', port=port, debug=debug_mode)
