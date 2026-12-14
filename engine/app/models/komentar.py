from sqlalchemy import Integer, ForeignKey, String, Text, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column
from app.extensions import db
from datetime import datetime
from typing import Optional

class Komentar(db.Model):
    __tablename__ = 'komentar'

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    naslov: Mapped[str] = mapped_column(String(100), nullable=False)
    tekst: Mapped[str] = mapped_column(Text, nullable=False)
    slika_ulova_url: Mapped[Optional[str]] = mapped_column(String(500))
    datum: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    id_korisnika: Mapped[int] = mapped_column(Integer, ForeignKey('korisnik.id', ondelete='CASCADE'), nullable=False)
    id_lokacije: Mapped[int] = mapped_column(Integer, ForeignKey('lokacija.id', ondelete='CASCADE'), nullable=False)

    def __repr__(self):
        return f"<Komentar(id={self.id}, naslov={self.naslov}, datum={self.datum}, id_korisnika={self.id_korisnika}, id_lokacije={self.id_lokacije})>"