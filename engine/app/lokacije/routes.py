from flask import jsonify, request
from flask_jwt_extended import current_user, jwt_required

from app.auth.dekoratori import uloga_potrebna
from app.greske import ApiGreska
from app.models.enums import Uloga
from app.slike.servis import fajl_iz_zahteva
from . import lokacije_bp
from .sema import KomentarSema, LokacijaSema, OcenaSema, StranicenjeSema, UlovSema
from .services.komentar import (
    lista_komentara,
    nadji_komentar,
    napravi_komentar,
    postavi_sliku_komentara,
    prikaz_komentara,
    proveri_autora_komentara,
)
from .services.lokacija import (
    detalji_lokacije,
    izmeni_lokaciju,
    lista_lokacija,
    lista_omiljenih,
    nadji_lokaciju,
    napravi_lokaciju,
    obrisi_lokaciju,
    postavi_sliku,
    proveri_vlasnika,
    ukloni_sliku,
)
from .services.ocena import moja_ocena, oceni_lokaciju, prosek_ocena, proveri_da_nije_autor
from .services.ulov import (
    izmeni_ulov,
    lista_ulova,
    moji_ulovi,
    nadji_ulov,
    napravi_ulov,
    obrisi_ulov,
    postavi_sliku_ulova,
    prikaz_ulova,
    proveri_vlasnika_ulova,
    ukloni_sliku_ulova,
)
from .services.popularne import popularne_lokacije
from .services.omiljena import broj_omiljenih, dodaj_u_omiljene, je_omiljena, ukloni_iz_omiljenih


def _json_telo():
    """Telo zahteva kao JSON. Ako nije JSON: 400, isto kao u ostalim modulima."""
    telo = request.get_json(silent=True)
    if telo is None:
        raise ApiGreska('Telo zahteva mora biti JSON.', 400)
    return telo


@lokacije_bp.post('')
@uloga_potrebna(Uloga.AUTOR)
def dodaj_lokaciju():
    """Autor objavljuje novu lokaciju."""
    # Neispravni podaci bacaju ValidationError, koji greske.py pretvara u 400.
    podaci = LokacijaSema().load(_json_telo())

    # Autor se uzima iz tokena, nikad iz zahteva.
    lokacija = napravi_lokaciju(podaci, current_user)

    return jsonify(detalji_lokacije(lokacija)), 201


@lokacije_bp.get('')
@jwt_required()
def prikazi_listu():
    """Lista lokacija po stranicama: ?stranica=1&po_stranici=20"""
    parametri = StranicenjeSema().load(request.args.to_dict())
    return jsonify(lista_lokacija(**parametri))


@lokacije_bp.get('/popularne')
@jwt_required()
def prikazi_popularne():
    """Najpopularnijih 10 lokacija (po oceni, pa po broju omiljenih). Čita se iz Redis keša."""
    return jsonify({'lokacije': popularne_lokacije()})


@lokacije_bp.get('/<int:id_lokacije>')
@jwt_required()
def prikazi_lokaciju(id_lokacije):
    """Detalji jedne lokacije. Dostupno svakom prijavljenom korisniku."""
    return jsonify(detalji_lokacije(nadji_lokaciju(id_lokacije)))


@lokacije_bp.put('/<int:id_lokacije>')
@uloga_potrebna(Uloga.AUTOR)
def izmeni(id_lokacije):
    """Autor menja svoju lokaciju. Šalju se svi podaci, kao pri dodavanju."""
    lokacija = nadji_lokaciju(id_lokacije)
    # Prvo vlasništvo, pa validacija: tuđu lokaciju ne menja ni ispravan zahtev.
    proveri_vlasnika(lokacija, current_user)
    podaci = LokacijaSema().load(_json_telo())

    return jsonify(detalji_lokacije(izmeni_lokaciju(lokacija, podaci)))


@lokacije_bp.delete('/<int:id_lokacije>')
@uloga_potrebna(Uloga.AUTOR)
def obrisi(id_lokacije):
    """Autor briše svoju lokaciju."""
    lokacija = nadji_lokaciju(id_lokacije)
    proveri_vlasnika(lokacija, current_user)
    obrisi_lokaciju(lokacija)

    return '', 204  # uspešno, bez sadržaja


@lokacije_bp.put('/<int:id_lokacije>/slika')
@uloga_potrebna(Uloga.AUTOR)
def promeni_sliku(id_lokacije):
    """Autor postavlja ili zamenjuje sliku lokacije. multipart/form-data sa poljem "slika"."""
    lokacija = nadji_lokaciju(id_lokacije)
    proveri_vlasnika(lokacija, current_user)

    return jsonify(detalji_lokacije(postavi_sliku(lokacija, fajl_iz_zahteva())))


@lokacije_bp.delete('/<int:id_lokacije>/slika')
@uloga_potrebna(Uloga.AUTOR)
def obrisi_sliku_lokacije(id_lokacije):
    """Autor uklanja sliku lokacije."""
    lokacija = nadji_lokaciju(id_lokacije)
    proveri_vlasnika(lokacija, current_user)

    return jsonify(detalji_lokacije(ukloni_sliku(lokacija)))


@lokacije_bp.post('/<int:id_lokacije>/komentari')
@jwt_required()
def dodaj_komentar(id_lokacije):
    """Svaki prijavljeni korisnik može da komentariše lokaciju."""
    lokacija = nadji_lokaciju(id_lokacije)
    podaci = KomentarSema().load(_json_telo())
    komentar = napravi_komentar(podaci, lokacija, current_user)

    return jsonify(prikaz_komentara(komentar, current_user)), 201


@lokacije_bp.get('/<int:id_lokacije>/komentari')
@jwt_required()
def prikazi_komentare(id_lokacije):
    """Komentari na lokaciju po stranicama: ?stranica=1&po_stranici=20"""
    lokacija = nadji_lokaciju(id_lokacije)
    parametri = StranicenjeSema().load(request.args.to_dict())
    return jsonify(lista_komentara(lokacija, **parametri))


@lokacije_bp.put('/<int:id_lokacije>/komentari/<int:id_komentara>/slika')
@jwt_required()
def promeni_sliku_komentara(id_lokacije, id_komentara):
    """Autor komentara dodaje ili zamenjuje sliku ulova. multipart/form-data sa poljem "slika"."""
    komentar = nadji_komentar(nadji_lokaciju(id_lokacije), id_komentara)
    proveri_autora_komentara(komentar, current_user)
    postavi_sliku_komentara(komentar, fajl_iz_zahteva())

    return jsonify(prikaz_komentara(komentar, current_user))


@lokacije_bp.put('/<int:id_lokacije>/ocena')
@jwt_required()
def oceni(id_lokacije):
    """Korisnik ocenjuje tuđu lokaciju od 1 do 5. Ponovno slanje menja njegovu ocenu."""
    lokacija = nadji_lokaciju(id_lokacije)
    proveri_da_nije_autor(lokacija, current_user)
    ocena = OcenaSema().load(_json_telo())['ocena']
    oceni_lokaciju(lokacija, current_user, ocena)

    return jsonify({'ocena': ocena, **prosek_ocena(lokacija.id)})


@lokacije_bp.get('/omiljene')
@jwt_required()
def prikazi_omiljene():
    """Moje omiljene lokacije po stranicama: ?stranica=1&po_stranici=20"""
    parametri = StranicenjeSema().load(request.args.to_dict())
    return jsonify(lista_omiljenih(current_user, **parametri))


@lokacije_bp.put('/<int:id_lokacije>/omiljena')
@jwt_required()
def dodaj_omiljenu(id_lokacije):
    """Dodaje lokaciju u moje omiljene. Telo zahteva nije potrebno."""
    lokacija = nadji_lokaciju(id_lokacije)
    dodaj_u_omiljene(lokacija, current_user)

    return jsonify({'omiljena': True, 'broj_omiljenih': broj_omiljenih(lokacija.id)})


@lokacije_bp.delete('/<int:id_lokacije>/omiljena')
@jwt_required()
def ukloni_omiljenu(id_lokacije):
    """Uklanja lokaciju iz mojih omiljenih."""
    lokacija = nadji_lokaciju(id_lokacije)
    ukloni_iz_omiljenih(lokacija, current_user)

    return jsonify({'omiljena': False, 'broj_omiljenih': broj_omiljenih(lokacija.id)})


@lokacije_bp.get('/<int:id_lokacije>/moje')
@jwt_required()
def moje_za_lokaciju(id_lokacije):
    """Šta je prijavljeni korisnik uradio sa lokacijom: njegova ocena i da li mu je omiljena.
    Odvojeno od detalja, da detalji budu isti za sve korisnike."""
    lokacija = nadji_lokaciju(id_lokacije)
    return jsonify({
        'ocena': moja_ocena(lokacija, current_user),
        'omiljena': je_omiljena(lokacija, current_user),
    })


@lokacije_bp.post('/<int:id_lokacije>/ulovi')
@jwt_required()
def dodaj_ulov(id_lokacije):
    """Svaki prijavljeni korisnik beleži svoj ulov na lokaciji."""
    lokacija = nadji_lokaciju(id_lokacije)
    podaci = UlovSema().load(_json_telo())
    ulov = napravi_ulov(podaci, lokacija, current_user)

    return jsonify(prikaz_ulova(ulov)), 201


@lokacije_bp.get('/<int:id_lokacije>/ulovi')
@jwt_required()
def prikazi_ulove(id_lokacije):
    """Ulovi na lokaciji po stranicama: ?stranica=1&po_stranici=20"""
    lokacija = nadji_lokaciju(id_lokacije)
    parametri = StranicenjeSema().load(request.args.to_dict())
    return jsonify(lista_ulova(lokacija, **parametri))


@lokacije_bp.get('/moji-ulovi')
@jwt_required()
def prikazi_moje_ulove():
    """Moji ulovi sa svih lokacija po stranicama: ?stranica=1&po_stranici=20"""
    parametri = StranicenjeSema().load(request.args.to_dict())
    return jsonify(moji_ulovi(current_user, **parametri))


@lokacije_bp.put('/<int:id_lokacije>/ulovi/<int:id_ulova>')
@jwt_required()
def izmeni_moj_ulov(id_lokacije, id_ulova):
    """Menja svoj ulov. Šalju se svi podaci, kao pri dodavanju."""
    ulov = nadji_ulov(nadji_lokaciju(id_lokacije), id_ulova)
    # Prvo vlasništvo, pa validacija: tuđ ulov ne menja ni ispravan zahtev.
    proveri_vlasnika_ulova(ulov, current_user)
    podaci = UlovSema().load(_json_telo())

    return jsonify(prikaz_ulova(izmeni_ulov(ulov, podaci)))


@lokacije_bp.delete('/<int:id_lokacije>/ulovi/<int:id_ulova>')
@jwt_required()
def obrisi_moj_ulov(id_lokacije, id_ulova):
    """Briše svoj ulov."""
    ulov = nadji_ulov(nadji_lokaciju(id_lokacije), id_ulova)
    proveri_vlasnika_ulova(ulov, current_user)
    obrisi_ulov(ulov)

    return '', 204  # uspešno, bez sadržaja


@lokacije_bp.put('/<int:id_lokacije>/ulovi/<int:id_ulova>/slika')
@jwt_required()
def promeni_sliku_ulova(id_lokacije, id_ulova):
    """Postavlja ili zamenjuje sliku svog ulova. multipart/form-data sa poljem "slika"."""
    ulov = nadji_ulov(nadji_lokaciju(id_lokacije), id_ulova)
    proveri_vlasnika_ulova(ulov, current_user)

    return jsonify(prikaz_ulova(postavi_sliku_ulova(ulov, fajl_iz_zahteva())))


@lokacije_bp.delete('/<int:id_lokacije>/ulovi/<int:id_ulova>/slika')
@jwt_required()
def obrisi_sliku_ulova(id_lokacije, id_ulova):
    """Uklanja sliku svog ulova."""
    ulov = nadji_ulov(nadji_lokaciju(id_lokacije), id_ulova)
    proveri_vlasnika_ulova(ulov, current_user)

    return jsonify(prikaz_ulova(ukloni_sliku_ulova(ulov)))
