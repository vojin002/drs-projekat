from sqlalchemy import ForeignKey, Integer, String, DateTime, Text, func, Enum as SAEnum, Numeric
from sqlalchemy.orm import Mapped, mapped_column
from app.extensions import db
from app.models.enums import TipVode, PreporucenaSezona, DobaDana, TezinaRibolova
from datetime import datetime
from typing import Optional
from decimal import Decimal

class Lokacija(db.Model):
    __tablename__ = 'lokacija'

    __table_args__ = (
        db.CheckConstraint('geo_sirina >= -90 AND geo_sirina <= 90', name='ck_lokacija_geo_sirina'),
        db.CheckConstraint('geo_duzina >= -180 AND geo_duzina <= 180', name='ck_lokacija_geo_duzina'),
        db.CheckConstraint('broj_ribolovaca > 0', name='ck_lokacija_broj_ribolovaca'),
        db.CheckConstraint('preporuceno_trajanje_izleta_u_satima > 0', name='ck_lokacija_trajanje_izleta')
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    naziv: Mapped[str] = mapped_column(String(100), nullable=False)
    geo_sirina: Mapped[Decimal] = mapped_column(Numeric(8, 6), nullable=False)
    geo_duzina: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    tip_vode: Mapped[TipVode] = mapped_column(
        SAEnum(
            TipVode,
            name='tip_vode_enum',
            values_callable=lambda klasa: [e.value for e in klasa]
        ),
        nullable=False
    )
    preporucena_sezona: Mapped[PreporucenaSezona] = mapped_column(
        SAEnum(
            PreporucenaSezona,
            name='preporucena_sezona_enum',
            values_callable=lambda klasa: [e.value for e in klasa]
        ),
        nullable=False
    )
    doba_dana: Mapped[DobaDana] = mapped_column(
        SAEnum(
            DobaDana,
            name='doba_dana_enum',
            values_callable=lambda klasa: [e.value for e in klasa]
        ),
        nullable=False
    )
    oprema_i_mamci: Mapped[str] = mapped_column(Text, nullable=False)
    koraci_tehnika: Mapped[Optional[str]] = mapped_column(Text)
    slika_lokacije_url: Mapped[Optional[str]] = mapped_column(String(500))
    tezina_ribolova: Mapped[TezinaRibolova] = mapped_column(
        SAEnum(
            TezinaRibolova,
            name='tezina_ribolova_enum',
            values_callable=lambda klasa: [e.value for e in klasa]
        ),
        nullable=False
    )
    broj_ribolovaca: Mapped[int] = mapped_column(Integer, nullable=False)
    datum_objavljivanja: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    preporuceno_trajanje_izleta_u_satima: Mapped[int] = mapped_column(Integer, nullable=False)
    id_korisnika_objave: Mapped[int] = mapped_column(Integer, ForeignKey('korisnik.id', ondelete='CASCADE'), nullable=False)

    def __repr__(self):
        return f"<Lokacija(id={self.id}, naziv={self.naziv})>"