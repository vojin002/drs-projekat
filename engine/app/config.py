import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL')
    if not SQLALCHEMY_DATABASE_URI:
        raise ValueError("Nema url baze podataka, napravi env fajl.")
    SQLALCHEMY_TRACK_MODIFICATIONS = False