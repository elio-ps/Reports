import flask

from . import admin, auth, views
from .commands import register_commands
from .config import Config
from .extensions import csrf, db, login_manager, migrate


def create_app(test_config=None):
    app = flask.Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)
    login_manager.init_app(app)

    views.register_routes(app)
    auth.register_routes(app)
    admin.register_routes(app)
    register_commands(app)
    return app
