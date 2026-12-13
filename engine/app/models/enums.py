from enum import Enum

class Uloga(Enum):
    RIBOLOVAC = 'ribolovac'
    ADMIN = 'admin'
    AUTOR = 'autor'

class Pol(Enum):
    MUSKO = 'musko'
    ZENSKO = 'zensko'
    NESTO_DRUGO = 'nesto_drugo'

class TipVode(Enum):
    REKA = 'reka'
    JEZERO = 'jezero'
    MORE = 'more'
    KANAL = 'kanal'
    SLJUNCARA = 'sljuncara'
    
class PreporucenaSezona(Enum):
    PROLECE = 'prolece'
    LETO = 'leto'
    JESEN = 'jesen'
    ZIMA = 'zima'
    CELA_GODINA = 'cela_godina'

class DobaDana(Enum):
    JUTRO = 'jutro'
    DAN = 'dan'
    VECE = 'vece'
    NOC = 'noc'

class TezinaRibolova(Enum):
    POCETNIK = 'pocetnik'
    SREDNJI = 'srednji'
    NAPREDNI = 'napredni'

class ZahtevStatus(Enum):
    NA_CEKANJU = 'na_cekanju'
    ODOBREN = 'odobren'
    ODBIJEN = 'odbijen'

