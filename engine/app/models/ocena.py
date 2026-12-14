from sqlalchemy import Integer, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.extensions import db

class Ocena(db.Model):
    __tablename__ = 'ocena'

    __table_args__ = (
        db.UniqueConstraint('id_korisnika', 'id_lokacije', name='uq_ocena_korisnik_lokacija'),
        db.CheckConstraint('vrednost >= 1 AND vrednost <= 5', name='ck_ocena_vrednost'),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vrednost: Mapped[int] = mapped_column(Integer, nullable=False)
    id_korisnika: Mapped[int] = mapped_column(Integer, ForeignKey('korisnik.id', ondelete='CASCADE'), nullable=False)
    id_lokacije: Mapped[int] = mapped_column(Integer, ForeignKey('lokacija.id', ondelete='CASCADE'), nullable=False)

    def __repr__(self):
        return f"<Ocena(id={self.id}, vrednost={self.vrednost}, id_korisnika={self.id_korisnika}, id_lokacije={self.id_lokacije})>"