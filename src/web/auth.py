import json
import os
import secrets

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash


class User(UserMixin):
    def __init__(self, username):
        self.username = username
        self.id = username


class AuthManager:
    """Stores users and password hashes in a JSON file."""

    def __init__(self, config_path):
        self.config_path = config_path
        if not os.path.exists(config_path):
            password = os.environ.get('ADMIN_PASSWORD')
            if not password:
                password = secrets.token_urlsafe(12)
                print(f'Created user "admin" with password: {password}', flush=True)
            self._save_users({'admin': generate_password_hash(password)})

    def _load_users(self):
        with open(self.config_path) as f:
            return json.load(f)

    def _save_users(self, users):
        os.makedirs(os.path.dirname(os.path.abspath(self.config_path)), exist_ok=True)
        temporary = f'{self.config_path}.tmp'
        with open(os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'w') as f:
            json.dump(users, f)
        os.replace(temporary, self.config_path)

    def get_user(self, username):
        return User(username) if username in self._load_users() else None

    def validate_user(self, username, password):
        stored_hash = self._load_users().get(username)
        if stored_hash and check_password_hash(stored_hash, password or ''):
            return User(username)
        return None

    def change_password(self, username, new_password):
        users = self._load_users()
        if username not in users:
            return False
        users[username] = generate_password_hash(new_password)
        self._save_users(users)
        return True
