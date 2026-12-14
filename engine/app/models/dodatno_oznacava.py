from sqlalchemy import Integer, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.extensions import db


class DodatnoOznacava(db.Model):
    __tablename__ = 'dodatno_oznacava'

    __table_args__ = (
        db.UniqueConstraint('id_lokacije', 'id_oznake', name='uq_dodatno_oznacava_lokacija_oznaka'),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    id_lokacije: Mapped[int] = mapped_column(Integer, ForeignKey('lokacija.id', ondelete='CASCADE'), nullable=False)
    id_oznake: Mapped[int] = mapped_column(Integer, ForeignKey('oznaka.id', ondelete='RESTRICT'), nullable=False)

    def __repr__(self):
        return f"<DodatnoOznacava(id={self.id}, id_lokacije={self.id_lokacije}, id_oznake={self.id_oznake})>"