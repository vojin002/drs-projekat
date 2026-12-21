"""Zahtevi za ulogu autora: podnošenje, pregled i odluka admina."""
import logging

from sqlalchemy import func, select

from app.extensions import db
from app.greske import ApiGreska
from app.mejl import posalji_mejl
from app.models import Korisnik, ZahtevZaUlogu
from app.models.enums import Uloga, ZahtevStatus
from app.socket.obavestenja import obavesti_admine, obavesti_korisnika
from ..sema import ZahtevIzlazSema

log = logging.getLogger(__name__)

POTPIS = '\n\nPozdrav,\nTim platforme za razmenu ribolovnih lokacija'


# ---------- pomoćne ----------

def _zakljucan_korisnik(id_korisnika):
    """Čita korisnika iz baze uz zaključavanje reda (SELECT ... FOR UPDATE) do commita.

    Dva istovremena zahteva istog korisnika ili dve odluke o istom korisniku
    izvršavaju se jedan za drugim, pa provere ispod ne mogu da se preskoče.
    """
    upit = (select(Korisnik).where(Korisnik.id == id_korisnika)
            .with_for_update().execution_options(populate_existing=True))
    return db.session.scalar(upit)


def _zahtev_na_cekanju(id_zahteva):
    upit = (select(ZahtevZaUlogu).where(ZahtevZaUlogu.id == id_zahteva)
            .with_for_update().execution_options(populate_existing=True))
    zahtev = db.session.scalar(upit)
    if zahtev is None:
        raise ApiGreska('Zahtev nije pronađen.', 404)
    if zahtev.zahtev_status != ZahtevStatus.NA_CEKANJU:
        raise ApiGreska(f'Odluka o ovom zahtevu je već doneta ({zahtev.zahtev_status.value}).', 409)
    return zahtev


def _zabelezi_odluku(zahtev, admin, status, razlog=None):
    zahtev.zahtev_status = status
    zahtev.razlog_odbijanja = razlog
    zahtev.id_admina = admin.id
    # Vreme iz baze, kao i datum_slanja (server_default), da oba budu u istoj vremenskoj zoni.
    zahtev.datum_odluke = func.now()


def _obavesti_o_novom(zahtev):
    """Adminima stiže zahtev u istom obliku kao u admin listi."""
    try:
        podaci = u_izlaz([zahtev])[0]
    except Exception:
        log.exception('Obaveštenje o zahtevu %s nije pripremljeno.', zahtev.id)
        return
    obavesti_admine('zahtev:novi', podaci)


def _obavesti_o_odluci(zahtev):
    """Admini skidaju zahtev sa liste na čekanju; korisnik dobija ishod."""
    try:
        status = zahtev.zahtev_status.value
        podaci_korisniku = {'id': zahtev.id, 'status': status, 'razlog_odbijanja': zahtev.razlog_odbijanja}
        id_korisnika = zahtev.id_korisnika
    except Exception:
        log.exception('Obaveštenje o odluci za zahtev %s nije pripremljeno.', zahtev.id)
        return
    obavesti_admine('zahtev:resen', {'id': zahtev.id, 'status': status})
    obavesti_korisnika(id_korisnika, 'zahtev:moj_resen', podaci_korisniku)


def u_izlaz(zahtevi):
    """Zahtevi sa podacima o korisniku i adminu; korisnici se čitaju jednim upitom."""
    zahtevi = list(zahtevi)
    ids = {z.id_korisnika for z in zahtevi} | {z.id_admina for z in zahtevi if z.id_admina}
    korisnici = {}
    if ids:
        korisnici = {k.id: k for k in db.session.scalars(select(Korisnik).where(Korisnik.id.in_(ids)))}
    return ZahtevIzlazSema(many=True).dump([
        {
            'id': z.id,
            'status': z.zahtev_status.value,
            'razlog_odbijanja': z.razlog_odbijanja,
            'datum_slanja': z.datum_slanja,
            'datum_odluke': z.datum_odluke,
            'korisnik': korisnici.get(z.id_korisnika),
            'admin': korisnici.get(z.id_admina),
        }
        for z in zahtevi
    ])


# ---------- korisnik ----------

def podnesi_zahtev(korisnik):
    """JEDINO mesto gde se pravi zahtev za ulogu autora; posle commita obaveštava admine."""
    korisnik = _zakljucan_korisnik(korisnik.id)
    if korisnik.uloga == Uloga.AUTOR:
        raise ApiGreska('Već imate ulogu autora.', 409)
    if korisnik.uloga == Uloga.ADMIN:
        raise ApiGreska('Administrator ne može da traži ulogu autora.', 409)

    upit = select(ZahtevZaUlogu.id).where(
        ZahtevZaUlogu.id_korisnika == korisnik.id,
        ZahtevZaUlogu.zahtev_status == ZahtevStatus.NA_CEKANJU,
    )
    if db.session.scalar(upit) is not None:
        raise ApiGreska('Već imate zahtev na čekanju.', 409)

    zahtev = ZahtevZaUlogu(id_korisnika=korisnik.id, zahtev_status=ZahtevStatus.NA_CEKANJU)
    db.session.add(zahtev)
    db.session.commit()

    _obavesti_o_novom(zahtev)
    return zahtev


def moji_zahtevi(korisnik):
    upit = (select(ZahtevZaUlogu).where(ZahtevZaUlogu.id_korisnika == korisnik.id)
            .order_by(ZahtevZaUlogu.datum_slanja.desc(), ZahtevZaUlogu.id.desc()))
    return u_izlaz(db.session.scalars(upit))


# ---------- admin ----------

def lista_zahteva(status, stranica, po_stranici):
    """Na čekanju: od najstarijeg (redosled obrade). Ostalo: od najnovijeg."""
    upit = select(ZahtevZaUlogu)
    if status == 'svi':
        upit = upit.order_by(ZahtevZaUlogu.datum_slanja.desc(), ZahtevZaUlogu.id.desc())
    else:
        upit = upit.where(ZahtevZaUlogu.zahtev_status == ZahtevStatus(status))
        if status == ZahtevStatus.NA_CEKANJU.value:
            upit = upit.order_by(ZahtevZaUlogu.datum_slanja.asc(), ZahtevZaUlogu.id.asc())
        else:
            upit = upit.order_by(ZahtevZaUlogu.datum_slanja.desc(), ZahtevZaUlogu.id.desc())

    rezultat = db.paginate(upit, page=stranica, per_page=po_stranici, error_out=False)
    return {
        'zahtevi': u_izlaz(rezultat.items),
        'status': status,
        'stranica': stranica,
        'po_stranici': po_stranici,
        'ukupno': rezultat.total,
        'broj_stranica': rezultat.pages,
    }


def odobri_zahtev(id_zahteva, admin):
    zahtev = _zahtev_na_cekanju(id_zahteva)
    korisnik = _zakljucan_korisnik(zahtev.id_korisnika)
    if korisnik.uloga != Uloga.RIBOLOVAC:
        raise ApiGreska(f'Korisnik više nije ribolovac (trenutna uloga: {korisnik.uloga.value}).', 409)

    korisnik.uloga = Uloga.AUTOR
    _zabelezi_odluku(zahtev, admin, ZahtevStatus.ODOBREN)
    db.session.commit()

    # Mejl tek posle commita: ako upis padne, korisnik ne dobija pogrešno obaveštenje.
    posalji_mejl(
        korisnik.email,
        'Zahtev za ulogu autora je odobren',
        f'Zdravo {korisnik.ime},\n\n'
        'vaš zahtev za ulogu autora je odobren. Od sada možete da objavljujete '
        'ribolovne lokacije na platformi.' + POTPIS,
    )
    _obavesti_o_odluci(zahtev)
    return zahtev


def odbij_zahtev(id_zahteva, admin, razlog):
    zahtev = _zahtev_na_cekanju(id_zahteva)
    korisnik = db.session.get(Korisnik, zahtev.id_korisnika)

    _zabelezi_odluku(zahtev, admin, ZahtevStatus.ODBIJEN, razlog)
    db.session.commit()

    posalji_mejl(
        korisnik.email,
        'Zahtev za ulogu autora je odbijen',
        f'Zdravo {korisnik.ime},\n\n'
        'vaš zahtev za ulogu autora je odbijen.\n\n'
        f'Razlog: {razlog}\n\n'
        'Novi zahtev možete da pošaljete kada ispunite navedene uslove.' + POTPIS,
    )
    _obavesti_o_odluci(zahtev)
    return zahtev
