from flask import Flask

from .config import Config
from .extensions import cors, db, jwt, migrate, redis_klijent, socketio
from . import models  # noqa: F401  (registruje modele za migracije)


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    nedostaju = [k for k in config_class.OBAVEZNE if not app.config.get(k)]
    if nedostaju:
        raise ValueError(f"Nedostaju podešavanja u .env: {', '.join(nedostaju)}")

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    redis_klijent.init_app(app)
    cors.init_app(app, resources={r'/api/*': {'origins': [app.config['CLIENT_URL']]}})
    # WebSocket: threading + simple-websocket (radi sa "flask run"); CORS samo za klijenta.
    socketio.init_app(app, async_mode='threading', cors_allowed_origins=[app.config['CLIENT_URL']])

    from .greske import registruj_handlere
    from .auth.services.tokeni import registruj_jwt_callbackove
    from .auth import auth_bp
    from .health import health_bp
    from .lokacije import lokacije_bp
    from .sifarnici import sifarnici_bp
    from .slike import slike_bp
    from .korisnici import korisnici_bp
    from .zahtevi import zahtevi_bp
    from .seed import seed
    from .socket import veza  # noqa: F401  (registruje socket događaje)
    from .mejl.komande import test_mejl

    registruj_handlere(app)
    registruj_jwt_callbackove(jwt)
    app.register_blueprint(auth_bp)
    app.register_blueprint(health_bp)
    app.register_blueprint(lokacije_bp)
    app.register_blueprint(sifarnici_bp)
    app.register_blueprint(slike_bp)
    app.register_blueprint(korisnici_bp)
    app.register_blueprint(zahtevi_bp)
    app.cli.add_command(seed)
    app.cli.add_command(test_mejl)

    return app
