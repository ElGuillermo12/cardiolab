# CardioLab

Registre privat d’entrenaments cardiovasculars, íntegrament en català (`ca-ES`). FastAPI + React/TypeScript + Tailwind CSS + Chart.js + MariaDB, amb una única API i Docker Compose. El xat de projecte coordina el desenvolupament amb Codex. El xat d’entrenament interpreta les dades que li faciliti el propietari, prepara els plans i genera el JSON. CardioLab conserva el pla com a part de cada sessió històrica.

## Funcions de la primera versió

- Compte únic, sessions privades, perfil inicial, canvi/restabliment de contrasenya i pesatges.
- Registre manual parcial o importació JSON amb captures i CSV en una operació; previsualització, avisos de duplicat, correccions parcials i reintents idempotents.
- Inici amb última sessió i evolució; historial cronològic/calendari amb filtres; detall amb categories fixes, comparacions segons objectius, mostres temporals i fitxers privats.
- Exportació individual, del filtre o completa a CSV/JSON. Estadístiques calculades al backend amb cobertura, setmanes sense activitat, trot confirmat, resposta cardíaca comparable, comparació de sessions i evolució del pes.
- Disseny adaptable, tema clar/fosc persistent, unitats i formats catalans. Els textos aportats per l’usuari es conserven literalment.

No s’inclouen IA, MCP, PWA, temporitzador, sincronització amb Garmin ni lectura automàtica de FIT, CSV o captures. [Origen dels gràfics i de les dades visibles](docs/origen-dades.md), [contracte JSON](docs/contracte-json.md), [criteris estadístics](docs/estadistiques.md) i [estat de verificació](docs/verificacio.md).

## Fitxers i persistència

`compose.yaml` és la base. `compose.dev.yaml` serveix Vite en loopback de la VM. `compose.prod.yaml` uneix Nginx al Traefik existent. Projecte estable `cardiolab`, volums estables `cardiolab_database` i `cardiolab_attachments`. No s’ha d’utilitzar `docker compose down -v`, `docker volume prune` ni suprimir aquests volums en una actualització.

El codi font és a `frontend/` de la branca `main`. GitHub Actions prepara la branca `production` amb el codi i el frontend compilat a `deploy/web/`. Al VPS, Nginx llegeix aquest directori des d’un muntatge de només lectura.

MariaDB guarda el compte, sessions d’accés, intents de login, pesatges, sessions d’entrenament, metadades d’adjunts i rebuts d’operació. El document normalitzat de cada sessió es desa en una columna JSON amb pla, objectius, trams, resultat i fonts. Els índexs de data i ID Garmin són relacionals. Alembic gestiona les migracions versionades; no es modifica l’esquema amb `create_all` en producció. Els fitxers són blobs per SHA-256 en un volum privat; no hi ha cap ruta estàtica cap als adjunts.

## Arrencada a la VM

Requisits: Docker Engine, connector `docker compose` 2.24.4 o posterior, Git i accés de l’usuari a Docker. No cal Node ni Python al sistema per utilitzar Compose. La VM no necessita Traefik ni Fail2Ban.

El bloc següent és per a una instal·lació nova. Si la VM ja té un `.env` o s’hi han executat les proves de CardioLab, conserva les credencials existents i reprèn a partir de `docker compose … config -q`.

```sh
cd ~/projectes/cardiolab
cp -n .env.example .env
chmod 600 .env
openssl rand -hex 32
openssl rand -hex 32
nano .env
# Assigna els dos valors generats, diferents, a DB_PASSWORD i DB_ROOT_PASSWORD.
docker compose -f compose.yaml -f compose.dev.yaml config -q
docker compose -f compose.yaml -f compose.dev.yaml up -d --build --wait
docker compose -f compose.yaml -f compose.dev.yaml exec backend python -m app.admin create-account
```

El comandament demana nom d’usuari, nom, cognoms i contrasenya amb entrada oculta, sense contrasenyes per defecte. Per a proves utilitza un compte fictici. Obre `http://localhost:8080` **a la VM**, inicia la sessió i completa alçada i pes. Si canvies `WEB_PORT` a `.env`, utilitza el mateix port a l’URL. S’accepta aquest origen exacte, no `127.0.0.1` com a alternativa. Els exemples d’`examples/` es poden importar des del formulari. No es carreguen dades de mostra automàticament.

Amb Compose en marxa, edita i desa els fitxers de `frontend/`. Vite aplica els canvis al navegador o recarrega la pàgina quan cal. Un `git pull --ff-only origin main` actua igual quan actualitza aquests fitxers. Si canvia `package-lock.json`, reinicia només `web` amb `docker compose -f compose.yaml -f compose.dev.yaml restart web` perquè Vite carregui les noves dependències.

Si Compose informa que el backend no és saludable, consulta primer els seus logs.

```sh
docker compose -f compose.yaml -f compose.dev.yaml logs --tail=40 backend
```

Si hi apareix `1045 Access denied for user 'cardiolab'`, recupera els valors de `DB_PASSWORD` i `DB_ROOT_PASSWORD` amb què es va inicialitzar el volum i torna a executar `up -d --build --wait`. MariaDB aplica els valors inicials només quan el volum és buit. Si has perdut els valors originals, conserva el volum i fes una còpia abans de restablir les credencials de MariaDB.

Executa `create-account` quan el backend estigui saludable. Si ja hi ha un compte a la base de dades, utilitza el nom d’usuari d’aquell compte. Pots canviar-ne la contrasenya de manera interactiva amb aquesta ordre.

```sh
docker compose -f compose.yaml -f compose.dev.yaml exec backend python -m app.admin reset-password
```

## Instal·lació al VPS existent

El propietari executa aquests passos al VPS Debian 13. No s’instal·la ni es modifica Traefik. Es pressuposen Docker, Compose, Git, DNS `cardiolab.gserrat.cat` i la xarxa externa `proxy`. Traefik ha de tenir `websecure` i el resolutor `myresolver` ja configurats.

```sh
cd ~
git clone --branch production https://github.com/ElGuillermo12/cardiolab.git cardiolab
cd ~/cardiolab
cp .env.example .env
chmod 600 .env
openssl rand -hex 32
openssl rand -hex 32
docker network inspect proxy --format '{{range .IPAM.Config}}{{println .Subnet}}{{end}}'
nano .env
```

A `.env`, posa el primer secret generat a `DB_PASSWORD` i el segon a `DB_ROOT_PASSWORD`. Han de ser diferents. A `TRUSTED_PROXY_CIDR`, indica només la subxarxa IPv4 real de `proxy` obtinguda a l’ordre anterior.

Escriu també aquests valors al `.env` del VPS. `compose.prod.yaml` aplica aquests mateixos valors al backend.

```dotenv
APP_ORIGIN=https://cardiolab.gserrat.cat
COOKIE_SECURE=true
```

`WEB_PORT=8080` només s’utilitza a la VM amb `compose.dev.yaml`. Al VPS pots treure aquesta línia del `.env`. Traefik rep el trànsit HTTPS al seu port 443 i el passa al port 80 intern de Nginx per la xarxa `proxy`.

```sh
cd ~/cardiolab
docker compose -f compose.yaml -f compose.prod.yaml config -q
docker compose -f compose.yaml -f compose.prod.yaml up -d --build --wait
docker compose -f compose.yaml -f compose.prod.yaml exec backend python -m app.admin create-account
docker compose -f compose.yaml -f compose.prod.yaml ps
```

Crea el compte de Guillem interactiu. Obre `https://cardiolab.gserrat.cat`, comprova el certificat, inicia sessió i completa el perfil. No hi ha registre públic. Només `web` és a `proxy`; MariaDB i backend només són a la xarxa interna. No es publica cap port de CardioLab a l’amfitrió en producció.

La base de dades es crea i les migracions s’executen abans d’arrencar l’API. El nom i els volums són estables encara que canviï el nom del directori. No executis dues instal·lacions de CardioLab amb aquests mateixos volums.

## Administració habitual

Executa aquestes ordres des de `~/cardiolab` al VPS.

| Operació | Ordre |
|---|---|
| Actualitzar només el frontend, un cop compilat a GitHub | `git pull --ff-only` |
| Veure l’estat dels contenidors | `docker compose -f compose.yaml -f compose.prod.yaml ps` |
| Consultar els darrers registres de l’API | `docker compose -f compose.yaml -f compose.prod.yaml logs --tail=80 backend` |
| Fer una còpia de seguretat de la base de dades i els adjunts | `sh scripts/backup.sh` |
| Restablir la contrasenya si s’ha perdut l’accés | `docker compose -f compose.yaml -f compose.prod.yaml exec backend python -m app.admin reset-password` |

Si tens la contrasenya actual, la pots canviar al web des de **Dades d’usuari → Canvia la contrasenya**. El restabliment per consola tanca totes les sessions obertes.

El web i l’API queden aturats mentre es fa la còpia. Consulta els [passos de còpia i restauració](#còpies-i-restauració-coherent) si has de recuperar dades i el [procediment d’actualització](#actualització-conservant-bd-i-adjunts) si la versió inclou canvis a l’API, la base de dades o els contenidors.

## Actualització conservant BD i adjunts

### Canvis només a la interfície

Quan la [compilació de GitHub Actions](https://github.com/ElGuillermo12/cardiolab/actions/workflows/production.yml) ha acabat, al VPS n’hi ha prou amb un `git pull`. Aquesta variant actualitza la branca local a partir de la seva branca remota i evita generar un commit de fusió al servidor.

```sh
cd ~/cardiolab
git pull --ff-only
```

Git actualitza els fitxers que Nginx ja està servint. Recarrega la pàgina per veure la versió nova. Els contenidors continuen en marxa i les dades queden als volums persistents. Per a versions que també canvien l’API, l’esquema o la configuració dels contenidors, segueix l’apartat següent.

### Canvis a l’API, a la base de dades o a la configuració dels contenidors

Fes la còpia **abans** de baixar la versió nova. Amb `--keep-stopped`, el web i l’API queden aturats després de completar la còpia i generar-ne el manifest. Així, Nginx comença a servir el frontend nou quan el backend ja ha aplicat les migracions i està saludable. Tria un directori de còpia nou.

```sh
cd ~/cardiolab
git status --short
(
  set -e
  sh scripts/backup.sh --keep-stopped backups/abans-actualitzacio
  git pull --ff-only
  docker compose -f compose.yaml -f compose.prod.yaml config -q
  docker compose -f compose.yaml -f compose.prod.yaml up -d --build --wait backend
  docker compose -f compose.yaml -f compose.prod.yaml up -d --no-deps --force-recreate --wait web
)
docker compose -f compose.yaml -f compose.prod.yaml ps
docker compose -f compose.yaml -f compose.prod.yaml logs --tail=80 backend
```

Si el script de la versió instal·lada encara no coneix `--keep-stopped`, substitueix la línia de còpia per `sh scripts/backup.sh backups/abans-actualitzacio` seguida de `docker compose -f compose.yaml -f compose.prod.yaml stop web backend` dins del mateix bloc. Si falla algun pas, consulta els registres i el [procediment de recuperació](#recuperació-duna-actualització-fallida).

Els contenidors nous reutilitzen `cardiolab_database` i `cardiolab_attachments`. El fitxer `.env` és local. Verifica el login, una sessió antiga, un adjunt i les estadístiques. Si hi ha canvis locals, resol-los abans del `pull`; no utilitzis `reset --hard` per actualitzar.

A la VM, treballa sobre `main` i utilitza els mateixos passos amb `CARDIOLAB_ENV=dev sh scripts/backup.sh` i `-f compose.dev.yaml`.

## Còpies i restauració coherent

```sh
cd ~/cardiolab
sh scripts/backup.sh
# O indica un directori nou:
sh scripts/backup.sh backups/abans-actualitzacio
```

La còpia conté `database.sql` (amb recreació de taules), `attachments.tar.gz`, `commit.txt` i `manifest.txt` amb SHA-256. Conté dades privades i hashes de contrasenya; el directori es crea amb permisos restrictius. Copia la carpeta a un lloc segur fora del VPS i desa `.env` separat en un gestor segur. No incloguis cap còpia en Git. En acabar es tornen a arrencar els serveis, llevat que s’hagi demanat `--keep-stopped` i la còpia s’hagi completat correctament.

Restauració: reemplaça la BD i restaura els fitxers de la mateixa còpia. **Suprimeix els canvis posteriors a la còpia**. Conserva primer una còpia de l’estat actual i comprova el directori abans d’executar-la.

```sh
cd ~/cardiolab
# Substitueix la ruta per la còpia que has triat.
sh scripts/restore.sh backups/abans-actualitzacio --confirm-replace
docker compose -f compose.yaml -f compose.prod.yaml ps
```

Si una restauració falla, web/backend queden aturats: corregeix la causa i repeteix-la amb la mateixa còpia. No posis en servei una BD i un volum de fitxers de moments diferents. La restauració verifica els hashes abans de modificar res. La neteja final només elimina blobs sense referències a la BD restaurada.

## Recuperació d’una actualització fallida

No baixis de versió l’esquema a cegues. Torna al codi de la còpia i restaura **la parella BD + adjunts** corresponent:

```sh
cd ~/cardiolab
# Conserva també l’estat fallit si és necessari per investigar-lo.
docker compose -f compose.yaml -f compose.prod.yaml stop web backend
git switch --detach "$(cat backups/abans-actualitzacio/commit.txt)"
docker compose -f compose.yaml -f compose.prod.yaml build
sh scripts/restore.sh backups/abans-actualitzacio --confirm-replace
```

Després de solucionar la incidència, torna a `git switch production` al VPS o a `git switch main` a la VM, crea una nova còpia i aplica l’actualització. Mai cal eliminar els volums. Abans d’una versió amb migracions, prova actualització i restauració sobre una còpia fictícia a la VM.

## Administració i seguretat

Restablir la contrasenya invalida totes les sessions anteriors:

```sh
cd ~/cardiolab
sh scripts/compose.sh exec backend python -m app.admin reset-password
```

La UI també permet canviar-la amb la contrasenya actual. Mínim 12 caràcters, Argon2id, galeta HttpOnly/SameSite Strict amb caducitat de 12 hores i Secure forçat al VPS. Les escriptures necessiten `Origin` correcte i `X-CSRF-Token`; el login també comprova l’origen. Els endpoints de dades, exports, documentació i adjunts exigeixen sessió. Les càrregues es validen abans de persistir. CSV/JSON es lliuren com a descàrrega; les imatges privades només es mostren després d’autoritzar la petició.

La limitació d’intents persisteix a MariaDB: 5 intents fallits per IP en 15 minuts, amb límit global de 30. Els logs identifiquen `auth_failed ip=...` i `auth_rate_limit ip=...` sense usuari, contrasenya, galeta ni contingut de sessions. No comparteixis `.env` ni la sortida expandida de `docker compose config` (usa `config -q`).

### Comprovar la IP amb Traefik

Nginx confia només en `TRUSTED_PROXY_CIDR`, resol `X-Forwarded-For` rebut del Traefik i **reemplaça** la capçalera cap al backend. Uvicorn només és accessible a la xarxa privada; confia en aquest proxy intern. No exposis el port 8000 ni connectis contenidors no fiables a aquesta xarxa.

Des d’un client extern, fes un únic login fictici incorrecte i compara la IP de `auth_failed` amb `ClientHost`/`ClientAddr` de l’access log JSON del Traefik (`/var/log/traefik/access.log` dins del contenidor de Traefik existent):

```sh
cd ~/cardiolab
sh scripts/compose.sh logs --since=5m backend
# Al client extern, sense credencials reals:
curl -sS https://cardiolab.gserrat.cat/api/login \
  -H 'Origin: https://cardiolab.gserrat.cat' \
  -H 'Content-Type: application/json' \
  -H 'X-Forwarded-For: 192.0.2.123' \
  --data '{"username":"prova-inexistent","password":"ficticia"}'
```

La IP registrada ha de continuar sent la IP real del client, no `192.0.2.123` ni la IP del contenidor. Comprova també que Traefik no confia en capçaleres arbitràries d’Internet. El propietari configurarà i provarà Fail2Ban separadament al VPS, després de validar el filtre i la IP real; no s’instal·la a la VM ni s’habilita automàticament.

Documentació privada: `/api/docs` (índex en català) i `/api/openapi.json`. `/api/health` és una comprovació mínima d’estat sense dades personals.

Després de supressions, els blobs queden inaccessibles; per recuperar espai:

```sh
cd ~/cardiolab
sh scripts/compose.sh stop backend web
sh scripts/compose.sh run --rm --no-deps backend python -m app.admin gc-files
sh scripts/compose.sh up -d --wait backend web
```

## Desenvolupament i comprovacions

Durant el desenvolupament prova els canvis desant el codi amb Vite en marxa i puja el codi font a `main` quan estigui llest. GitHub Actions executa les proves del backend i compila la interfície abans d’avançar `production`. Les pestanyes obertes poden continuar carregant els recursos de la versió anterior.

### Comprovacions locals

Amb Python 3.13, Node 22.12+ i una instal·lació local que admeti enllaços simbòlics:

```sh
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements-dev.txt
(cd backend && ../.venv/bin/python -m pytest -q)
npm --prefix frontend ci
npm --prefix frontend run build
python3 scripts/verify-compose.py
```

Les proves unitàries/integració utilitzen SQLite temporal i fitxers ficticis; això no substitueix la verificació amb MariaDB/Compose. La producció sempre utilitza MariaDB. A l’entorn local de proves, una SQLite temporal sense dades reals és només un suport de test.

Per executar el frontend local amb backend local, configura `APP_ORIGIN=http://localhost:5173` i `DATABASE_URL` cap a una BD de proves, aplica `alembic upgrade head` des de `backend/`, crea el compte amb `python -m app.admin create-account` i arrenca `uvicorn app.main:app --host 127.0.0.1 --port 8000`; després `npm --prefix frontend run dev -- --host localhost`.

La carpeta de traspàs personal `md/CardioLab_traspaso_ChatGPT_Work.md` es conserva només localment i està exclosa de Git. L’especificació de desenvolupament sí que es versiona. No s’han d’afegir entrenaments reals, exportacions, credencials, backups ni adjunts al repositori.

Proves de navegador (només amb un compte fictici `prova` a la base de dades de prova, sense dades personals):

```sh
# Amb el backend i Vite locals ja arrencats com s’indica més amunt:
npm --prefix frontend exec -- playwright install chromium
ALLOW_SYNTHETIC_TESTS=yes SYNTHETIC_PASSWORD='la-contrasenya-ficticia-del-compte' \
  sh scripts/test-browser.sh
```

Per a la primera execució el compte pot estar sense inicialitzar: el test completa el perfil amb mesures fictícies. La bateria importa els exemples, edita una sessió, registra i elimina una sessió manual, registra un pesatge i comprova descàrrega, calendari, gràfics, clar/fosc i absència de desbordament a 390 px. Les proves no s’han d’executar contra el VPS ni contra un compte amb dades reals. Si es prova Compose local en lloc de Vite, defineix `CARDIOLAB_TEST_URL=http://localhost:8080`.
