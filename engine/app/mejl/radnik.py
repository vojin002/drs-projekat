"""Kod koji se izvršava u zasebnom procesu za slanje mejlova.

Proces čita poruke iz multiprocessing.Queue i šalje ih preko smtplib-a.
Greška pri slanju (pogrešna lozinka, nema interneta, SMTP odbije) se loguje
ovde i ne prekida proces: sledeća poruka se šalje normalno.
"""
import logging
import multiprocessing
import queue
import signal
import smtplib
import ssl
import sys
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

log = logging.getLogger('app.mejl.radnik')

SMTP_TIMEOUT_SEKUNDI = 30
PROVERA_RODITELJA_SEKUNDI = 5
KRAJ = None  # poruka koja zaustavlja proces
KOD_NEUSPESNIH = 3  # izlazni kod kad bar jedan mejl nije poslat (razlikuje se od pada procesa)


def napravi_poruku(podesavanja: dict, poruka: dict) -> EmailMessage:
    mejl = EmailMessage()
    mejl['From'] = podesavanja['MAIL_DEFAULT_SENDER']
    mejl['To'] = poruka['primalac']
    mejl['Subject'] = poruka['naslov']
    mejl['Date'] = formatdate(localtime=True)
    mejl['Message-ID'] = make_msgid()
    mejl.set_content(poruka['tekst'])
    return mejl


def posalji_smtp(podesavanja: dict, poruka: dict) -> bool:
    """Šalje jedan mejl. Nikad ne baca izuzetak; vraća da li je poslat."""
    primalac = poruka.get('primalac')
    try:
        mejl = napravi_poruku(podesavanja, poruka)
        server = podesavanja['MAIL_SERVER']
        port = int(podesavanja.get('MAIL_PORT') or 587)

        if port == 465:
            smtp = smtplib.SMTP_SSL(server, port, timeout=SMTP_TIMEOUT_SEKUNDI,
                                    context=ssl.create_default_context())
        else:
            smtp = smtplib.SMTP(server, port, timeout=SMTP_TIMEOUT_SEKUNDI)

        with smtp:
            if port != 465 and podesavanja.get('MAIL_USE_TLS'):
                smtp.starttls(context=ssl.create_default_context())
            if podesavanja.get('MAIL_USERNAME'):
                smtp.login(podesavanja['MAIL_USERNAME'], podesavanja.get('MAIL_PASSWORD') or '')
            smtp.send_message(mejl)

        log.info('Mejl poslat: %s ("%s")', primalac, poruka.get('naslov'))
        return True
    except smtplib.SMTPAuthenticationError as e:
        log.error('Mejl za %s nije poslat: SMTP je odbio prijavu (%s %s). '
                  'Proveri MAIL_USERNAME i MAIL_PASSWORD; za Gmail treba App Password.',
                  primalac, e.smtp_code, _tekst_greske(e.smtp_error))
    except (OSError, smtplib.SMTPException) as e:
        # OSError pokriva i "nema interneta", nepoznat server i timeout.
        log.error('Mejl za %s nije poslat: %s: %s', primalac, type(e).__name__, e)
    except Exception:
        log.exception('Mejl za %s nije poslat zbog neočekivane greške', primalac)
    return False


def _tekst_greske(greska):
    if isinstance(greska, bytes):
        return greska.decode('utf-8', 'replace')
    return str(greska)


def _podesi_logovanje():
    # Novi (spawn) proces nema logging podešavanja roditelja; poruke idu na stderr, u isti terminal.
    if sys.stderr is None:
        return
    try:
        # Na Windows-u stderr preusmeren u fajl/pipe je cp1252; đ, č i ć ne smeju da obore logovanje.
        sys.stderr.reconfigure(errors='backslashreplace')
    except (AttributeError, ValueError):
        pass
    if not logging.getLogger().handlers:
        logging.basicConfig(level=logging.INFO,
                            format='%(asctime)s [mejl-radnik] %(levelname)s %(message)s')


def _roditelj_ziv():
    roditelj = multiprocessing.parent_process()
    return roditelj is None or roditelj.is_alive()


def radi(red, podesavanja: dict):
    """Glavna petlja procesa. Završava se na poruku KRAJ ili kad roditelj nestane."""
    _podesi_logovanje()
    # Ctrl+C u terminalu stiže celoj grupi procesa; roditelj sam zaustavlja ovaj proces
    # (preko KRAJ), da bi mejlovi koji čekaju u redu ipak bili poslati.
    signal.signal(signal.SIGINT, signal.SIG_IGN)

    neuspesnih = 0
    while True:
        try:
            poruka = red.get(timeout=PROVERA_RODITELJA_SEKUNDI)
        except queue.Empty:
            if not _roditelj_ziv():
                break
            continue
        except (EOFError, OSError):
            break
        if poruka is KRAJ:
            break
        if not posalji_smtp(podesavanja, poruka):
            neuspesnih += 1

    sys.exit(KOD_NEUSPESNIH if neuspesnih else 0)
