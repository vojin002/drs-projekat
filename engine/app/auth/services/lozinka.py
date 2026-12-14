import bcrypt


def hesiraj_lozinku(lozinka: str) -> str:
    return bcrypt.hashpw(lozinka.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')


def proveri_lozinku(lozinka: str, hes: str) -> bool:
    try:
        return bcrypt.checkpw(lozinka.encode('utf-8'), hes.encode('utf-8'))
    except ValueError:
        # Neispravan hes ili lozinka duža od 72 bajta.
        return False
