# Baza podataka

MySQL 8.4, šema `ribolov`, charset `utf8mb4`, collation `utf8mb4_0900_ai_ci`.
Modeli su u `engine/app/models/`, a migracije u `engine/migrations/`.

| Fajl | Sadržaj |
|---|---|
| `ribolov.sql` | struktura tabela izvezena iz baze (samo za pregled) |
| `ribolov.mwb`, `baza_ribolov.png` | MySQL Workbench model i ER dijagram |

## Pravljenje i punjenje baze

Iz korena repoa `docker compose up -d`, zatim iz `engine/`:

```
pipenv run flask db upgrade
pipenv run flask seed
```

`seed` se može pokrenuti više puta: dodaje ono čega nema, a postojeće redove ne briše.
Jedini izuzetak: lokaciji koja nema `koraci_tehnika` upisuje tehniku, jer je API sada traži.
Svi test nalozi imaju lozinku `lozinka123` (admin: `admin@primer.rs`, autor: `marko@primer.rs`,
ribolovac: `petar@primer.rs`).

## Tabele

| Tabela | Šta čuva |
|---|---|
| `korisnik` | nalozi; uloga, lični podaci, heš lozinke |
| `zahtev_za_ulogu` | zahtevi za ulogu autora i odluke admina |
| `lokacija` | ribolovne lokacije |
| `riba`, `oznaka` | šifarnici vrsta riba i dodatnih oznaka |
| `pripada_lokaciji` | ciljne ribe lokacije (M:N) |
| `dodatno_oznacava` | oznake lokacije (M:N) |
| `ocena` | ocena korisnika za lokaciju |
| `omiljena` | omiljene lokacije korisnika |
| `pracenje` | lokacije koje korisnik prati |
| `komentar` | komentari na lokaciji |
| `dnevnik_ulova` | zabeleženi ulovi |

## ENUM vrednosti

| Kolona | Vrednosti |
|---|---|
| `korisnik.uloga` | `ribolovac` (podrazumevano), `admin`, `autor` |
| `korisnik.pol` | `musko`, `zensko`, `nesto_drugo` |
| `lokacija.tip_vode` | `reka`, `jezero`, `more`, `kanal`, `sljuncara` |
| `lokacija.preporucena_sezona` | `prolece`, `leto`, `jesen`, `zima`, `cela_godina` |
| `lokacija.doba_dana` | `jutro`, `dan`, `vece`, `noc` |
| `lokacija.tezina_ribolova` | `pocetnik`, `srednji`, `napredni` |
| `zahtev_za_ulogu.zahtev_status` | `na_cekanju` (podrazumevano), `odobren`, `odbijen` |

## Ograničenja

**CHECK**
- `lokacija`: širina od -90 do 90, dužina od -180 do 180, broj ribolovaca i trajanje izleta veći od 0
- `ocena.vrednost`: od 1 do 5
- `dnevnik_ulova`: težina i dužina veće od 0

**UNIQUE**
- `korisnik.email`, `riba.vrsta`, `oznaka.vrsta`
- jedan red po paru: `ocena`, `omiljena`, `pracenje` (korisnik, lokacija),
  `pripada_lokaciji` (riba, lokacija), `dodatno_oznacava` (lokacija, oznaka)

## Pravila brisanja

| Briše se | Posledica |
|---|---|
| korisnik | CASCADE: njegove lokacije, zahtevi, ocene, omiljene, praćenja, komentari i ulovi |
| lokacija | CASCADE: njene ribe i oznake (veze), ocene, omiljene, praćenja, komentari i ulovi |
| riba ili oznaka | RESTRICT: ne može dok se koristi |
| admin koji je odlučio o zahtevu | SET NULL: zahtev ostaje, `id_admina` postaje NULL |

Pravila su proverena testovima u `engine/tests/test_brisanje.py`.
Baza ne briše fajlove slika sa diska, to mora da uradi aplikacija.

## Zašto ovako

- **Nema tabele za prognozu i ocenu povoljnosti:** podaci dolaze sa spoljnog API-ja i kratko važe, pa idu u Redis sa TTL-om.
- **Nema tabele za stranicu autora:** broj lokacija, prosečna ocena i najveći ulov računaju se upitom.
- **Neuspešne prijave i opozvani tokeni** su u Redis-u, jer sami ističu.
- **Riba i oznaka su tabele, a ne ENUM:** spisak se širi kroz podatke, bez migracije, a izveštaj o najčešćoj ribi traži dosledne vrednosti.
- **CASCADE:** admin mora moći da obriše nalog, a lokacija bez autora nema ko da održava.
- **DECIMAL umesto FLOAT:** tačne vrednosti za koordinate i za poređenje rekordnih ulova.
- **Kućni broj je tekst:** postoje brojevi kao `12a` i `bb`.
- **`datum_ulova` nema podrazumevanu vrednost:** datum bira korisnik, pa zaboravljen datum treba da bude greška.

## Šta baza ne proverava (mora aplikacija)

- autor ne sme da oceni svoju lokaciju
- nova ocena istog korisnika je izmena postojećeg reda
- korisnik ne sme imati dva zahteva `na_cekanju`
- `razlog_odbijanja` je obavezan za odbijen zahtev
- `datum_ulova` ne sme biti u budućnosti
- lokaciju menja i briše samo njen autor, a novu pravi samo korisnik sa ulogom `autor`
