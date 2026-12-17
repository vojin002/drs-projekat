"""Pravljenje test slika u memoriji."""
import io

from PIL import Image


def napravi_sliku(format_slike='PNG', velicina=(20, 10), boja=(200, 30, 30), mod='RGB', **opcije) -> bytes:
    bafer = io.BytesIO()
    Image.new(mod, velicina, boja).save(bafer, format=format_slike, **opcije)
    return bafer.getvalue()


def fajl(podaci: bytes, ime='slika.png'):
    """Vrednost za multipart polje u Flask test klijentu."""
    return (io.BytesIO(podaci), ime)
