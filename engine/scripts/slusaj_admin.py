"""Ručna provera WebSocket obaveštenja: prijavi se kao admin i ispisuj događaje.

Upotreba (iz engine/, dok radi "pipenv run flask run"):
    pipenv run python scripts/slusaj_admin.py admin@primer.rs lozinka123
    pipenv run python scripts/slusaj_admin.py admin@primer.rs lozinka123 --url http://localhost:5000

Zatim u drugom terminalu (ili Thunder Client-u) pošalji zahtev kao ribolovac,
odobri ga ili odbij kao admin, i događaji se pojavljuju ovde. Ctrl+C za kraj.
"""
import argparse
import json
import sys
from datetime import datetime

import requests
import socketio


def ispisi(dogadjaj, podaci):
    vreme = datetime.now().strftime('%H:%M:%S')
    print(f'[{vreme}] {dogadjaj}')
    print(json.dumps(podaci, ensure_ascii=False, indent=2))
    sys.stdout.flush()


def prijavi_se(url, email, lozinka):
    try:
        odg = requests.post(f'{url}/api/auth/prijava', json={'email': email, 'lozinka': lozinka}, timeout=10)
    except requests.ConnectionError:
        sys.exit(f'Engine nije dostupan na {url}. Da li radi "pipenv run flask run"?')
    if odg.status_code != 200:
        poruka = odg.json().get('error') if odg.headers.get('Content-Type', '').startswith('application/json') else odg.text
        sys.exit(f'Prijava nije uspela ({odg.status_code}): {poruka}')
    podaci = odg.json()
    if podaci['korisnik']['uloga'] != 'admin':
        print(f"Upozorenje: {email} nije admin (uloga: {podaci['korisnik']['uloga']}), "
              'pa admin događaji neće stizati.')
    return podaci['access_token']


def main():
    parser = argparse.ArgumentParser(description='Ispisuje WebSocket događaje za admina.')
    parser.add_argument('email')
    parser.add_argument('lozinka')
    parser.add_argument('--url', default='http://localhost:5000', help='adresa engine-a (podrazumevano %(default)s)')
    # Socket prihvata samo Origin iz CLIENT_URL (CORS), pa se skripta predstavlja kao React klijent.
    parser.add_argument('--origin', default='http://localhost:5173',
                        help='CLIENT_URL iz engine/.env (podrazumevano %(default)s)')
    args = parser.parse_args()
    url = args.url.rstrip('/')

    token = prijavi_se(url, args.email, args.lozinka)
    # websocket-client inače sam šalje Origin (adresu engine-a); opcija origin ga zamenjuje.
    klijent = socketio.Client(reconnection=False, websocket_extra_options={'origin': args.origin})

    @klijent.event
    def connect_error(podaci):
        poruka = podaci.get('message') if isinstance(podaci, dict) else podaci
        print(f'Veza odbijena: {poruka}')

    @klijent.event
    def disconnect(*razlog):
        print('Veza je zatvorena.' + (f' ({razlog[0]})' if razlog else ''))

    @klijent.on('*')
    def bilo_koji(dogadjaj, podaci=None):
        ispisi(dogadjaj, podaci)

    try:
        klijent.connect(url, auth={'token': token}, transports=['websocket'], wait_timeout=10)
    except socketio.exceptions.ConnectionError as e:
        sys.exit(f'Povezivanje nije uspelo: {e}')

    print(f'Povezan na {url} (transport: {klijent.transport()}). Čekam događaje, Ctrl+C za kraj.')
    try:
        klijent.wait()
    except KeyboardInterrupt:
        pass
    finally:
        if klijent.connected:
            klijent.disconnect()


if __name__ == '__main__':
    main()
