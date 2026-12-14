from sqlalchemy import Integer, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.extensions import db


class PripadaLokaciji(db.Model):
    __tablename__ = 'pripada_lokaciji'

    __table_args__ = (
        db.UniqueConstraint('id_ribe', 'id_lokacije', name='uq_pripada_lokaciji_riba_lokacija'),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    id_ribe: Mapped[int] = mapped_column(Integer, ForeignKey('riba.id', ondelete='RESTRICT'), nullable=False)
    id_lokacije: Mapped[int] = mapped_column(Integer, ForeignKey('lokacija.id', ondelete='CASCADE'), nullable=False)

    def __repr__(self):
        return f"<PripadaLokaciji(id={self.id}, id_ribe={self.id_ribe}, id_lokacije={self.id_lokacije})>"