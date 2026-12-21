# drs-projekat
Projekat iz predmeta Distribuirani računarski sistemi: platforma za razmenu ribolovnih lokacija i ulova.

- `engine/`: Flask backend (MySQL, Redis, JWT, WebSocket)
- `frontend/`: React + Vite klijent
- `docker-compose.yml`: MySQL (port 3307) i Redis (port 6379) za lokalni rad

## Prvo pokretanje

Potrebno: Docker (sa Compose-om), Python 3.14, pipenv i Node.js 24 (verzija je u `frontend/.nvmrc`).
Komande rade u PowerShell-u (5.1 i 7) i u bash-u.

### 1. MySQL i Redis

U korenu repoa napravi `.env` iz primera i upiši svoje vrednosti (lozinke za MySQL):

```
cp .env.example .env
docker compose up -d
docker compose ps
```

Oba kontejnera treba da budu `healthy`. Provera Redis-a: `docker compose exec redis redis-cli ping` vraća `PONG`.

### 2. engine/.env

```
cd engine
cp .env.example .env
```

U `engine/.env` popuni:

- `DATABASE_URL` i `TEST_DATABASE_URL`: korisnik i lozinka moraju biti isti kao `MYSQL_USER` i `MYSQL_PASSWORD`
  u `.env` u korenu repoa.
- `JWT_SECRET_KEY`: dug nasumičan string. Generiši ga ovako i nalepi rezultat (64 heksadecimalna znaka):

  ```
  python -c "import secrets; print(secrets.token_hex(32))"
  ```

- Slanje mejlova preko Gmail-a:
  - `MAIL_SERVER=smtp.gmail.com`, `MAIL_PORT=587`, `MAIL_USE_TLS=true`
  - `MAIL_USERNAME` i `MAIL_DEFAULT_SENDER`: tvoja Gmail adresa
  - `MAIL_PASSWORD`: **App Password**, ne obična lozinka naloga. Pravi se na Google nalogu: Security →
    uključi 2-Step Verification → App passwords → napravi novu lozinku i nalepi njenih 16 znakova (bez razmaka).
- `FLASK_DEBUG`: `1` uključuje debug režim (automatsko ponovno učitavanje, detalji grešaka); podrazumevano je isključen.

`engine/.env` je u `.gitignore`. Tajne nikad ne idu u repo.

### 3. Engine

Sve `pipenv` komande se pokreću **iz `engine/`**:

```
pipenv install --dev
pipenv run flask db upgrade
pipenv run flask seed
pipenv run flask run
```

Engine radi na `http://localhost:5000`. Provera: `GET http://localhost:5000/api/health` vraća
`{"status": "ok", "baza": "ok", "redis": "ok"}`.

`flask seed` puni bazu test podacima (ribe, oznake, lokacije, ocene, komentari...). Može se pokrenuti više puta:
dodaje samo ono čega nema. Svi seed nalozi imaju lozinku `lozinka123`:

| Uloga | Nalozi |
|---|---|
| admin | `admin@primer.rs` |
| autor | `marko@primer.rs`, `jelena@primer.rs`, `nikola@primer.rs`, `milica@primer.rs`, `stefan@primer.rs`, `ivana@primer.rs` |
| ribolovac | `petar@primer.rs`, `sara@primer.rs`, `luka@primer.rs`, `maja@primer.rs` |

Provera slanja mejlova (šalje jedan pravi mejl na zadatu adresu):

```
pipenv run flask test-mejl tvoja.adresa@gmail.com
```

### 4. Frontend

U novom terminalu, iz korena repoa:

```
cd frontend
npm ci
npm run dev
```

Klijent radi na `http://localhost:5173`. Ta adresa mora biti ista kao `CLIENT_URL` u `engine/.env` (zbog CORS-a i WebSocket-a).

### Gašenje

`docker compose down` gasi kontejnere; podaci ostaju u volume-u `mysql_data`. `docker compose down -v` briše i podatke.

## Testovi

Testovi koriste posebnu bazu `ribolov_test` (ime mora da se završava na `_test`, inače testovi odbijaju da se pokrenu)
i nikad ne diraju razvojnu bazu. Redis se u testovima zamenjuje lažnim, a mejlovi se ne šalju.

1. U `engine/.env` postavi `TEST_DATABASE_URL`:

   ```
   TEST_DATABASE_URL=mysql+pymysql://KORISNIK:LOZINKA@localhost:3307/ribolov_test
   ```

2. Baza `ribolov_test` se pravi sama skriptom `docker/mysql-init/01-test-baza.sh`, ali **samo na novom volumenu**
   (prvi `docker compose up -d`). Ako je volumen `mysql_data` napravljen ranije, pokreni jednom iz korena repoa:

   ```
   docker compose exec mysql sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" -e "CREATE DATABASE IF NOT EXISTS ribolov_test; GRANT ALL PRIVILEGES ON ribolov_test.* TO \"$MYSQL_USER\"@\"%\";"'
   ```

3. Iz `engine/`:

   ```
   pipenv run pytest
   ```

Šema test baze se pravi migracijama na početku svakog pokretanja.

## Brisanje korisnika (admin)

Admin briše nalog preko `DELETE /api/korisnici/<id>`. Brisanje je trajno i povlači sve što je vezano za korisnika:

- **Brisanje autora briše i sve njegove lokacije**, a sa njima i sve ocene, omiljene, praćenja, komentare i ulove
  drugih korisnika na tim lokacijama.
- Brišu se i korisnikovi zahtevi za ulogu, ocene, omiljene, praćenja, komentari i ulovi na tuđim lokacijama.
- Sa diska se brišu sve slike čiji redovi nestaju: profilna slika, slike lokacija, slike iz komentara i ulova.
- Stari token obrisanog korisnika odmah prestaje da važi (401).
- Admin ne može da obriše sopstveni nalog ni nalog drugog administratora.

Pravila brisanja u bazi opisana su u `docs/baza/README.md`.
