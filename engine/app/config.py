import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def _bool(ime, podrazumevano=False):
    vrednost = os.environ.get(ime)
    if vrednost is None or vrednost.strip() == '':
        return podrazumevano
    return vrednost.strip().lower() in ('1', 'true', 'yes', 'da')


def _int(ime, podrazumevano):
    try:
        return int(os.environ.get(ime) or podrazumevano)
    except ValueError:
        return podrazumevano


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

    # Mejl (SMTP, npr. Gmail). Nije obavezno za pokretanje: bez podešavanja mejl se samo ne šalje.
    MAIL_SERVER = os.environ.get('MAIL_SERVER')
    MAIL_PORT = _int('MAIL_PORT', 587)
    MAIL_USE_TLS = _bool('MAIL_USE_TLS', True)
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER') or os.environ.get('MAIL_USERNAME')
    # True: posalji_mejl ništa ne šalje i ne pokreće proces (testovi).
    MAIL_SUPPRESS_SEND = False

    # Ove promenljive moraju postojati u .env, inače aplikacija ne kreće.
    OBAVEZNE = ('SQLALCHEMY_DATABASE_URI', 'REDIS_URL', 'JWT_SECRET_KEY', 'CLIENT_URL')


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = os.environ.get('TEST_DATABASE_URL')
    # U testovima se Redis zamenjuje fakeredis-om, pa pravi URL nije potreban.
    REDIS_URL = os.environ.get('REDIS_URL') or 'redis://localhost:6379/15'
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY') or 'test-tajni-kljuc-koji-ima-bar-32-znaka'
    CLIENT_URL = os.environ.get('CLIENT_URL') or 'http://localhost:5173'

    # Testovi nikad ne šalju pravi mejl: slanje je isključeno, a pravi SMTP podaci iz .env se ne koriste.
    MAIL_SUPPRESS_SEND = True
    MAIL_SERVER = 'smtp.test.invalid'
    MAIL_PORT = 587
    MAIL_USE_TLS = False
    MAIL_USERNAME = None
    MAIL_PASSWORD = None
    MAIL_DEFAULT_SENDER = 'platforma@test.invalid'
