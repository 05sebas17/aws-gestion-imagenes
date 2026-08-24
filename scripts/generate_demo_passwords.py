import secrets
import string
from werkzeug.security import generate_password_hash

def generate_secure_password(length: int = 16) -> str:
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    password = [
        secrets.choice(string.ascii_lowercase),
        secrets.choice(string.ascii_uppercase),
        secrets.choice(string.digits),
        secrets.choice("!@#$%^&*")
    ]
    password += [secrets.choice(alphabet) for _ in range(length - 4)]
    secrets.SystemRandom().shuffle(password)
    return "".join(password)

def main():
    print("=" * 70)
    print("  La Salle Cloud - Generador de Contraseñas de Demostración Local")
    print("=" * 70)
    print("\nGenerando contraseñas aleatorias y hashes seguros con Werkzeug...\n")

    user_definitions = [
        {"name": "Luis Suárez", "username": "user_luis", "env_var": "USER_LUIS_PASSWORD_HASH"},
        {"name": "Leidy Arboleda", "username": "user_leidy", "env_var": "USER_LEIDY_PASSWORD_HASH"},
        {"name": "Sebastián Martín", "username": "user_sebastian", "env_var": "USER_SEBASTIAN_PASSWORD_HASH"},
        {"name": "Administrador AWS", "username": "admin_aws", "env_var": "ADMIN_AWS_PASSWORD_HASH"},
    ]

    plain_passwords = {}
    env_lines = []

    for u in user_definitions:
        pwd = generate_secure_password()
        pwd_hash = generate_password_hash(pwd)
        plain_passwords[u['username']] = (u['name'], pwd)
        env_lines.append(f"{u['env_var']}={pwd_hash}")

    print("----------------------------------------------------------------------")
    print("  CONTRASEÑAS TEMPORALES GENERADAS (¡Guárdalas localmente!):")
    print("----------------------------------------------------------------------")
    for username, (name, pwd) in plain_passwords.items():
        print(f"  - Usuario: {name:<20} | Username: {username:<15} | Contraseña: {pwd}")
    
    print("\n----------------------------------------------------------------------")
    print("  LÍNEAS DE HASH PARA COPIAR A TU ARCHIVO .env LOCAL:")
    print("----------------------------------------------------------------------")
    for line in env_lines:
        print(line)
    print("----------------------------------------------------------------------")

    print("\n[ADVERTENCIA DE SEGURIDAD]")
    print("  - Copia las líneas anteriores a tu archivo .env local.")
    print("  - NUNCA compartas ni subas estas contraseñas ni el archivo .env a GitHub.")
    print("  - El archivo .env está excluido por .gitignore para proteger tus secretos.\n")

if __name__ == '__main__':
    main()
