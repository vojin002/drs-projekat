from sqlalchemy import Integer, ForeignKey, String, DateTime, Numeric
from sqlalchemy.orm import Mapped, mapped_column
from app.extensions import db
from datetime import datetime
from typing import Optional
from decimal import Decimal

class DnevnikUlova(db.Model):
    __tablename__ = 'dnevnik_ulova'

    __table_args__ = (
        db.CheckConstraint('tezina > 0', name='ck_dnevnik_ulova_tezina'),
        db.CheckConstraint('duzina > 0', name='ck_dnevnik_ulova_duzina')
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tezina: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    duzina: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    datum_ulova: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    slika_ulova_url: Mapped[Optional[str]] = mapped_column(String(500))
    id_ribe: Mapped[int] = mapped_column(Integer, ForeignKey('riba.id', ondelete='RESTRICT'), nullable=False)
    id_korisnika: Mapped[int] = mapped_column(Integer, ForeignKey('korisnik.id', ondelete='CASCADE'), nullable=False)
    id_lokacije: Mapped[int] = mapped_column(Integer, ForeignKey('lokacija.id', ondelete='CASCADE'), nullable=False)

    def __repr__(self):
        return f"<DnevnikUlova(id={self.id}, tezina={self.tezina}, duzina={self.duzina}, datum_ulova={self.datum_ulova}, id_ribe={self.id_ribe}, id_korisnika={self.id_korisnika}, id_lokacije={self.id_lokacije})>"