from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column
from app.extensions import db


class Riba(db.Model):
    __tablename__ = 'riba'

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vrsta: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)

    def __repr__(self):
        return f"<Riba(id={self.id}, vrsta={self.vrsta})>"