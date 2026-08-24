import time
from functools import wraps
from flask import session, redirect, url_for, flash, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash
from config import Config

_FAILED_LOGIN_ATTEMPTS = {}
_MAX_FAILED_ATTEMPTS = 5
_LOCKOUT_DURATION_SECONDS = 120


def _get_user_password_hash(username: str) -> str:
    hashes = {
        'user_luis': Config.USER_LUIS_PASSWORD_HASH,
        'user_leidy': Config.USER_LEIDY_PASSWORD_HASH,
        'user_sebastian': Config.USER_SEBASTIAN_PASSWORD_HASH,
        'admin_aws': Config.ADMIN_AWS_PASSWORD_HASH,
    }
    return hashes.get(username, '')


def get_academic_users() -> dict:
    return {
        'user_luis': {
            'userId': 'usr_luis_101',
            'username': 'user_luis',
            'displayName': 'Luis Suárez',
            'role': 'user',
            'email': 'lsuarez31@unisalle.edu.co'
        },
        'user_leidy': {
            'userId': 'usr_leidy_102',
            'username': 'user_leidy',
            'displayName': 'Leidy Arboleda',
            'role': 'user',
            'email': 'lmunoz24@unisalle.edu.co'
        },
        'user_sebastian': {
            'userId': 'usr_sebastian_103',
            'username': 'user_sebastian',
            'displayName': 'Sebastián Martín',
            'role': 'user',
            'email': 'smartin14@unisalle.edu.co'
        },
        'admin_aws': {
            'userId': 'adm_aws_999',
            'username': 'admin_aws',
            'displayName': 'Administrador AWS',
            'role': 'admin',
            'email': 'sebasmartin.17@hotmail.com'
        }
    }


ACADEMIC_USERS = get_academic_users()


class AuthService:
    @staticmethod
    def is_rate_limited(identifier: str) -> bool:
        now = time.time()
        record = _FAILED_LOGIN_ATTEMPTS.get(identifier)
        if not record:
            return False
        if record['lockout_until'] > now:
            return True
        if record['lockout_until'] <= now and record['count'] >= _MAX_FAILED_ATTEMPTS:
            _FAILED_LOGIN_ATTEMPTS.pop(identifier, None)
            return False
        return False

    @staticmethod
    def _record_failed_attempt(identifier: str):
        now = time.time()
        record = _FAILED_LOGIN_ATTEMPTS.get(identifier, {'count': 0, 'lockout_until': 0})
        record['count'] += 1
        if record['count'] >= _MAX_FAILED_ATTEMPTS:
            record['lockout_until'] = now + _LOCKOUT_DURATION_SECONDS
        _FAILED_LOGIN_ATTEMPTS[identifier] = record

    @staticmethod
    def _reset_failed_attempts(identifier: str):
        _FAILED_LOGIN_ATTEMPTS.pop(identifier, None)

    @staticmethod
    def authenticate_user(username: str, password: str) -> tuple[bool, dict | None, str]:
        if not username or not password:
            return False, None, 'Usuario o contraseña incorrectos'

        rate_key = username.strip().lower()
        if AuthService.is_rate_limited(rate_key):
            return False, None, 'Demasiados intentos fallidos. Por favor, intenta de nuevo en unos minutos.'

        users = get_academic_users()
        user_info = users.get(username)
        pwd_hash = _get_user_password_hash(username)

        is_valid = False
        if user_info and pwd_hash:
            is_valid = check_password_hash(pwd_hash, password)

        if not is_valid:
            AuthService._record_failed_attempt(rate_key)
            return False, None, 'Usuario o contraseña incorrectos'

        AuthService._reset_failed_attempts(rate_key)

        session.clear()

        session_user = {
            'userId': user_info['userId'],
            'username': user_info['username'],
            'displayName': user_info['displayName'],
            'role': user_info['role'],
            'email': user_info['email']
        }
        session['user'] = session_user

        return True, session_user, ''

    @staticmethod
    def login_user(username: str) -> dict | None:
        users = get_academic_users()
        user_info = users.get(username)
        if user_info:
            session.clear()
            session_user = {
                'userId': user_info['userId'],
                'username': user_info['username'],
                'displayName': user_info['displayName'],
                'role': user_info['role'],
                'email': user_info['email']
            }
            session['user'] = session_user
            return session_user
        return None

    @staticmethod
    def logout_user():
        session.clear()

    @staticmethod
    def get_current_user() -> dict | None:
        return session.get('user')

    @staticmethod
    def is_authenticated() -> bool:
        return 'user' in session

    @staticmethod
    def is_admin() -> bool:
        user = AuthService.get_current_user()
        return user is not None and user.get('role') == 'admin'


def login_required(f):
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


