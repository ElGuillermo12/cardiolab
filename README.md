# CardioLab

Registre privat d’entrenaments cardiovasculars, íntegrament en català (`ca-ES`). FastAPI + React/TypeScript + Tailwind CSS + Chart.js + MariaDB, amb una única API i Docker Compose. El pla es conserva com a part de cada sessió històrica; la interpretació i el següent entrenament es treballen al xat.

## Funcions de la primera versió

- Compte únic, sessions privades, perfil inicial, canvi/restabliment de contrasenya i pesatges.
- Registre manual parcial o importació JSON amb captures i CSV en una operació; previsualització, avisos de duplicat, correccions parcials i reintents idempotents.
- Inici amb última sessió i evolució; historial cronològic/calendari amb filtres; detall amb categories fixes, comparacions segons objectius, mostres temporals i fitxers privats.
- Exportació individual, del filtre o completa a CSV/JSON. Estadístiques calculades al backend amb cobertura, setmanes sense activitat, trot confirmat, resposta cardíaca comparable, comparació de sessions i evolució del pes.
- Disseny adaptable, tema clar/fosc persistent, unitats i formats catalans. Els textos aportats per l’usuari es conserven literalment.

No s’inclouen IA, MCP, PWA, temporitzador, sincronització amb Garmin ni lectura automàtica de FIT, CSV o captures. [Contracte JSON](docs/contracte-json.md), [criteris estadístics](docs/estadistiques.md) i [estat de verificació](docs/verificacio.md).

## Fitxers i persistència

`compose.yaml` és la base; `compose.dev.yaml` només publica la web en loopback de la VM i `compose.prod.yaml` l’uneix al Traefik existent. Projecte estable `cardiolab`, volums estables `cardiolab_database` i `cardiolab_attachments`. No s’ha d’utilitzar `docker compose down -v`, `docker volume prune` ni suprimir aquests volums en una actualització.

Nginx serveix la interfície des de `.local/web/`, un directori de l’amfitrió muntat en mode de només lectura al contenidor. El codi font és a `frontend/`. Git exclou els fitxers publicats i la memòria cau de compilació.

MariaDB guarda el compte, sessions d’accés, intents de login, pesatges, sessions d’entrenament, metadades d’adjunts i rebuts d’operació. El document normalitzat de cada sessió es desa en una columna JSON amb pla, objectius, trams, resultat i fonts. Els índexs de data i ID Garmin són relacionals. Alembic gestiona les migracions versionades; no es modifica l’esquema amb `create_all` en producció. Els fitxers són blobs per SHA-256 en un volum privat; no hi ha cap ruta estàtica cap als adjunts.

## Arrencada a la VM

Requisits: Docker Engine, connector `docker compose`, Git i accés de l’usuari a Docker. No cal Node ni Python al sistema per utilitzar Compose. La VM no necessita Traefik ni Fail2Ban.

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
sh scripts/publish-web.sh
docker compose -f compose.yaml -f compose.dev.yaml up -d --build --wait
docker compose -f compose.yaml -f compose.dev.yaml exec backend python -m app.admin create-account
```

El comandament demana nom d’usuari, nom, cognoms i contrasenya amb entrada oculta, sense contrasenyes per defecte. Per a proves utilitza un compte fictici. Obre `http://localhost:8080` **a la VM**, inicia la sessió i completa alçada i pes. Si canvies `WEB_PORT` a `.env`, utilitza el mateix port a l’URL. S’accepta aquest origen exacte, no `127.0.0.1` com a alternativa. Els exemples d’`examples/` es poden importar des del formulari. No es carreguen dades de mostra automàticament.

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
git clone https://github.com/ElGuillermo12/cardiolab.git cardiolab
cd ~/cardiolab
git switch main
cp .env.example .env
chmod 600 .env
openssl rand -hex 32
openssl rand -hex 32
docker network inspect proxy --format '{{range .IPAM.Config}}{{println .Subnet}}{{end}}'
nano .env
```

A `.env`, estableix dos secrets aleatoris diferents per a `DB_PASSWORD` i `DB_ROOT_PASSWORD`. Posa a `TRUSTED_PROXY_CIDR` la subxarxa IPv4 real de `proxy` obtinguda a l’ordre anterior (no `0.0.0.0/0`). El perfil de producció força `APP_ORIGIN=https://cardiolab.gserrat.cat` i `COOKIE_SECURE=true`; aquests valors no depenen del que quedés a `.env`.

```sh
cd ~/cardiolab
docker compose -f compose.yaml -f compose.prod.yaml config -q
sh scripts/publish-web.sh
docker compose -f compose.yaml -f compose.prod.yaml up -d --build --wait
docker compose -f compose.yaml -f compose.prod.yaml exec backend python -m app.admin create-account
docker compose -f compose.yaml -f compose.prod.yaml ps
```

Crea el compte de Guillem interactiu. Obre `https://cardiolab.gserrat.cat`, comprova el certificat, inicia sessió i completa el perfil. No hi ha registre públic. Només `web` és a `proxy`; MariaDB i backend només són a la xarxa interna. No es publica cap port de CardioLab a l’amfitrió en producció.

La base de dades es crea i les migracions s’executen abans d’arrencar l’API. El nom i els volums són estables encara que canviï el nom del directori. No executis dues instal·lacions de CardioLab amb aquests mateixos volums.

## Actualització conservant BD i adjunts

### Instal·lacions que encara serveixen la web des de la imatge Docker

Fes aquest pas una sola vegada amb la base de dades i l’API ja en funcionament. El contenidor web es recrea amb el directori muntat.

Al VPS, executa aquestes ordres.

```sh
cd ~/cardiolab
git pull --ff-only origin main
sh scripts/publish-web.sh
sh scripts/compose.sh up -d --no-deps --wait web
```

A la VM, executa l’última ordre com a `CARDIOLAB_ENV=dev sh scripts/compose.sh up -d --no-deps --wait web`.

### Canvis només a la interfície

Des del directori de CardioLab (`~/cardiolab` al VPS o `~/projectes/cardiolab` a la VM), executa una sola ordre.

```sh
sh scripts/update-web.sh
```

L’ordre baixa `origin/main`, comprova que l’actualització es pot aplicar directament i publica el frontend. Si detecta canvis a l’API o a la configuració dels contenidors, s’atura abans d’avançar la branca. En aquest cas, segueix els passos de l’apartat següent. Durant una actualització de la interfície, tots els serveis continuen en funcionament i es conserven la base de dades, els adjunts i `.env`.

Si la instal·lació ja serveix la web de `.local/web/` però encara no té aquest script, baixa’l una vegada amb `git pull --ff-only origin main`.

La compilació utilitza Node 22.12+ si hi ha npm instal·lat, o un contenidor temporal de Node 22. Nginx serveix la versió anterior fins que la nova està disponible. Si la compilació falla, pots tornar a executar l’ordre un cop resolta la causa. Per publicar canvis que estàs fent localment a la VM, executa `sh scripts/publish-web.sh`.

Si vols comprovar un canvi senzill d’HTML a la VM, edita `.local/web/index.html` i recarrega amb F5. Per incorporar un canvi a la versió i conservar-lo, fes-lo a `frontend/index.html` i publica’l amb l’script. La publicació genera de nou l’HTML a partir del codi font. Per veure els canvis del codi font mentre edites, també pots usar Vite en mode desenvolupament, tal com s’indica més avall.

### Canvis a l’API, a la base de dades o a la configuració dels contenidors

La còpia atura temporalment web/backend per mantenir coherència, però no toca altres serveis. Fes-la **abans** de baixar canvis d’esquema. `.env` no està versionat i no es modifica amb Git.

```sh
cd ~/cardiolab
git status --short
sh scripts/backup.sh
git pull --ff-only origin main
docker compose -f compose.yaml -f compose.prod.yaml config -q
sh scripts/publish-web.sh
docker compose -f compose.yaml -f compose.prod.yaml up -d --build --wait
docker compose -f compose.yaml -f compose.prod.yaml ps
docker compose -f compose.yaml -f compose.prod.yaml logs --tail=80 backend
```

Els contenidors nous reutilitzen `cardiolab_database` i `cardiolab_attachments`. Les migracions pendents s’apliquen abans del servei. Verifica login, una sessió antiga, un adjunt i les estadístiques. Una reconstrucció no esborra dades. Si hi ha canvis locals, resol-los abans del `pull`; no utilitzis `reset --hard` per actualitzar.

A la VM, utilitza els mateixos passos amb `CARDIOLAB_ENV=dev sh scripts/backup.sh` i `-f compose.dev.yaml`.

Si l’actualització canvia `frontend/nginx.conf.template`, aplica la nova configuració amb `sh scripts/compose.sh up -d --no-deps --force-recreate --wait web` (amb `CARDIOLAB_ENV=dev` a la VM).

## Còpies i restauració coherent

```sh
cd ~/cardiolab
sh scripts/backup.sh
# O indica un directori nou:
sh scripts/backup.sh backups/abans-actualitzacio
```

La còpia conté `database.sql` (amb recreació de taules), `attachments.tar.gz`, `commit.txt` i `manifest.txt` amb SHA-256. Conté dades privades i hashes de contrasenya; el directori es crea amb permisos restrictius. Copia la carpeta a un lloc segur fora del VPS i desa `.env` separat en un gestor segur. No incloguis cap còpia en Git. La còpia reinicia els serveis encara que falli; si falla, no es considerarà vàlida sense manifest i verificació.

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
if [ -f scripts/publish-web.sh ]; then sh scripts/publish-web.sh; fi
docker compose -f compose.yaml -f compose.prod.yaml build
sh scripts/restore.sh backups/abans-actualitzacio --confirm-replace
```

Després de solucionar la incidència, torna a `git switch main`, crea una nova còpia i aplica l’actualització. Mai cal eliminar els volums. Abans d’una versió amb migracions, prova actualització i restauració sobre una còpia fictícia a la VM.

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
