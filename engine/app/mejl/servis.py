"""Slanje mejlova u zasebnom procesu (multiprocessing), bez čekanja u HTTP zahtevu.

Jedan dugovečni proces po Flask procesu: pokreće se pri prvom mejlu, a poruke
dobija preko multiprocessing.Queue. posalji_mejl samo stavi poruku u red i odmah
se vraća. Koristi se 'spawn' na svim sistemima, da novi proces ne nasledi
konekcije ka bazi i Redisu (fork bi ih delio sa roditeljem).
"""
import atexit
import logging
import multiprocessing
import threading

from flask import current_app

from .radnik import KRAJ, radi

log = logging.getLogger(__name__)

_kontekst = multiprocessing.get_context('spawn')
_brava = threading.Lock()
_proces = None
_red = None

SMTP_KLJUCEVI = ('MAIL_SERVER', 'MAIL_PORT', 'MAIL_USE_TLS', 'MAIL_USERNAME', 'MAIL_PASSWORD',
                 'MAIL_DEFAULT_SENDER')


def _podesavanja():
    return {kljuc: current_app.config.get(kljuc) for kljuc in SMTP_KLJUCEVI}


def _red_za_slanje(podesavanja):
    """Vraća red procesa koji šalje; pokreće proces ako ne radi (prvi mejl ili je pao)."""
    global _proces, _red
    with _brava:
        if _proces is not None and _proces.is_alive():
            return _red
        if _proces is not None:
            log.warning('Proces za slanje mejlova nije živ (izlazni kod %s); pokrećem novi.', _proces.exitcode)
        _red = _kontekst.Queue()
        _proces = _kontekst.Process(target=radi, args=(_red, podesavanja), name='mejl-radnik', daemon=True)
        _proces.start()
        return _red


def posalji_mejl(primalac, naslov, tekst):
    """Predaje mejl procesu za slanje i odmah se vraća (ne čeka SMTP).

    Vraća True ako je mejl predat procesu, False ako nije (slanje isključeno,
    nema podešavanja, neispravan primalac). Nikad ne baca izuzetak, da greška
    oko mejla ne sruši zahtev. Mora se pozvati u Flask app kontekstu.
    """
    try:
        if current_app.config.get('MAIL_SUPPRESS_SEND'):
            log.info('Slanje mejlova je isključeno; mejl za %s nije poslat.', primalac)
            return False

        podesavanja = _podesavanja()
        nedostaju = [k for k in ('MAIL_SERVER', 'MAIL_DEFAULT_SENDER') if not podesavanja.get(k)]
        if nedostaju:
            log.error('Mejl za %s nije poslat: nedostaje %s u .env.', primalac, ', '.join(nedostaju))
            return False

        primalac = str(primalac or '').strip()
        if '@' not in primalac or any(znak in primalac for znak in '\r\n'):
            log.error('Mejl nije poslat: neispravan primalac %r.', primalac)
            return False

        poruka = {
            'primalac': primalac,
            # Prelom reda u naslovu bi bio neispravno zaglavlje mejla.
            'naslov': ' '.join(str(naslov or '').split()),
            'tekst': str(tekst or ''),
        }
        _red_za_slanje(podesavanja).put(poruka)
        return True
    except Exception:
        log.exception('Mejl za %s nije predat procesu za slanje.', primalac)
        return False


def zaustavi_radnika(timeout=10):
    """Šalje KRAJ, čeka da proces pošalje mejlove iz reda i završi.

    Vraća izlazni kod procesa (0: sve poslato, 3: bar jedan nije poslat) ili
    None ako proces nije radio.
    """
    global _proces, _red
    with _brava:
        proces, red = _proces, _red
        _proces = _red = None
    if proces is None:
        return None
    if proces.is_alive():
        try:
            red.put(KRAJ)
        except Exception:
            log.exception('KRAJ nije predat procesu za slanje.')
        proces.join(timeout)
        if proces.is_alive():
            log.warning('Proces za slanje mejlova nije završio za %s s; prekidam ga.', timeout)
            proces.terminate()
            proces.join(5)
    return proces.exitcode


# Pri gašenju aplikacije sačekaj da se pošalju mejlovi koji su još u redu.
atexit.register(zaustavi_radnika)
