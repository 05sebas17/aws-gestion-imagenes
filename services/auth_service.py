from functools import wraps
from flask import session, redirect, url_for, flash, jsonify, request

# Usuarios simulados para entorno académico
ACADEMIC_USERS = {
    'user_maria': {
        'userId': 'usr_maria_101',
        'username': 'user_maria',
        'displayName': 'María Rodríguez',
        'role': 'user',
        'email': 'maria@universidad.edu'
    },
    'user_carlos': {
        'userId': 'usr_carlos_102',
        'username': 'user_carlos',
        'displayName': 'Carlos Mendoza',
        'role': 'user',
        'email': 'carlos@universidad.edu'
    },
    'admin_aws': {
        'userId': 'adm_aws_999',
        'username': 'admin_aws',
        'displayName': 'Administrador AWS',
        'role': 'admin',
        'email': 'admin@universidad.edu'
    }
}

class AuthService:
    """
    Servicio de autenticación y autorización.
    
    NOTA DE ARQUITECTURA:
    En un entorno productivo con Amazon Cognito, este módulo validaría el token JWT (IdToken / AccessToken)
    emitido por el User Pool de Cognito, extrayendo el 'sub' (como userId) y los grupos de Cognito
    (para el rol 'admin').
    """

    @staticmethod
    def login_user(username: str) -> dict | None:
        """Inicia sesión simulada para el usuario académico."""
        user = ACADEMIC_USERS.get(username)
        if user:
            session['user'] = user
            return user
        return None

    @staticmethod
    def logout_user():
        """Cierra la sesión actual."""
        session.pop('user', None)

    @staticmethod
    def get_current_user() -> dict | None:
        """Obtiene el usuario actualmente autenticado en la sesión."""
        return session.get('user')

    @staticmethod
    def is_authenticated() -> bool:
        """Verifica si hay un usuario en sesión."""
        return 'user' in session

    @staticmethod
    def is_admin() -> bool:
        """Verifica si el usuario actual tiene rol administrador."""
        user = AuthService.get_current_user()
        return user is not None and user.get('role') == 'admin'


def login_required(f):
    """Decorador para proteger rutas que requieren autenticación."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not AuthService.is_authenticated():
            if request.is_json or request.path.startswith('/api/'):
                return jsonify({'error': 'No autorizado. Debe iniciar sesión.'}), 401
            flash('Por favor inicia sesión para continuar.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function


def admin_required(f):
    """Decorador para proteger rutas exclusivas de rol administrador."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not AuthService.is_authenticated():
            if request.is_json or request.path.startswith('/api/'):
                return jsonify({'error': 'No autorizado. Debe iniciar sesión.'}), 401
            flash('Por favor inicia sesión para continuar.', 'warning')
            return redirect(url_for('login'))
            
        if not AuthService.is_admin():
            if request.is_json or request.path.startswith('/api/'):
                return jsonify({'error': 'Acceso denegado. Se requieren privilegios de administrador.'}), 403
            flash('Acceso denegado. Se requiere rol de Administrador.', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function
