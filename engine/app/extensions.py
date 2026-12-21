import redis
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_migrate import Migrate
from flask_socketio import SocketIO
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
migrate = Migrate()
jwt = JWTManager()
cors = CORS()
socketio = SocketIO()


class RedisKlijent:
    """Omotač oko redis klijenta, da bi se u testovima mogao zameniti fakeredis-om."""

    def __init__(self):
        self.klijent = None

    def init_app(self, app):
        self.klijent = redis.Redis.from_url(app.config['REDIS_URL'], decode_responses=True)

    def __getattr__(self, ime):
        if self.klijent is None:
            raise RuntimeError('Redis klijent nije inicijalizovan.')
        return getattr(self.klijent, ime)


redis_klijent = RedisKlijent()
