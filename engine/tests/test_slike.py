import io

import pytest
from PIL import ExifTags, Image

from app.slike import servis
from app.slike.servis import MAKS_BAJTOVA, obrisi_sliku
from tests.slike_alat import fajl, napravi_sliku

UPLOAD = '/api/test/slika'
IME = r'/api/slike/[0-9a-f]{32}\.'


def otpremi(client, podaci, ime='slika.png', polje='slika'):
    return client.post(UPLOAD, data={polje: fajl(podaci, ime)}, content_type='multipart/form-data')


def sacuvan_fajl(upload_folder, putanja):
    return upload_folder / putanja.rsplit('/', 1)[1]


def ocekuj_gresku_slike(odg, poruka):
    assert odg.status_code == 400, odg.get_json()
    assert odg.get_json() == {'error': 'Neispravni podaci.', 'fields': {'slika': poruka}}


# ---------- uspešan upload ----------

@pytest.mark.parametrize('format_slike,ekstenzija', [('JPEG', 'jpg'), ('PNG', 'png'), ('WEBP', 'webp')])
def test_dozvoljeni_formati(client, upload_folder, format_slike, ekstenzija):
    odg = otpremi(client, napravi_sliku(format_slike), f'slika.{ekstenzija}')
    assert odg.status_code == 201
    putanja = odg.get_json()['putanja']
    assert putanja.startswith('/api/slike/') and putanja.endswith(f'.{ekstenzija}')

    with Image.open(sacuvan_fajl(upload_folder, putanja)) as slika:
        assert slika.format == format_slike
        assert slika.size == (20, 10)


def test_ime_je_nasumicno_a_ne_ime_od_klijenta(client):
    prva = otpremi(client, napravi_sliku(), 'moja-slika.png').get_json()['putanja']
    druga = otpremi(client, napravi_sliku(), 'moja-slika.png').get_json()['putanja']
    assert prva != druga
    assert 'moja-slika' not in prva


def test_ekstenzija_po_sadrzaju_ne_po_imenu(client):
    # Pravi JPEG poslat kao .png čuva se kao .jpg
    putanja = otpremi(client, napravi_sliku('JPEG'), 'slika.png').get_json()['putanja']
    assert putanja.endswith('.jpg')


def test_png_sa_providnoscu(client, upload_folder):
    podaci = napravi_sliku('PNG', mod='RGBA', boja=(0, 0, 0, 0))
    putanja = otpremi(client, podaci).get_json()['putanja']
    with Image.open(sacuvan_fajl(upload_folder, putanja)) as slika:
        assert slika.mode == 'RGBA'


def test_png_sa_paletom(client, upload_folder):
    podaci = napravi_sliku('PNG', mod='P', boja=3)
    assert otpremi(client, podaci).status_code == 201


def test_exif_i_gps_se_uklanjaju(client, upload_folder):
    exif = Image.Exif()
    exif[ExifTags.Base.Make] = 'Kamera'
    gps = exif.get_ifd(ExifTags.IFD.GPSInfo)
    gps[ExifTags.GPS.GPSLatitudeRef] = 'N'
    gps[ExifTags.GPS.GPSLatitude] = (44.0, 49.0, 12.0)
    podaci = napravi_sliku('JPEG', exif=exif)
    with Image.open(io.BytesIO(podaci)) as original:
        assert original.getexif()  # provera da test slika zaista ima EXIF

    putanja = otpremi(client, podaci, 'slika.jpg').get_json()['putanja']
    with Image.open(sacuvan_fajl(upload_folder, putanja)) as slika:
        assert not slika.getexif()
        assert 'exif' not in slika.info


def test_exif_rotacija_se_primenjuje(client, upload_folder):
    exif = Image.Exif()
    exif[ExifTags.Base.Orientation] = 6  # rotirano za 90°
    podaci = napravi_sliku('JPEG', velicina=(20, 10), exif=exif)

    putanja = otpremi(client, podaci, 'slika.jpg').get_json()['putanja']
    with Image.open(sacuvan_fajl(upload_folder, putanja)) as slika:
        assert slika.size == (10, 20)


def test_dodati_sadrzaj_iza_slike_se_uklanja(client, upload_folder):
    podaci = napravi_sliku('PNG') + b'<?php echo "skriveno"; ?>'
    putanja = otpremi(client, podaci).get_json()['putanja']
    assert b'skriveno' not in sacuvan_fajl(upload_folder, putanja).read_bytes()


# ---------- pogrešan unos ----------

def test_bez_fajla(client):
    odg = client.post(UPLOAD, data={}, content_type='multipart/form-data')
    ocekuj_gresku_slike(odg, 'Slika je obavezna.')


def test_fajl_u_pogresnom_polju(client):
    ocekuj_gresku_slike(otpremi(client, napravi_sliku(), polje='fotografija'), 'Slika je obavezna.')


def test_fajl_bez_imena(client):
    ocekuj_gresku_slike(otpremi(client, napravi_sliku(), ime=''), 'Slika je obavezna.')


def test_zahtev_nije_multipart(client):
    odg = client.post(UPLOAD, json={'slika': 'abc'})
    ocekuj_gresku_slike(odg, 'Slika je obavezna.')


def test_prazan_fajl(client):
    ocekuj_gresku_slike(otpremi(client, b''), 'Fajl je prazan.')


def test_tekst_sa_png_ekstenzijom(client, upload_folder):
    ocekuj_gresku_slike(otpremi(client, b'ovo nije slika, samo tekst', 'lazna.png'), 'Fajl nije ispravna slika.')
    assert not upload_folder.exists() or not any(upload_folder.iterdir())


def test_ostecena_slika(client):
    podaci = napravi_sliku('PNG')
    ocekuj_gresku_slike(otpremi(client, podaci[: len(podaci) // 2]), 'Fajl nije ispravna slika.')


@pytest.mark.parametrize('format_slike,ime', [('GIF', 'slika.gif'), ('BMP', 'slika.bmp'), ('TIFF', 'slika.tiff')])
def test_nedozvoljen_format(client, format_slike, ime):
    ocekuj_gresku_slike(otpremi(client, napravi_sliku(format_slike), ime), 'Dozvoljeni formati: JPG, PNG, WEBP.')


def test_gif_preimenovan_u_png(client):
    ocekuj_gresku_slike(otpremi(client, napravi_sliku('GIF'), 'slika.png'), 'Dozvoljeni formati: JPG, PNG, WEBP.')


def test_decompression_bomb(client, monkeypatch):
    monkeypatch.setattr(Image, 'MAX_IMAGE_PIXELS', 100)
    ocekuj_gresku_slike(otpremi(client, napravi_sliku(velicina=(20, 10))), 'Fajl nije ispravna slika.')


# ---------- veličina ----------

def _png_tacne_velicine(velicina):
    podaci = napravi_sliku('PNG')
    return podaci + b'\0' * (velicina - len(podaci))  # PNG ignoriše bajtove iza IEND


def test_tacno_5_mb_prolazi(client):
    assert otpremi(client, _png_tacne_velicine(MAKS_BAJTOVA)).status_code == 201


def test_5_mb_i_jedan_bajt_413(client, upload_folder):
    odg = otpremi(client, _png_tacne_velicine(MAKS_BAJTOVA + 1))
    assert odg.status_code == 413
    assert odg.get_json() == {'error': 'Slika sme imati najviše 5 MB.'}
    assert not upload_folder.exists() or not any(upload_folder.iterdir())


def test_zahtev_preko_6_mb_413(client):
    odg = otpremi(client, _png_tacne_velicine(7 * 1024 * 1024))
    assert odg.status_code == 413
    assert odg.get_json() == {'error': 'Zahtev je prevelik.'}


# ---------- prikaz ----------

def test_prikaz_slike(client):
    putanja = otpremi(client, napravi_sliku('PNG')).get_json()['putanja']
    odg = client.get(putanja)
    assert odg.status_code == 200
    assert odg.mimetype == 'image/png'
    assert odg.headers['X-Content-Type-Options'] == 'nosniff'
    with Image.open(io.BytesIO(odg.data)) as slika:
        assert slika.format == 'PNG'


def test_prikaz_je_javan(client):
    putanja = otpremi(client, napravi_sliku('JPEG'), 'a.jpg').get_json()['putanja']
    odg = client.get(putanja)  # bez Authorization zaglavlja
    assert odg.status_code == 200
    assert odg.mimetype == 'image/jpeg'


def test_prikaz_nepostojece_slike_404(client):
    odg = client.get('/api/slike/' + 'a' * 32 + '.png')
    assert odg.status_code == 404
    assert set(odg.get_json()) == {'error'}


@pytest.mark.parametrize('putanja', [
    '/api/slike/..%2F..%2Fapp%2Fconfig.py',
    '/api/slike/../config.py',
    '/api/slike/..%5Cconfig.py',
    '/api/slike/%2Fetc%2Fpasswd',
    '/api/slike/config.py',
    '/api/slike/' + 'A' * 32 + '.png',
    '/api/slike/' + 'a' * 32 + '.gif',
    '/api/slike/' + 'a' * 31 + '.png',
    '/api/slike/' + 'a' * 32 + '.png.exe',
])
def test_prikaz_odbija_neispravna_imena(client, putanja):
    odg = client.get(putanja)
    assert odg.status_code == 404
    assert set(odg.get_json()) == {'error'}


def test_fajl_van_formata_imena_se_ne_servira(client, upload_folder):
    upload_folder.mkdir(parents=True, exist_ok=True)
    (upload_folder / 'tajna.png').write_bytes(napravi_sliku())
    assert client.get('/api/slike/tajna.png').status_code == 404


# ---------- brisanje ----------

def test_brisanje_slike(client, upload_folder):
    putanja = otpremi(client, napravi_sliku()).get_json()['putanja']
    assert sacuvan_fajl(upload_folder, putanja).exists()
    obrisi_sliku(putanja)
    assert not sacuvan_fajl(upload_folder, putanja).exists()
    assert client.get(putanja).status_code == 404


@pytest.mark.parametrize('putanja', [None, '', '/api/slike/' + 'b' * 32 + '.png', 'https://primer.rs/slika.png'])
def test_brisanje_bez_greske_za_nepostojece_i_tudje(putanja):
    obrisi_sliku(putanja)


def test_brisanje_ne_izlazi_iz_foldera(upload_folder, tmp_path):
    van = tmp_path / 'van.png'
    van.write_bytes(b'x')
    obrisi_sliku('/api/slike/../van.png')
    assert van.exists()


def test_folder_se_pravi_ako_ne_postoji(client, upload_folder):
    assert not upload_folder.exists()
    assert otpremi(client, napravi_sliku()).status_code == 201
    assert upload_folder.is_dir()


def test_ispravno_ime():
    assert servis.ispravno_ime('0123456789abcdef0123456789abcdef.webp')
    assert not servis.ispravno_ime('../0123456789abcdef0123456789abcdef.webp')
    assert not servis.ispravno_ime('')
