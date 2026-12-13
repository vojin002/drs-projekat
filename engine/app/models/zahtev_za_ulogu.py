from sqlalchemy import ForeignKey, Integer, DateTime, Text, func, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column
from app.extensions import db
from app.models.enums import ZahtevStatus
from datetime import datetime
from typing import Optional

class ZahtevZaUlogu(db.Model):
    __tablename__ = 'zahtev_za_ulogu'

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    zahtev_status: Mapped[ZahtevStatus] = mapped_column(
        SAEnum(
            ZahtevStatus,
            name='zahtev_status_enum',
            values_callable=lambda klasa: [e.value for e in klasa]
        ), 
        nullable=False,
        server_default=ZahtevStatus.NA_CEKANJU.value,
    )
    razlog_odbijanja: Mapped[Optional[str]] = mapped_column(Text)
    datum_slanja: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    id_korisnika: Mapped[int] = mapped_column(Integer, ForeignKey('korisnik.id', ondelete='CASCADE'), nullable=False)
    id_admina: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey('korisnik.id', ondelete='SET NULL'))
    datum_odluke: Mapped[Optional[datetime]] = mapped_column(DateTime)

    def __repr__(self):
        return f"<ZahtevZaUlogu(id={self.id}, zahtev_status={self.zahtev_status}, datum_slanja={self.datum_slanja}, id_korisnika={self.id_korisnika})>"