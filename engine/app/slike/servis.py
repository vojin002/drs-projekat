"""Zajednički modul za slike (profilne, lokacije, ulovi).

Upload: JPG, PNG ili WEBP, najviše 5 MB. Tip se određuje iz sadržaja (Pillow),
ne iz ekstenzije. Slika se ponovo kodira bez metapodataka (EXIF, GPS) i čuva u
UPLOAD_FOLDER pod nasumičnim imenom. U bazu ide samo putanja "/api/slike/<ime>".
"""
import io
import logging
import re
import uuid
import warnings
from pathlib import Path

from flask import current_app, request
from PIL import Image, ImageOps, UnidentifiedImageError

from app.greske import ApiGreska

log = logging.getLogger(__name__)

MAKS_BAJTOVA = 5 * 1024 * 1024
FORMATI = {'JPEG': 'jpg', 'PNG': 'png', 'WEBP': 'webp'}
PREFIKS = '/api/slike/'
_IME = re.compile(r'[0-9a-f]{32}\.(jpg|png|webp)')

PORUKA_OBAVEZNA = 'Slika je obavezna.'
PORUKA_PRAZNA = 'Fajl je prazan.'
PORUKA_NIJE_SLIKA = 'Fajl nije ispravna slika.'
PORUKA_FORMAT = 'Dozvoljeni formati: JPG, PNG, WEBP.'
PORUKA_PREVELIKA = 'Slika sme imati najviše 5 MB.'


def folder() -> Path:
    putanja = Path(current_app.config['UPLOAD_FOLDER'])
    putanja.mkdir(parents=True, exist_ok=True)
    return putanja


def ispravno_ime(ime: str) -> bool:
    return bool(ime) and _IME.fullmatch(ime) is not None


def _greska(poruka, polje, status=400):
    if status == 400:
        raise ApiGreska('Neispravni podaci.', 400, {polje: poruka})
    raise ApiGreska(poruka, status)


def fajl_iz_zahteva(polje='slika'):
    """Vraća fajl iz multipart/form-data zahteva ili baca 400."""
    fajl = request.files.get(polje)
    if fajl is None or not fajl.filename:
        _greska(PORUKA_OBAVEZNA, polje)
    return fajl


def _otvori(podaci: bytes, polje):
    """Otvara i proverava sliku. Vraća (slika, format)."""
    with warnings.catch_warnings():
        # Ogroman broj piksela u malom fajlu (decompression bomb) tretira se kao greška.
        warnings.simplefilter('error', Image.DecompressionBombWarning)
        try:
            with Image.open(io.BytesIO(podaci)) as provera:
                provera.verify()
            slika = Image.open(io.BytesIO(podaci))
            format_slike = slika.format
            if format_slike in FORMATI:
                slika.load()
        except (UnidentifiedImageError, Image.DecompressionBombError, Image.DecompressionBombWarning,
                OSError, SyntaxError, ValueError):
            _greska(PORUKA_NIJE_SLIKA, polje)
    if format_slike not in FORMATI:
        _greska(PORUKA_FORMAT, polje)
    return slika, format_slike


def _ocisti(slika: Image.Image, format_slike: str) -> Image.Image:
    """Primenjuje EXIF rotaciju, uklanja metapodatke i prilagođava mod formatu."""
    providna = 'A' in slika.mode or 'transparency' in slika.info
    slika = ImageOps.exif_transpose(slika)

    if format_slike == 'JPEG' and slika.mode not in ('RGB', 'L'):
        slika = slika.convert('RGB')
    elif format_slike == 'WEBP' and slika.mode not in ('RGB', 'RGBA'):
        slika = slika.convert('RGBA' if providna else 'RGB')
    elif format_slike == 'PNG' and slika.mode not in ('1', 'L', 'LA', 'P', 'RGB', 'RGBA', 'I', 'I;16'):
        slika = slika.convert('RGBA' if providna else 'RGB')

    # Čista kopija bez info/EXIF-a, da nijedan format ne prepiše metapodatke.
    cista = Image.new(slika.mode, slika.size)
    cista.paste(slika)
    if slika.mode == 'P':
        cista.putpalette(slika.getpalette())
        if 'transparency' in slika.info:
            cista.info['transparency'] = slika.info['transparency']
    return cista


def sacuvaj_sliku(fajl, polje='slika') -> str:
    """Proverava i čuva sliku. Vraća putanju za bazu: "/api/slike/<ime>"."""
    podaci = fajl.read(MAKS_BAJTOVA + 1)
    if not podaci:
        _greska(PORUKA_PRAZNA, polje)
    if len(podaci) > MAKS_BAJTOVA:
        _greska(PORUKA_PREVELIKA, polje, status=413)

    slika, format_slike = _otvori(podaci, polje)
    cista = _ocisti(slika, format_slike)

    ime = f'{uuid.uuid4().hex}.{FORMATI[format_slike]}'
    opcije = {'quality': 90} if format_slike in ('JPEG', 'WEBP') else {}
    cista.save(folder() / ime, format=format_slike, **opcije)
    return PREFIKS + ime


def obrisi_sliku(putanja) -> None:
    """Briše sliku sa diska. Tuđe ili neispravne putanje i nepostojeći fajl se ignorišu."""
    if not putanja or not putanja.startswith(PREFIKS):
        return
    ime = putanja[len(PREFIKS):]
    if not ispravno_ime(ime):
        return
    try:
        (folder() / ime).unlink(missing_ok=True)
    except OSError:
        log.exception('Slika %s nije obrisana', ime)
