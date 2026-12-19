"""Testovi za slanje mejlova. Pravi mejl se nikad ne šalje: koristi se lažni
SMTP (u memoriji ili lokalni server na 127.0.0.1), a TestConfig isključuje slanje."""
import logging
import os
import queue
import smtplib
import socket
import threading
import time

import pytest

from app.config import TestConfig
from app.mejl import radnik, servis
from app.mejl.servis import posalji_mejl, zaustavi_radnika
from tests.lazni_smtp import LazniSmtp

PODESAVANJA = {
    'MAIL_SERVER': 'smtp.primer.rs',
    'MAIL_PORT': 587,
    'MAIL_USE_TLS': True,
    'MAIL_USERNAME': 'platforma@primer.rs',
    'MAIL_PASSWORD': 'tajna-app-lozinka',
    'MAIL_DEFAULT_SENDER': 'platforma@primer.rs',
}
PORUKA = {'primalac': 'autor@primer.rs', 'naslov': 'Novi komentar', 'tekst': 'Pera je ostavio komentar.'}


@pytest.fixture(autouse=True)
def logovanje_ukljuceno(monkeypatch):
    # Alembic-ov fileConfig (migracije u session fixture-u) gasi postojeće loggere; caplog ih treba.
    for ime in ('app.mejl.radnik', 'app.mejl.servis'):
        monkeypatch.setattr(logging.getLogger(ime), 'disabled', False)


@pytest.fixture(autouse=True)
def cist_radnik():
    zaustavi_radnika()
    yield
    zaustavi_radnika(timeout=30)


@pytest.fixture
def mejl_ukljucen(app, monkeypatch):
    """Uključuje slanje sa datim SMTP podešavanjima (bez pravih podataka iz .env)."""
    def _ukljuci(**podesavanja):
        vrednosti = {**PODESAVANJA, **podesavanja}
        monkeypatch.setitem(app.config, 'MAIL_SUPPRESS_SEND', False)
        for kljuc, vrednost in vrednosti.items():
            monkeypatch.setitem(app.config, kljuc, vrednost)
        return vrednosti
    return _ukljuci


# ---------- lažni proces (provera da je proces pokrenut sa pravim podacima) ----------

class LazniProces:
    def __init__(self, target, args, name, daemon):
        self.target, self.args, self.name, self.daemon = target, args, name, daemon
        self.pokretanja = 0
        self.ziv = False
        self.exitcode = None

    def start(self):
        self.pokretanja += 1
        self.ziv = True

    def is_alive(self):
        return self.ziv

    def join(self, timeout=None):
        self.ziv = False
        self.exitcode = 0

    def terminate(self):
        self.ziv = False


class LazniKontekst:
    def __init__(self):
        self.procesi = []

    def Queue(self):
        return queue.Queue()

    def Process(self, **kwargs):
        proces = LazniProces(**kwargs)
        self.procesi.append(proces)
        return proces


@pytest.fixture
def lazni_kontekst(monkeypatch):
    kontekst = LazniKontekst()
    monkeypatch.setattr(servis, '_kontekst', kontekst)
    return kontekst


def poruke_u_redu(proces):
    red = proces.args[0]
    poruke = []
    while not red.empty():
        poruke.append(red.get_nowait())
    return poruke


def test_test_config_ne_sadrzi_prave_smtp_podatke():
    assert TestConfig.MAIL_SUPPRESS_SEND is True
    assert TestConfig.MAIL_USERNAME is None
    assert TestConfig.MAIL_PASSWORD is None
    assert TestConfig.MAIL_SERVER.endswith('.invalid')


def test_koristi_spawn():
    # spawn na svim sistemima: novi proces ne nasleđuje konekcije ka bazi i Redisu.
    assert servis._kontekst.get_start_method() == 'spawn'


def test_proces_pokrenut_sa_pravim_podacima(mejl_ukljucen, lazni_kontekst):
    podesavanja = mejl_ukljucen()
    assert posalji_mejl('autor@primer.rs', 'Novi komentar', 'Tekst komentara') is True

    assert len(lazni_kontekst.procesi) == 1
    proces = lazni_kontekst.procesi[0]
    assert proces.target is radnik.radi
    assert proces.args[1] == podesavanja
    assert proces.daemon is True
    assert proces.pokretanja == 1
    assert poruke_u_redu(proces) == [
        {'primalac': 'autor@primer.rs', 'naslov': 'Novi komentar', 'tekst': 'Tekst komentara'}]


def test_jedan_proces_za_vise_mejlova(mejl_ukljucen, lazni_kontekst):
    mejl_ukljucen()
    for i in range(3):
        assert posalji_mejl(f'k{i}@primer.rs', 'Naslov', 'Tekst')
    assert len(lazni_kontekst.procesi) == 1
    assert [p['primalac'] for p in poruke_u_redu(lazni_kontekst.procesi[0])] == [
        'k0@primer.rs', 'k1@primer.rs', 'k2@primer.rs']


def test_novi_proces_ako_je_stari_pao(mejl_ukljucen, lazni_kontekst):
    mejl_ukljucen()
    posalji_mejl('a@primer.rs', 'N', 'T')
    lazni_kontekst.procesi[0].ziv = False  # proces je umro
    assert posalji_mejl('b@primer.rs', 'N', 'T')
    assert len(lazni_kontekst.procesi) == 2
    assert poruke_u_redu(lazni_kontekst.procesi[1])[0]['primalac'] == 'b@primer.rs'


def test_srpska_slova_i_prelom_reda_u_tekstu(mejl_ukljucen, lazni_kontekst):
    mejl_ukljucen()
    posalji_mejl('a@primer.rs', 'Šaran na Đerdapu', 'Prvi red\nDrugi red: čćžšđ')
    poruka = poruke_u_redu(lazni_kontekst.procesi[0])[0]
    assert poruka['naslov'] == 'Šaran na Đerdapu'
    assert poruka['tekst'] == 'Prvi red\nDrugi red: čćžšđ'


def test_prelom_reda_u_naslovu_se_uklanja(mejl_ukljucen, lazni_kontekst):
    mejl_ukljucen()
    posalji_mejl('a@primer.rs', 'Naslov\r\nBcc: napadac@zlo.rs', 'Tekst')
    naslov = poruke_u_redu(lazni_kontekst.procesi[0])[0]['naslov']
    assert '\r' not in naslov and '\n' not in naslov
    assert naslov == 'Naslov Bcc: napadac@zlo.rs'


@pytest.mark.parametrize('primalac', ['', None, '   ', 'bez-majmuna', 'a@primer.rs\r\nBcc: b@zlo.rs'])
def test_neispravan_primalac(mejl_ukljucen, lazni_kontekst, primalac):
    mejl_ukljucen()
    assert posalji_mejl(primalac, 'N', 'T') is False
    assert lazni_kontekst.procesi == []


@pytest.mark.parametrize('kljuc', ['MAIL_SERVER', 'MAIL_DEFAULT_SENDER'])
def test_nedostaju_podesavanja(mejl_ukljucen, lazni_kontekst, caplog, kljuc):
    mejl_ukljucen(**{kljuc: None})
    assert posalji_mejl('a@primer.rs', 'N', 'T') is False
    assert lazni_kontekst.procesi == []
    assert kljuc in caplog.text


def test_iskljuceno_slanje_ne_pokrece_proces(lazni_kontekst):
    # TestConfig: MAIL_SUPPRESS_SEND = True
    assert posalji_mejl('a@primer.rs', 'N', 'T') is False
    assert lazni_kontekst.procesi == []


def test_greska_pri_predaji_ne_baca_izuzetak(mejl_ukljucen, monkeypatch):
    mejl_ukljucen()

    class PucaKontekst(LazniKontekst):
        def Process(self, **kwargs):
            raise OSError('ne može da se pokrene proces')
    monkeypatch.setattr(servis, '_kontekst', PucaKontekst())
    assert posalji_mejl('a@primer.rs', 'N', 'T') is False


def test_bez_app_konteksta_ne_baca_izuzetak():
    rezultat = {}
    nit = threading.Thread(target=lambda: rezultat.setdefault('v', posalji_mejl('a@primer.rs', 'N', 'T')))
    nit.start()
    nit.join()
    assert rezultat['v'] is False


def test_zaustavi_bez_procesa():
    assert zaustavi_radnika() is None


# ---------- posalji_smtp (u istom procesu, lažni smtplib) ----------

class LazniSMTP:
    poslednji = None
    greska_konekcije = None
    greska_prijave = None
    greska_slanja = None

    def __init__(self, host, port, timeout=None, context=None):
        if LazniSMTP.greska_konekcije:
            raise LazniSMTP.greska_konekcije
        self.host, self.port, self.timeout, self.context = host, port, timeout, context
        self.koraci = []
        self.poruka = None
        type(self).poslednji = self

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.koraci.append('quit')

    def starttls(self, context=None):
        self.koraci.append('starttls')

    def login(self, korisnik, lozinka):
        self.koraci.append(('login', korisnik, lozinka))
        if LazniSMTP.greska_prijave:
            raise LazniSMTP.greska_prijave

    def send_message(self, poruka):
        if LazniSMTP.greska_slanja:
            raise LazniSMTP.greska_slanja
        self.koraci.append('send')
        self.poruka = poruka


class LazniSMTPSSL(LazniSMTP):
    pass


@pytest.fixture
def lazni_smtplib(monkeypatch):
    for klasa in (LazniSMTP, LazniSMTPSSL):
        klasa.poslednji = klasa.greska_konekcije = klasa.greska_prijave = klasa.greska_slanja = None
    monkeypatch.setattr(radnik.smtplib, 'SMTP', LazniSMTP)
    monkeypatch.setattr(radnik.smtplib, 'SMTP_SSL', LazniSMTPSSL)
    return LazniSMTP


def test_smtp_sa_tls_i_prijavom(lazni_smtplib):
    assert radnik.posalji_smtp(PODESAVANJA, PORUKA) is True
    smtp = LazniSMTP.poslednji
    assert (smtp.host, smtp.port) == ('smtp.primer.rs', 587)
    assert smtp.timeout == radnik.SMTP_TIMEOUT_SEKUNDI
    assert smtp.koraci == ['starttls', ('login', 'platforma@primer.rs', 'tajna-app-lozinka'), 'send', 'quit']

    mejl = smtp.poruka
    assert mejl['From'] == 'platforma@primer.rs'
    assert mejl['To'] == 'autor@primer.rs'
    assert mejl['Subject'] == 'Novi komentar'
    assert mejl['Date'] and mejl['Message-ID']
    assert mejl.get_content().strip() == 'Pera je ostavio komentar.'


def test_smtp_bez_tls_i_bez_prijave(lazni_smtplib):
    podesavanja = {**PODESAVANJA, 'MAIL_USE_TLS': False, 'MAIL_USERNAME': None, 'MAIL_PASSWORD': None}
    assert radnik.posalji_smtp(podesavanja, PORUKA) is True
    assert LazniSMTP.poslednji.koraci == ['send', 'quit']


def test_port_465_koristi_ssl(lazni_smtplib):
    assert radnik.posalji_smtp({**PODESAVANJA, 'MAIL_PORT': 465}, PORUKA) is True
    smtp = LazniSMTPSSL.poslednji
    assert isinstance(smtp, LazniSMTPSSL)
    assert smtp.port == 465
    assert smtp.context is not None
    assert 'starttls' not in smtp.koraci


def test_srpska_slova_u_mejlu(lazni_smtplib):
    poruka = {'primalac': 'a@primer.rs', 'naslov': 'Šaran – Đerdap', 'tekst': 'čćžšđ ČĆŽŠĐ'}
    assert radnik.posalji_smtp(PODESAVANJA, poruka) is True
    mejl = LazniSMTP.poslednji.poruka
    assert mejl['Subject'] == 'Šaran – Đerdap'
    assert 'čćžšđ ČĆŽŠĐ' in mejl.get_content()
    mejl.as_bytes()  # mora moći da se serijalizuje za SMTP


def test_pogresna_lozinka_se_loguje_i_ne_baca(lazni_smtplib, caplog):
    LazniSMTP.greska_prijave = smtplib.SMTPAuthenticationError(535, b'5.7.8 Username and Password not accepted')
    assert radnik.posalji_smtp(PODESAVANJA, PORUKA) is False
    assert 'odbio prijavu' in caplog.text
    assert 'App Password' in caplog.text
    assert 'tajna-app-lozinka' not in caplog.text


@pytest.mark.parametrize('greska', [
    socket.gaierror(11001, 'getaddrinfo failed'),        # nema interneta / nepoznat server
    ConnectionRefusedError(10061, 'odbijena konekcija'),
    TimeoutError('timed out'),
    smtplib.SMTPServerDisconnected('server je prekinuo vezu'),
])
def test_greske_konekcije_se_loguju_i_ne_bacaju(lazni_smtplib, caplog, greska):
    LazniSMTP.greska_konekcije = greska
    assert radnik.posalji_smtp(PODESAVANJA, PORUKA) is False
    assert 'autor@primer.rs' in caplog.text
    assert 'nije poslat' in caplog.text
    assert 'tajna-app-lozinka' not in caplog.text


def test_odbijen_primalac(lazni_smtplib, caplog):
    LazniSMTP.greska_slanja = smtplib.SMTPRecipientsRefused({'autor@primer.rs': (550, b'nema korisnika')})
    assert radnik.posalji_smtp(PODESAVANJA, PORUKA) is False
    assert 'nije poslat' in caplog.text


def test_neispravna_poruka_ne_baca(lazni_smtplib):
    assert radnik.posalji_smtp(PODESAVANJA, {'primalac': 'a@primer.rs'}) is False


# ---------- petlja procesa (radi) u istom procesu ----------

@pytest.fixture
def petlja(monkeypatch):
    monkeypatch.setattr(radnik.signal, 'signal', lambda *a: None)  # ne diraj SIGINT pytest-a
    monkeypatch.setattr(radnik, 'PROVERA_RODITELJA_SEKUNDI', 0.01)
    rezultati = []

    def lazno_slanje(podesavanja, poruka):
        rezultati.append(poruka['primalac'])
        return poruka['primalac'] != 'los@primer.rs'
    monkeypatch.setattr(radnik, 'posalji_smtp', lazno_slanje)
    return rezultati


def test_petlja_salje_redom_i_staje_na_kraj(petlja):
    red = queue.Queue()
    for adresa in ['a@primer.rs', 'b@primer.rs']:
        red.put({**PORUKA, 'primalac': adresa})
    red.put(radnik.KRAJ)
    with pytest.raises(SystemExit) as izlaz:
        radnik.radi(red, PODESAVANJA)
    assert izlaz.value.code == 0
    assert petlja == ['a@primer.rs', 'b@primer.rs']


def test_petlja_nastavlja_posle_greske(petlja):
    red = queue.Queue()
    for adresa in ['a@primer.rs', 'los@primer.rs', 'c@primer.rs']:
        red.put({**PORUKA, 'primalac': adresa})
    red.put(radnik.KRAJ)
    with pytest.raises(SystemExit) as izlaz:
        radnik.radi(red, PODESAVANJA)
    assert petlja == ['a@primer.rs', 'los@primer.rs', 'c@primer.rs']
    assert izlaz.value.code == radnik.KOD_NEUSPESNIH


def test_petlja_staje_kad_roditelj_nestane(petlja, monkeypatch):
    monkeypatch.setattr(radnik, '_roditelj_ziv', lambda: False)
    with pytest.raises(SystemExit) as izlaz:
        radnik.radi(queue.Queue(), PODESAVANJA)
    assert izlaz.value.code == 0


# ---------- pravi zaseban proces + lokalni lažni SMTP server ----------

@pytest.fixture
def smtp_server():
    server = LazniSmtp().pokreni()
    yield server
    server.zaustavi()


def slobodan_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def lokalni_smtp(mejl_ukljucen, port):
    return mejl_ukljucen(MAIL_SERVER='127.0.0.1', MAIL_PORT=port, MAIL_USE_TLS=False,
                         MAIL_USERNAME=None, MAIL_PASSWORD=None, MAIL_DEFAULT_SENDER='platforma@primer.rs')


def test_pravi_proces_salje_mejl(mejl_ukljucen, smtp_server):
    lokalni_smtp(mejl_ukljucen, smtp_server.port)

    assert posalji_mejl('autor@primer.rs', 'Novi komentar na „Dunav kod Banatske Palanke”',
                        'Pera Perić: Odličan šaran!\nDrugi red.') is True
    assert smtp_server.sacekaj(1)

    primljen = smtp_server.primljeni[0]
    assert primljen['od'] == 'platforma@primer.rs'
    assert primljen['za'] == ['autor@primer.rs']
    mejl = primljen['mejl']
    assert mejl['Subject'] == 'Novi komentar na „Dunav kod Banatske Palanke”'
    assert mejl['To'] == 'autor@primer.rs'
    # SMTP prenosi redove sa CRLF.
    assert 'Pera Perić: Odličan šaran!\nDrugi red.' in mejl.get_content().replace('\r\n', '\n')

    assert zaustavi_radnika(timeout=30) == 0


def test_pravi_proces_je_zaseban(mejl_ukljucen, smtp_server):
    lokalni_smtp(mejl_ukljucen, smtp_server.port)
    posalji_mejl('a@primer.rs', 'N', 'T')
    assert servis._proces.pid not in (None, os.getpid())
    assert servis._proces.name == 'mejl-radnik'


def test_zahtev_ne_ceka_slanje(mejl_ukljucen, client):
    server = LazniSmtp(kasnjenje=4).pokreni()  # SMTP server odgovara tek posle 4 s
    try:
        lokalni_smtp(mejl_ukljucen, server.port)
        posalji_mejl('zagrevanje@primer.rs', 'N', 'T')  # proces je već pokrenut

        pocetak = time.monotonic()
        odg = client.post('/api/test/mejl')
        trajanje = time.monotonic() - pocetak

        assert odg.status_code == 200
        assert odg.get_json() == {'predat': True}
        assert trajanje < 1.5
        assert server.sacekaj(2, timeout=30)  # ipak su stigla oba
    finally:
        zaustavi_radnika(timeout=30)
        server.zaustavi()


def test_greska_smtp_ne_rusi_proces_ni_zahtev(mejl_ukljucen, client, smtp_server):
    lokalni_smtp(mejl_ukljucen, slobodan_port())  # na ovom portu niko ne sluša

    odg = client.post('/api/test/mejl')
    assert odg.status_code == 200
    assert odg.get_json() == {'predat': True}
    assert posalji_mejl('drugi@primer.rs', 'N', 'T') is True

    proces = servis._proces
    assert proces.is_alive()
    # Proces obradi oba mejla (oba neuspešna) i završi normalno, ne padom.
    assert zaustavi_radnika(timeout=60) == radnik.KOD_NEUSPESNIH


def test_iskljuceno_slanje_preko_zahteva(client):
    odg = client.post('/api/test/mejl')
    assert odg.status_code == 200
    assert odg.get_json() == {'predat': False}
    assert servis._proces is None


# ---------- flask test-mejl ----------

def test_komanda_salje_pravim_putem(app, mejl_ukljucen, smtp_server):
    lokalni_smtp(mejl_ukljucen, smtp_server.port)
    rezultat = app.test_cli_runner().invoke(args=['test-mejl', 'ja@primer.rs'])
    assert rezultat.exit_code == 0, rezultat.output
    assert 'Server je primio mejl' in rezultat.output
    assert smtp_server.primljeni[0]['za'] == ['ja@primer.rs']
    assert 'Probni mejl' in smtp_server.primljeni[0]['mejl']['Subject']


def test_komanda_prijavljuje_neuspeh(app, mejl_ukljucen):
    lokalni_smtp(mejl_ukljucen, slobodan_port())
    rezultat = app.test_cli_runner().invoke(args=['test-mejl', 'ja@primer.rs'])
    assert rezultat.exit_code == 1
    assert 'nije poslat' in rezultat.output


def test_komanda_neispravna_adresa(app, mejl_ukljucen, lazni_kontekst):
    mejl_ukljucen()
    rezultat = app.test_cli_runner().invoke(args=['test-mejl', 'nije-adresa'])
    assert rezultat.exit_code == 1
    assert 'nije predat' in rezultat.output
    assert lazni_kontekst.procesi == []


def test_komanda_kad_je_slanje_iskljuceno(app):
    rezultat = app.test_cli_runner().invoke(args=['test-mejl', 'ja@primer.rs'])
    assert rezultat.exit_code == 1
    assert 'isključeno' in rezultat.output


def test_komanda_bez_adrese(app):
    rezultat = app.test_cli_runner().invoke(args=['test-mejl'])
    assert rezultat.exit_code == 2
