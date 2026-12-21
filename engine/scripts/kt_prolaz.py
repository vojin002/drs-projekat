"""End-to-end provera (KT): Autentifikacija, Upravljanje korisnicima i Upravljanje lokacijama preko HTTP-a.

Upotreba (iz engine/):
  1. docker compose up -d (iz korena), pipenv run flask db upgrade, pipenv run flask seed
  2. U jednom terminalu pokreni engine BEZ slanja mejlova (inače komentar šalje pravi mejl autoru lokacije):
       bash:        MAIL_SERVER= pipenv run flask run --port 5000
       PowerShell:  $env:MAIL_SERVER=""; pipenv run flask run --port 5000
  3. U drugom terminalu:
       pipenv run python scripts/kt_prolaz.py

Koristi seed naloge (admin@primer.rs, marko@primer.rs, petar@primer.rs, lozinka lozinka123).
Pravi samo privremenog korisnika i njegove stvari (lokaciju, komentar, slike) i na kraju ih briše
preko admin brisanja; brišu se i Redis ključevi neuspešnih prijava koje je napravio. Baza ostaje ista.
Ispisuje OK/FAIL po proveri i ukupan rezultat; izlazni kod je 1 ako bilo koja provera padne.
"""
import io
import json
import re
import sys
import time
from pathlib import Path

import requests
import socketio
from PIL import Image

API = 'http://127.0.0.1:5000/api'
LOZ = 'lozinka123'
TS = int(time.time())
KT_EMAIL = f'kt.proba.{TS}@primer.rs'
BLOK_EMAIL = f'kt.blokada.{TS}@primer.rs'
rezultati = []


def provera(naziv, uslov, detalj=''):
    rezultati.append((naziv, bool(uslov), detalj))
    print(('OK   ' if uslov else 'FAIL ') + naziv + (f'  [{detalj}]' if detalj and not uslov else ''))


def h(token):
    return {'Authorization': f'Bearer {token}'}


def prijava(email, lozinka=LOZ):
    return requests.post(f'{API}/auth/prijava', json={'email': email, 'lozinka': lozinka})


def png():
    b = io.BytesIO()
    Image.new('RGB', (30, 20), (10, 120, 200)).save(b, 'PNG')
    return b.getvalue()


def kratko(odg):
    try:
        return f'{odg.status_code} {json.dumps(odg.json(), ensure_ascii=False)[:160]}'
    except Exception:
        return f'{odg.status_code} {odg.text[:120]}'


try:
    requests.get(f'{API}/health', timeout=5)
except requests.ConnectionError:
    sys.exit(f'Engine nije dostupan na {API}. Da li radi "pipenv run flask run --port 5000"?')

# ================= AUTENTIFIKACIJA =================
print('\n=== AUTENTIFIKACIJA')
tokeni = {}
for email, uloga in [('admin@primer.rs', 'admin'), ('marko@primer.rs', 'autor'), ('petar@primer.rs', 'ribolovac')]:
    o = prijava(email)
    provera(f'prijava {uloga} ({email})', o.status_code == 200 and o.json()['korisnik']['uloga'] == uloga, kratko(o))
    tokeni[uloga] = o.json().get('access_token')
provera('odgovor prijave nema lozinku', 'lozinka' not in json.dumps(prijava('marko@primer.rs').json()))

o1 = prijava('marko@primer.rs', 'pogresna')
o2 = prijava('nepostoji@primer.rs', 'pogresna')
provera('pogrešna lozinka i nepostojeći email: ista poruka 401',
        o1.status_code == o2.status_code == 401 and o1.json() == o2.json(), f'{kratko(o1)} | {kratko(o2)}')

kodovi = [prijava(BLOK_EMAIL, 'x').status_code for _ in range(4)]
provera('3 promašaja pa 429', kodovi == [401, 401, 401, 429], str(kodovi))
o = prijava(BLOK_EMAIL, 'x')
provera('429 poruka sadrži preostale minute', 'min' in o.json().get('error', ''), kratko(o))

o = requests.get(f'{API}/auth/ja', headers=h(tokeni['ribolovac']))
provera('/ja sa tokenom', o.status_code == 200 and o.json()['email'] == 'petar@primer.rs', kratko(o))
provera('/ja bez tokena 401', requests.get(f'{API}/auth/ja').status_code == 401)
provera('/ja loš token 401', requests.get(f'{API}/auth/ja', headers=h('a.b.c')).status_code == 401)

privremeni = prijava('petar@primer.rs').json()['access_token']
o = requests.post(f'{API}/auth/odjava', headers=h(privremeni))
provera('odjava 200', o.status_code == 200, kratko(o))
o = requests.get(f'{API}/auth/ja', headers=h(privremeni))
provera('isti token posle odjave 401', o.status_code == 401, kratko(o))

# ================= UPRAVLJANJE KORISNICIMA =================
print('\n=== UPRAVLJANJE KORISNICIMA')
reg = {'ime': 'Kt', 'prezime': 'Proba', 'email': KT_EMAIL, 'lozinka': LOZ, 'datum_rodjenja': '1995-05-05',
       'pol': 'zensko', 'drzava': 'Srbija', 'ulica': 'Dunavska', 'broj': '1a', 'uloga': 'admin'}
o = requests.post(f'{API}/auth/registracija', json=reg)
provera('registracija 201, uloga uvek ribolovac', o.status_code == 201 and o.json()['uloga'] == 'ribolovac', kratko(o))
kt_id = o.json().get('id')
provera('registracija ne vraća lozinku', 'lozinka' not in o.json())
provera('duplikat emaila 409', requests.post(f'{API}/auth/registracija', json=reg).status_code == 409)
o = requests.post(f'{API}/auth/registracija', json={**reg, 'email': 'los', 'lozinka': '123', 'pol': 'x',
                                                    'datum_rodjenja': '2999-01-01', 'ime': ''})
provera('neispravna polja 400 sa fields', o.status_code == 400 and
        {'email', 'lozinka', 'pol', 'datum_rodjenja', 'ime'} <= set(o.json().get('fields', {})), kratko(o))

kt = prijava(KT_EMAIL).json()['access_token']
o = requests.put(f'{API}/korisnici/profil', headers=h(kt), json={
    'ime': 'Ktnovo', 'prezime': 'Proba', 'datum_rodjenja': '1995-05-05', 'pol': 'zensko',
    'drzava': 'Srbija', 'ulica': 'Nova', 'broj': '2', 'email': 'hak@primer.rs', 'uloga': 'admin'})
provera('izmena profila; email i uloga se ne menjaju',
        o.status_code == 200 and o.json()['ime'] == 'Ktnovo' and o.json()['email'] == KT_EMAIL
        and o.json()['uloga'] == 'ribolovac', kratko(o))
o = requests.put(f'{API}/korisnici/profil/slika', headers=h(kt), files={'slika': ('p.png', png(), 'image/png')})
profilna = o.json().get('profilna_slika_url')
provera('profilna slika postavljena', o.status_code == 200 and profilna, kratko(o))
provera('profilna slika se servira', profilna and requests.get(f'http://127.0.0.1:5000{profilna}').status_code == 200)
o = requests.put(f'{API}/korisnici/profil/slika', headers=h(kt), files={'slika': ('x.png', b'nije slika', 'image/png')})
provera('lažna slika 400', o.status_code == 400, kratko(o))

# WebSocket: admin sluša
dogadjaji = []
sio = socketio.Client(reconnection=False, websocket_extra_options={'origin': 'http://localhost:5173'})
sio.on('*', lambda ime, podaci=None: dogadjaji.append((ime, podaci)))
try:
    sio.connect('http://127.0.0.1:5000', auth={'token': tokeni['admin']}, transports=['websocket'], wait_timeout=10)
    time.sleep(0.5)
    provera('WebSocket: admin povezan', any(i == 'veza:ok' and p['admin'] for i, p in dogadjaji), str(dogadjaji))
except Exception as e:
    provera('WebSocket: admin povezan', False, repr(e))
los = socketio.Client(reconnection=False, websocket_extra_options={'origin': 'http://localhost:5173'})
try:
    los.connect('http://127.0.0.1:5000', auth={'token': 'a.b.c'}, transports=['websocket'], wait_timeout=5)
    provera('WebSocket: loš token odbijen', False, 'povezao se')
    los.disconnect()
except Exception:
    provera('WebSocket: loš token odbijen', True)

o = requests.post(f'{API}/zahtevi-za-ulogu', headers=h(kt))
zahtev1 = o.json().get('id')
provera('zahtev za ulogu autora 201', o.status_code == 201, kratko(o))
provera('dupli zahtev 409', requests.post(f'{API}/zahtevi-za-ulogu', headers=h(kt)).status_code == 409)
provera('autor ne može zahtev 409', requests.post(f'{API}/zahtevi-za-ulogu', headers=h(tokeni['autor'])).status_code == 409)
time.sleep(0.5)
provera('WebSocket: admin dobio zahtev:novi', any(i == 'zahtev:novi' and p['id'] == zahtev1 for i, p in dogadjaji))

o = requests.get(f'{API}/zahtevi-za-ulogu', headers=h(tokeni['admin']))
provera('admin lista zahteva (na čekanju) sadrži novi', o.status_code == 200 and
        any(z['id'] == zahtev1 for z in o.json()['zahtevi']), kratko(o))
provera('ribolovac ne vidi admin listu 403',
        requests.get(f'{API}/zahtevi-za-ulogu', headers=h(tokeni['ribolovac'])).status_code == 403)
provera('odbijanje bez razloga 400', requests.post(f'{API}/zahtevi-za-ulogu/{zahtev1}/odbij', headers=h(tokeni['admin']),
                                                   json={}).status_code == 400)
provera('ne-admin ne odlučuje 403', requests.post(f'{API}/zahtevi-za-ulogu/{zahtev1}/odobri',
                                                  headers=h(tokeni['autor'])).status_code == 403)
o = requests.post(f'{API}/zahtevi-za-ulogu/{zahtev1}/odbij', headers=h(tokeni['admin']), json={'razlog': 'KT provera.'})
provera('odbijanje sa razlogom', o.status_code == 200 and o.json()['status'] == 'odbijen', kratko(o))
provera('ponovna odluka 409', requests.post(f'{API}/zahtevi-za-ulogu/{zahtev1}/odobri',
                                            headers=h(tokeni['admin'])).status_code == 409)
o = requests.get(f'{API}/zahtevi-za-ulogu/moji', headers=h(kt))
provera('korisnik vidi svoj odbijen zahtev sa razlogom', o.json()['zahtevi'][0]['razlog_odbijanja'] == 'KT provera.', kratko(o))
zahtev2 = requests.post(f'{API}/zahtevi-za-ulogu', headers=h(kt)).json()['id']
o = requests.post(f'{API}/zahtevi-za-ulogu/{zahtev2}/odobri', headers=h(tokeni['admin']))
provera('odobravanje', o.status_code == 200 and o.json()['korisnik']['uloga'] == 'autor', kratko(o))
time.sleep(0.5)
provera('WebSocket: admin dobio zahtev:resen', any(i == 'zahtev:resen' and p['id'] == zahtev2 for i, p in dogadjaji))
provera('/ja pokazuje ulogu autor (stari token)', requests.get(f'{API}/auth/ja', headers=h(kt)).json()['uloga'] == 'autor')

o = requests.get(f'{API}/korisnici', headers=h(tokeni['admin']), params={'pretraga': 'ktnovo'})
provera('admin lista korisnika sa pretragom', o.status_code == 200 and [k['id'] for k in o.json()['korisnici']] == [kt_id], kratko(o))
o = requests.get(f'{API}/korisnici', headers=h(tokeni['admin']), params={'uloga': 'admin'})
provera('admin lista korisnika filter po ulozi', o.status_code == 200 and all(k['uloga'] == 'admin' for k in o.json()['korisnici']))
provera('lista korisnika ne vraća lozinke', 'lozinka' not in o.text)
provera('ne-admin lista korisnika 403', requests.get(f'{API}/korisnici', headers=h(tokeni['autor'])).status_code == 403)
admin_id = requests.get(f'{API}/auth/ja', headers=h(tokeni['admin'])).json()['id']
provera('admin ne briše sebe 409', requests.delete(f'{API}/korisnici/{admin_id}', headers=h(tokeni['admin'])).status_code == 409)

# ================= LOKACIJE =================
print('\n=== UPRAVLJANJE RIBOLOVNIM LOKACIJAMA')
ribe = requests.get(f'{API}/ribe', headers=h(kt)).json()
oznake = requests.get(f'{API}/oznake', headers=h(kt)).json()
provera('šifarnici ribe i oznake', len(ribe) > 0 and len(oznake) > 0, f'{len(ribe)} riba, {len(oznake)} oznaka')
lok = {'naziv': 'KT lokacija', 'geo_sirina': 44.83, 'geo_duzina': 21.34, 'tip_vode': 'reka',
       'preporucena_sezona': 'leto', 'doba_dana': 'jutro', 'tezina_ribolova': 'srednji',
       'preporuceno_trajanje_izleta_u_satima': 6, 'broj_ribolovaca': 2, 'oprema_i_mamci': 'Feeder',
       'koraci_tehnika': 'Koraci', 'ribe': [ribe[0]['id'], ribe[1]['id']], 'oznake': [oznake[0]['id']]}
provera('ribolovac ne pravi lokaciju 403', requests.post(f'{API}/lokacije', headers=h(tokeni['ribolovac']), json=lok).status_code == 403)
o = requests.post(f'{API}/lokacije', headers=h(kt), json={**lok, 'geo_sirina': 91, 'geo_duzina': -181, 'ribe': []})
provera('koordinate van opsega i bez ribe 400', o.status_code == 400 and
        {'geo_sirina', 'geo_duzina', 'ribe'} <= set(o.json().get('fields', {})), kratko(o))
o = requests.post(f'{API}/lokacije', headers=h(kt), json=lok)
provera('autor pravi lokaciju 201', o.status_code == 201, kratko(o))
lok_id = o.json().get('id')
d = o.json()
provera('lokacija ima sva polja iz spec.', all(k in d for k in [
    'naziv', 'geo_sirina', 'geo_duzina', 'tip_vode', 'ribe', 'preporucena_sezona', 'doba_dana',
    'preporuceno_trajanje_izleta_u_satima', 'tezina_ribolova', 'broj_ribolovaca', 'oprema_i_mamci',
    'koraci_tehnika', 'slika_lokacije_url', 'oznake']), ', '.join(sorted(d)))
o = requests.put(f'{API}/lokacije/{lok_id}/slika', headers=h(kt), files={'slika': ('l.png', png(), 'image/png')})
slika_lok = o.json().get('slika_lokacije_url')
provera('slika lokacije', o.status_code == 200 and slika_lok, kratko(o))
provera('lista lokacija', any(l['id'] == lok_id for l in requests.get(f'{API}/lokacije', headers=h(tokeni['ribolovac'])).json()['lokacije']))
provera('detalji lokacije', requests.get(f'{API}/lokacije/{lok_id}', headers=h(tokeni['ribolovac'])).status_code == 200)
o = requests.put(f'{API}/lokacije/{lok_id}', headers=h(kt), json={**lok, 'naziv': 'KT lokacija 2'})
provera('autor menja svoju lokaciju', o.status_code == 200 and o.json()['naziv'] == 'KT lokacija 2', kratko(o))
provera('drugi autor ne menja tuđu 403', requests.put(f'{API}/lokacije/{lok_id}', headers=h(tokeni['autor']), json=lok).status_code == 403)
provera('drugi autor ne briše tuđu 403', requests.delete(f'{API}/lokacije/{lok_id}', headers=h(tokeni['autor'])).status_code == 403)
provera('admin ne briše tuđu lokaciju (po spec.)', requests.delete(f'{API}/lokacije/{lok_id}', headers=h(tokeni['admin'])).status_code == 403)
o = requests.put(f'{API}/lokacije/{lok_id}/ocena', headers=h(tokeni['ribolovac']), json={'ocena': 5})
provera('ribolovac ocenjuje 1-5', o.status_code == 200 and o.json()['prosecna_ocena'] == 5, kratko(o))
provera('ocena 6 odbijena 400', requests.put(f'{API}/lokacije/{lok_id}/ocena', headers=h(tokeni['ribolovac']), json={'ocena': 6}).status_code == 400)
o = requests.put(f'{API}/lokacije/{lok_id}/ocena', headers=h(kt), json={'ocena': 5})
provera('autor ne ocenjuje svoju lokaciju 403', o.status_code == 403, kratko(o))
o = requests.put(f'{API}/lokacije/{lok_id}/omiljena', headers=h(tokeni['ribolovac']))
provera('dodaj u omiljene', o.status_code == 200 and o.json()['omiljena'] is True, kratko(o))
provera('moje omiljene', any(l['id'] == lok_id for l in requests.get(f'{API}/lokacije/omiljene', headers=h(tokeni['ribolovac'])).json()['lokacije']))
o = requests.delete(f'{API}/lokacije/{lok_id}/omiljena', headers=h(tokeni['ribolovac']))
provera('ukloni iz omiljenih', o.status_code == 200 and o.json()['omiljena'] is False, kratko(o))
requests.put(f'{API}/lokacije/{lok_id}/omiljena', headers=h(tokeni['ribolovac']))  # ostaje, briše se kaskadno
o = requests.post(f'{API}/lokacije/{lok_id}/komentari', headers=h(tokeni['ribolovac']), json={'naslov': 'KT', 'tekst': 'Komentar'})
kom_id = o.json().get('id')
provera('komentar 201 (mejl autoru je isključen u ovom prolazu)', o.status_code == 201, kratko(o))
provera('komentar ne vraća email', '@' not in o.text, kratko(o))
o = requests.put(f'{API}/lokacije/{lok_id}/komentari/{kom_id}/slika', headers=h(tokeni['ribolovac']),
                 files={'slika': ('k.png', png(), 'image/png')})
slika_kom = o.json().get('slika_ulova_url')
provera('slika ulova u komentaru', o.status_code == 200 and slika_kom, kratko(o))
provera('tuđi ne menja sliku komentara 403', requests.put(f'{API}/lokacije/{lok_id}/komentari/{kom_id}/slika',
        headers=h(kt), files={'slika': ('k.png', png(), 'image/png')}).status_code == 403)
o = requests.get(f'{API}/lokacije/{lok_id}/komentari', headers=h(kt))
provera('lista komentara', o.status_code == 200 and o.json()['ukupno'] == 1, kratko(o))

# ================= DOSLEDNOST =================
print('\n=== DOSLEDNOST')
o_lok = requests.post(f'{API}/lokacije', headers={**h(kt), 'Content-Type': 'text/plain'}, data='x')
o_reg = requests.post(f'{API}/auth/registracija', headers={'Content-Type': 'text/plain'}, data='x')
print('INFO telo nije JSON: lokacija ->', kratko(o_lok), '| registracija ->', kratko(o_reg))
o_nep = requests.put(f'{API}/lokacije/{lok_id}', headers=h(kt), json={**lok, 'nepoznato': 1})
o_nep2 = requests.put(f'{API}/korisnici/profil', headers=h(kt), json={
    'ime': 'Ktnovo', 'prezime': 'Proba', 'datum_rodjenja': '1995-05-05', 'pol': 'zensko',
    'drzava': 'Srbija', 'ulica': 'Nova', 'broj': '2', 'nepoznato': 1})
print('INFO nepoznato polje: lokacija ->', o_nep.status_code, '| profil ->', o_nep2.status_code)
o = requests.get(f'{API}/ribe', headers=h(kt))
print('INFO šifarnik vraća', type(o.json()).__name__, '(ostale liste vraćaju objekat sa stranicama)')

# ================= RUTE BEZ TOKENA =================
print('\n=== RUTE BEZ TOKENA')
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # engine/
from app import create_app  # noqa: E402
from app.extensions import redis_klijent  # noqa: E402
app = create_app()
javne = []
for pravilo in app.url_map.iter_rules():
    if pravilo.endpoint == 'static':
        continue
    putanja = pravilo.rule.replace('<int:', '<').replace('<ime>', 'x.png')
    putanja = re.sub(r'<[^>]+>', '1', putanja)
    for metoda in sorted(pravilo.methods - {'HEAD', 'OPTIONS'}):
        odg = requests.request(metoda, f'http://127.0.0.1:5000{putanja}')
        if odg.status_code != 401:
            javne.append(f'{metoda} {pravilo.rule} -> {odg.status_code}')
print('Rute koje ne traže token:')
for j in javne:
    print('   ', j)

# ================= ČIŠĆENJE =================
print('\n=== ČIŠĆENJE')
if sio.connected:
    sio.disconnect()
o = requests.delete(f'{API}/korisnici/{kt_id}', headers=h(tokeni['admin']))
provera('admin briše KT korisnika (kaskadno sve)', o.status_code == 204, kratko(o))
provera('lokacija obrisana kaskadno', requests.get(f'{API}/lokacije/{lok_id}', headers=h(tokeni['admin'])).status_code == 404)
for naziv, p in [('profilna', profilna), ('lokacija', slika_lok), ('komentar', slika_kom)]:
    provera(f'slika ({naziv}) obrisana sa diska', p and requests.get(f'http://127.0.0.1:5000{p}').status_code == 404)
provera('stari token obrisanog 401', requests.get(f'{API}/auth/ja', headers=h(kt)).status_code == 401)

with app.app_context():
    obrisano = redis_klijent.delete(*[f'prijava:{vrsta}:{email}' for vrsta in ('promasaji', 'blokada')
                                      for email in (BLOK_EMAIL, 'marko@primer.rs', 'nepostoji@primer.rs')])
print(f'Obrisano Redis ključeva neuspešnih prijava: {obrisano}')

uspesnih = sum(1 for _, u, _ in rezultati if u)
print(f'\nUKUPNO: {uspesnih}/{len(rezultati)} OK')
sys.exit(0 if uspesnih == len(rezultati) else 1)
