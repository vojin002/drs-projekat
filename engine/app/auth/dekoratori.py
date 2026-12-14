from functools import wraps

from flask_jwt_extended import current_user, verify_jwt_in_request

from app.greske import ApiGreska


def uloga_potrebna(*uloge):
    """Dozvoljava pristup samo korisnicima sa jednom od datih uloga.

    Uloga se čita iz baze (current_user), ne iz claims-a, da bi promena uloge
    važila odmah, a ne tek posle isteka tokena.
    Bez tokena ili sa neispravnim tokenom: 401; pogrešna uloga: 403.
    """
    def dekorator(fn):
        @wraps(fn)
        def omotac(*args, **kwargs):
            verify_jwt_in_request()
            if current_user.uloga not in uloge:
                raise ApiGreska('Nemate dozvolu za ovu akciju.', 403)
            return fn(*args, **kwargs)
        return omotac
    return dekorator
