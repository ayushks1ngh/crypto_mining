import os

from flask import Flask
from flask_login import LoginManager

from config.settings import load_config
from mining.miner import MiningManager
from monitoring.system_monitor import SystemMonitor
from web.auth import AuthManager
from web.routes import web_bp


def create_app(overrides=None):
    app = Flask(
        __name__,
        template_folder=os.path.join(os.path.dirname(__file__), 'web', 'templates'),
    )
    app.config.update(load_config())
    app.config.update(overrides or {})

    auth = AuthManager(app.config['USERS_FILE'])
    app.extensions['auth'] = auth
    app.extensions['miner'] = MiningManager(
        default_pool=app.config['DEFAULT_MINING_POOL'],
        default_threads=app.config['DEFAULT_THREADS'],
        miner_path=app.config['MINER_PATH'],
    )
    app.extensions['monitor'] = SystemMonitor()

    login_manager = LoginManager()
    login_manager.login_view = 'web.login'
    login_manager.user_loader(auth.get_user)
    login_manager.init_app(app)

    app.register_blueprint(web_bp)
    return app


if __name__ == '__main__':
    app = create_app()
    app.run(host=app.config['HOST'], port=app.config['PORT'], ssl_context='adhoc')
