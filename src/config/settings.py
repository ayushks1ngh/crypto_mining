import os
import secrets
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]


def load_config():
    """Load configuration from the environment (and an optional .env file)."""
    load_dotenv(ROOT / '.env')
    env = os.environ.get
    return {
        # Without SECRET_KEY a random key is used, so logins end on restart.
        'SECRET_KEY': env('SECRET_KEY') or secrets.token_hex(32),
        'HOST': env('HOST', '0.0.0.0'),
        'PORT': int(env('PORT', '5000')),
        'USERS_FILE': env('USERS_FILE', str(ROOT / 'config' / 'users.json')),
        'MINER_PATH': env('MINER_PATH', ''),
        'DEFAULT_MINING_POOL': env('DEFAULT_MINING_POOL', 'stratum+tcp://pool.systm.org:22550'),
        'DEFAULT_WALLET': env('DEFAULT_WALLET', ''),
        'DEFAULT_THREADS': int(env('DEFAULT_THREADS', '2')),
        'TEMPERATURE_WARNING': int(env('TEMPERATURE_WARNING', '70')),
        'SESSION_COOKIE_SECURE': True,
        'SESSION_COOKIE_HTTPONLY': True,
        'SESSION_COOKIE_SAMESITE': 'Strict',
        'PERMANENT_SESSION_LIFETIME': timedelta(hours=24),
    }
