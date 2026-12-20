# drs-projekat
Projekat iz predmeta Distribuirani računarski sistemi


## Pokretanje lokalno

Potrebno: Docker (sa Compose-om), Python 3.14 i pipenv. Komande rade u PowerShell-u (5.1 i 7) i u bash-u.

1. U korenu repoa napravi `.env` iz primera i upiši svoje vrednosti:

   ```
   cp .env.example .env
   ```

2. Podigni MySQL (port 3307) i Redis (port 6379):

   ```
   docker compose up -d
   docker compose ps
   ```

   Provera Redis-a: `docker compose exec redis redis-cli ping` vraća `PONG`.

3. U `engine/` napravi `.env` iz primera:

   ```
   cd engine
   cp .env.example .env
   ```

   Korisnik i lozinka u `DATABASE_URL` u `engine/.env` moraju biti isti kao `MYSQL_USER` i `MYSQL_PASSWORD` u `.env` u korenu repoa.

4. Instaliraj zavisnosti:

   ```
   pipenv install
   ```

5. Primeni migracije (radi tek kada migracije budu dodate u repo):

   ```
   pipenv run flask db upgrade
   ```

6. Pokreni engine:

   ```
   pipenv run flask run
   ```

Gašenje kontejnera: `docker compose down` (podaci ostaju u volume-u `mysql_data`; `docker compose down -v` ih briše).

## Brisanje korisnika (admin)

Admin briše nalog preko `DELETE /api/korisnici/<id>`. Brisanje je trajno i povlači sve što je vezano za korisnika:

- **Brisanje autora briše i sve njegove lokacije**, a sa njima i sve ocene, omiljene, praćenja, komentare i ulove
  drugih korisnika na tim lokacijama.
- Brišu se i korisnikovi zahtevi za ulogu, ocene, omiljene, praćenja, komentari i ulovi na tuđim lokacijama.
- Sa diska se brišu sve slike čiji redovi nestaju: profilna slika, slike lokacija, slike iz komentara i ulova.
- Stari token obrisanog korisnika odmah prestaje da važi (401).
- Admin ne može da obriše sopstveni nalog ni nalog drugog administratora.

Pravila brisanja u bazi opisana su u `docs/baza/README.md`.
