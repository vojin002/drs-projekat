from sqlalchemy import Integer, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.extensions import db

class Pracenje(db.Model):
    __tablename__ = 'pracenje'

    __table_args__ = (
        db.UniqueConstraint('id_korisnika', 'id_lokacije', name='uq_pracenje_korisnik_lokacija'),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    id_korisnika: Mapped[int] = mapped_column(Integer, ForeignKey('korisnik.id', ondelete='CASCADE'), nullable=False)
    id_lokacije: Mapped[int] = mapped_column(Integer, ForeignKey('lokacija.id', ondelete='CASCADE'), nullable=False)

    def __repr__(self):
        return f"<Pracenje(id={self.id}, id_korisnika={self.id_korisnika}, id_lokacije={self.id_lokacije})>"