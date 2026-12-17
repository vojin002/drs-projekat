import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


class Config:
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL')
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    REDIS_URL = os.environ.get('REDIS_URL')

    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY')
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=1)

    CLIENT_URL = os.environ.get('CLIENT_URL')

    # Slike: folder na disku i gornja granica za ceo zahtev (slika sme 5 MB, ostatak je za multipart).
    UPLOAD_FOLDER = os.environ.get('UPLOAD_FOLDER') or str(Path(__file__).resolve().parent.parent / 'uploads')
    MAX_CONTENT_LENGTH = 6 * 1024 * 1024

    # Ove promenljive moraju postojati u .env, inače aplikacija ne kreće.
    OBAVEZNE = ('SQLALCHEMY_DATABASE_URI', 'REDIS_URL', 'JWT_SECRET_KEY', 'CLIENT_URL')


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = os.environ.get('TEST_DATABASE_URL')
    # U testovima se Redis zamenjuje fakeredis-om, pa pravi URL nije potreban.
    REDIS_URL = os.environ.get('REDIS_URL') or 'redis://localhost:6379/15'
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY') or 'test-tajni-kljuc-koji-ima-bar-32-znaka'
    CLIENT_URL = os.environ.get('CLIENT_URL') or 'http://localhost:5173'
