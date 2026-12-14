from sqlalchemy import Integer, String, DateTime, Date, func, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column
from app.extensions import db
from app.models.enums import Uloga, Pol
from datetime import datetime, date
from typing import Optional


class Korisnik(db.Model):
    __tablename__ = 'korisnik'

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uloga: Mapped[Uloga] = mapped_column(
        SAEnum(
            Uloga,
            name='uloga_enum',
            values_callable=lambda klasa: [e.value for e in klasa]
        ), 
        nullable=False,
        server_default=Uloga.RIBOLOVAC.value,
    )
    ime: Mapped[str] = mapped_column(String(45), nullable=False)
    prezime: Mapped[str] = mapped_column(String(45), nullable=False)
    email: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    datum_rodjenja: Mapped[date] = mapped_column(Date, nullable=False)
    lozinka: Mapped[str] = mapped_column(String(500), nullable=False)
    pol: Mapped[Pol] = mapped_column(
        SAEnum(
            Pol,
            name='pol_enum',
            values_callable=lambda klasa: [e.value for e in klasa]
        ), 
        nullable=False
    )
    drzava: Mapped[str] = mapped_column(String(45), nullable=False)
    ulica: Mapped[str] = mapped_column(String(100), nullable=False)
    broj: Mapped[str] = mapped_column(String(20), nullable=False)
    profilna_slika_url: Mapped[Optional[str]] = mapped_column(String(500))
    datum_pridruzivanja: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())

    def __repr__(self):
        return f"<Korisnik(id={self.id}, ime={self.ime}, prezime={self.prezime}, email={self.email})>"


