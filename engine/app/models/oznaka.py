from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column
from app.extensions import db

class Oznaka(db.Model):
    __tablename__ = "oznaka"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vrsta: Mapped[str] = mapped_column(String(45), nullable=False, unique=True)

    def __repr__(self):
        return f"<Oznaka(id={self.id}, vrsta={self.vrsta})>"