# CardioLab

Registre privat d’entrenaments cardiovasculars, íntegrament en català (`ca-ES`). FastAPI + React/TypeScript + Tailwind CSS + Chart.js + MariaDB, amb una única API i Docker Compose. El xat de projecte coordina el desenvolupament amb Codex. El xat d’entrenament interpreta les dades que li faciliti el propietari, prepara els plans i genera el JSON. CardioLab conserva el pla com a part de cada sessió històrica.

## Funcions

- Comptes d’administrador, esportista, entrenador i convidat. L’esportista gestiona el seu espai privat i l’entrenador consulta els esportistes assignats. El convidat té accés de lectura a una mostra fictícia persistent. [Rols i permisos](docs/usuaris-i-permisos.md).
- Registre manual parcial o importació JSON amb captures i CSV en una operació; previsualització, avisos de duplicat, correccions parcials i reintents idempotents.
- Inici amb última sessió i evolució; historial cronològic/calendari amb filtres; detall amb categories fixes, comparacions segons objectius, mostres temporals i fitxers privats.
- Exportació individual, del filtre o completa a CSV/JSON. Estadístiques calculades al backend amb setmanes sense activitat, trot confirmat, resposta cardíaca comparable, comparació de sessions i evolució del pes.
- Disseny adaptable, tema clar/fosc persistent, unitats i formats catalans. Els textos aportats per l’usuari es conserven literalment.

Garmin Connect permet importar sessions de cinta i força i consultar-les sense tornar a connectar amb Garmin. Al menú **Accions** de cada activitat importada pots descarregar el JSON complet, el FIT original i un ZIP amb totes les taules CSV. Cada taula també permet descarregar el seu CSV. [Configuració del secret i prova de connexió](docs/garmin-connect.md) · [Format de l’exportació per a l’entrenador](docs/garmin-connect.md#exportació-per-a-lentrenador).

Inici i Estadístiques destaquen la cinta. L’última sessió pot ser de qualsevol modalitat. A Entrenaments, **Tot**, **Cinta** i **Força** filtren la llista, el calendari i l’exportació del filtre actual. Amb Garmin configurat i vigent, **Registra una sessió** obre el selector una vegada. La introducció manual admet durada en hores, minuts i segons, distància en km i ritme en minuts i segons per km.

A **Registra una sessió → Puja fitxers** pots importar un FIT individual. El menú **Accions** permet afegir un [pla JSON opcional](docs/contracte-json.md#pla-i-objectius), eliminar una sessió o actualitzar els resultats d’una importació directa. El convidat pot consultar i exportar les sessions sintètiques de cinta i força. Les dades de mostra s’amplien automàticament en iniciar el backend. [Estadístiques per modalitat](docs/estadistiques.md#evolució-per-modalitat).

No s’inclouen IA, MCP, PWA, temporitzador, sincronització automàtica amb Garmin ni lectura automàtica de CSV o captures. [Origen dels gràfics i de les dades visibles](docs/origen-dades.md), [contracte JSON](docs/contracte-json.md), [criteris estadístics](docs/estadistiques.md) i [estat de verificació](docs/verificacio.md).

## Fitxers i persistència

`compose.yaml` és la base. `compose.dev.yaml` serveix Vite en loopback de la VM. `compose.prod.yaml` uneix Nginx al Traefik existent. Projecte estable `cardiolab`, volums estables `cardiolab_database` i `cardiolab_attachments`. No s’ha d’utilitzar `docker compose down -v`, `docker volume prune` ni suprimir aquests volums en una actualització.

El codi font és a `frontend/` de la branca `main`. GitHub Actions prepara la branca `production` amb el codi i el frontend compilat a `deploy/web/`. Al VPS, Nginx llegeix aquest directori des d’un muntatge de només lectura.

MariaDB guarda les credencials personals de Garmin xifrades, els comptes, els espais esportius, les assignacions, les sessions d’accés, intents de login, pesatges, sessions d’entrenament, metadades d’adjunts i rebuts d’operació. El document normalitzat de cada sessió es desa en una columna JSON amb pla, objectius, trams, resultat i fonts. Els identificadors de sessió i Garmin són únics dins de cada espai esportiu. Alembic gestiona les migracions versionades; no es modifica l’esquema amb `create_all` en producció. Els fitxers són blobs per SHA-256 en un volum privat; no hi ha cap ruta estàtica cap als adjunts.

## Arrencada a la VM

Requisits: Docker Engine, connector `docker compose` 2.24.4 o posterior, Git i accés de l’usuari a Docker. No cal Node ni Python al sistema per utilitzar Compose. La VM no necessita Traefik ni Fail2Ban.

El bloc següent és per a una instal·lació nova. Si ja tens un `.env`, conserva’l. Si els volums contenen dades de la v1, la migració s’atura amb un avís. Per provar la nova fase sense perdre la v1, fes servir una còpia del projecte en un altre directori, un altre `WEB_PORT`, un projecte Compose diferent i dos noms de volum diferents a `compose.yaml`.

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
docker compose -f compose.yaml -f compose.dev.yaml exec backend python -m app.admin create-account --role admin
```

L’ordre demana nom d’usuari, nom, cognoms i una contrasenya amb entrada oculta. Obre `http://localhost:8080` **a la VM**, entra com a administrador i crea un esportista fictici a **Usuaris**. L’esportista completa l’alçada i el pes al primer accés. Si canvies `WEB_PORT` a `.env`, utilitza el mateix port amb `localhost`. Els exemples d’`examples/` es poden importar al compte d’esportista. La mostra del convidat s’inicialitza automàticament en el seu propi espai.

Amb Compose en marxa, edita i desa els fitxers de `frontend/`. Vite aplica els canvis al navegador o recarrega la pàgina quan cal. Un `git pull --ff-only origin main` actua igual quan actualitza aquests fitxers. Si canvia `package-lock.json`, reinicia només `web` amb `docker compose -f compose.yaml -f compose.dev.yaml restart web` perquè Vite carregui les noves dependències.

Si Compose informa que el backend no és saludable, consulta primer els seus logs.

```sh
docker compose -f compose.yaml -f compose.dev.yaml logs --tail=40 backend
```

Si hi apareix `1045 Access denied for user 'cardiolab'`, recupera els valors de `DB_PASSWORD` i `DB_ROOT_PASSWORD` amb què es va inicialitzar el volum i torna a executar `up -d --build --wait`. MariaDB aplica els valors inicials només quan el volum és buit. Si has perdut els valors originals, conserva el volum i fes una còpia abans de restablir les credencials de MariaDB.

Pots restablir la contrasenya de qualsevol compte de manera interactiva.

```sh
docker compose -f compose.yaml -f compose.dev.yaml exec backend python -m app.admin reset-password nom-dusuari
```

## Instal·lació neta al VPS

Executa aquests passos al VPS Debian 13 amb Docker, Compose i Git. Cal que el DNS de `cardiolab.gserrat.cat` apunti al VPS i que Traefik ja tingui la xarxa externa `proxy`, el punt d’entrada `websecure` i el resolutor `myresolver`.

### Si CardioLab encara no és al VPS

Clona la branca de producció. En una instal·lació nova, `init-env.sh` crea el fitxer privat `.env` amb les dues contrasenyes de MariaDB i el secret de xifratge de Garmin. L’ordre `docker network inspect` mostra la subxarxa de `proxy`.

```sh
cd ~
(umask 022 && git clone --branch production https://github.com/ElGuillermo12/cardiolab.git cardiolab)
cd ~/cardiolab
sh scripts/init-env.sh
docker network inspect proxy --format '{{range .IPAM.Config}}{{println .Subnet}}{{end}}'
```

Introdueix la subxarxa **IPv4 real** que has obtingut. El bloc modifica només la línia `TRUSTED_PROXY_CIDR` i evita obrir el fitxer amb els secrets a la vista.

```sh
(
  set -eu
  umask 077
  printf '%s' 'Subxarxa IPv4 de proxy: '
  IFS= read -r proxy_cidr
  case "$proxy_cidr" in
    ""|*[!0-9./]*) echo 'Indica una subxarxa IPv4 en format CIDR.' >&2; exit 1 ;;
  esac
  sed -i "s|^TRUSTED_PROXY_CIDR=.*|TRUSTED_PROXY_CIDR=$proxy_cidr|" .env
)
```

`compose.prod.yaml` configura `APP_ORIGIN=https://cardiolab.gserrat.cat` i `COOKIE_SECURE=true` al backend. `WEB_PORT=8080` només s’utilitza a la VM amb `compose.dev.yaml`. Traefik rep el trànsit HTTPS al port 443 i el passa al port 80 intern de Nginx per la xarxa `proxy`.

### Si ja hi ha CardioLab v1 al VPS

La fase d’usuaris requereix volums nets. **La reinstal·lació esborra els comptes, les sessions d’accés, els entrenaments, els pesatges i els adjunts de la v1.** Fes la còpia abans de baixar el codi nou. El bloc treballa amb el projecte `cardiolab` i elimina explícitament els volums `cardiolab_database` i `cardiolab_attachments`. Es conserven el fitxer `.env`, la còpia, el domini, Traefik, la xarxa `proxy` i els altres serveis i volums del VPS.

```sh
cd ~/cardiolab
git status --short --branch
docker volume inspect cardiolab_database cardiolab_attachments --format '{{.Name}} {{index .Labels "com.docker.compose.project"}}'
```

Segueix amb el bloc següent després de comprovar que ets a la branca `production`, que has resolt qualsevol canvi local i que els dos volums pertanyen al projecte `cardiolab`. En recuperar la v1, fes servir el commit i la parella BD + adjunts de la còpia.

```sh
(
  set -e
  [ "$(git branch --show-current)" = production ]
  sh scripts/backup.sh --keep-stopped "backups/abans-usuaris-$(date +%Y%m%d-%H%M%S)"
  (umask 022 && git pull --ff-only)
  test -f backend/migrations/versions/003_spaces.py
  docker compose -p cardiolab -f compose.yaml -f compose.prod.yaml config -q
  docker compose -p cardiolab -f compose.yaml -f compose.prod.yaml down
  docker volume rm cardiolab_database cardiolab_attachments
)
```

### Arrenca CardioLab i crea el primer administrador

```sh
cd ~/cardiolab
(
  set -e
  docker compose -p cardiolab -f compose.yaml -f compose.prod.yaml config -q
  docker compose -p cardiolab -f compose.yaml -f compose.prod.yaml up -d --build --wait
  docker compose -p cardiolab -f compose.yaml -f compose.prod.yaml exec backend python -m app.admin create-account --role admin
  docker compose -p cardiolab -f compose.yaml -f compose.prod.yaml ps
  curl -fsS https://cardiolab.gserrat.cat/api/health
)
```

El backend aplica les migracions amb Alembic abans que l’API doni servei. El backend prepara la mostra durant la primera arrencada saludable, abans que es creï cap convidat. Entra a CardioLab des del domini públic i comprova que l’administrador veu **Usuaris** amb les tres seccions. Crea el teu compte d’esportista des d’allà, torna a entrar amb aquest compte i completa el perfil. Pots crear un convidat per comprovar les dades fictícies, el gràfic de pes i la descàrrega de l’adjunt de mostra. A producció, Traefik arriba a Nginx per `proxy` i MariaDB i l’API són a la xarxa privada.

## Administració habitual

Executa aquestes ordres des de `~/cardiolab` al VPS.

| Operació | Ordre |
|---|---|
| Actualitzar només el frontend, un cop compilat a GitHub | `(umask 022 && git pull --ff-only)` |
| Veure l’estat dels contenidors | `docker compose -f compose.yaml -f compose.prod.yaml ps` |
| Consultar els darrers registres de l’API | `docker compose -f compose.yaml -f compose.prod.yaml logs --tail=80 backend` |
| Fer una còpia de seguretat de la base de dades i els adjunts | `sh scripts/backup.sh` |
| Restablir la contrasenya si s’ha perdut l’accés | `docker compose -f compose.yaml -f compose.prod.yaml exec backend python -m app.admin reset-password nom-dusuari` |

Un esportista pot canviar la contrasenya des de **Dades d’usuari → Canvia la contrasenya**. A **Usuaris** es poden restablir les contrasenyes d’esportistes, entrenadors i convidats. La consola pot restablir la de qualsevol compte i és l’única via per a administradors. Cada restabliment tanca les sessions del compte afectat.

El web i l’API queden aturats mentre es fa la còpia. Consulta els [passos de còpia i restauració](#còpies-i-restauració-coherent) si has de recuperar dades i el [procediment d’actualització](#actualització-conservant-bd-i-adjunts) si la versió inclou canvis a l’API, la base de dades o els contenidors.

## Actualització conservant BD i adjunts

La versió de Garmin aplica la migració `006` sobre `005` en arrencar el backend nou. Afegeix la taula `garmin_imports` per al JSON i el FIT de les activitats importades. Les sessions existents continuen disponibles amb els seus adjunts. Si ja hi ha una clau de xifratge Garmin a `.env`, conserva-la. En instal·lacions existents, si falta el secret o el format és invàlid, recupera l’original de la còpia privada abans de continuar. Consulta la [configuració de Garmin](docs/garmin-connect.md#secret-de-xifratge-al-vps).

El pas de la v1 de compte únic a la fase d’usuaris segueix la [reinstal·lació neta](#si-ja-hi-ha-cardiolab-v1-al-vps). A les versions posteriors, conserva els volums de la base de dades i dels adjunts.

### Canvis només a la interfície

Quan la [compilació de GitHub Actions](https://github.com/ElGuillermo12/cardiolab/actions/workflows/production.yml) ha acabat, al VPS n’hi ha prou amb un `git pull`. Aquesta variant actualitza la branca local a partir de la seva branca remota i evita generar un commit de fusió al servidor.

```sh
cd ~/cardiolab
(umask 022 && git pull --ff-only)
```

Git actualitza els fitxers que Nginx ja està servint. Recarrega la pàgina per veure la versió nova. Els contenidors continuen en marxa i les dades queden als volums persistents. Per a versions que també canvien l’API, l’esquema o la configuració dels contenidors, segueix l’apartat següent.

Si es va descarregar una versió anterior amb `umask 077`, Git pot conservar permisos restrictius en fitxers que no han canviat. Recupera la lectura del web amb aquestes ordres. Només s’apliquen als recursos públics i a la plantilla de Nginx.

```sh
cd ~/cardiolab
chmod -R a+rX deploy/web
chmod a+r frontend/nginx.conf.template
```

### Canvis a l’API, a la base de dades o a la configuració dels contenidors

Fes la còpia **abans** d’aplicar l’actualització. Comprova que el repositori del VPS és a `production` i que els fitxers versionats són nets. El bloc valida el format del secret de Garmin abans d’aturar cap servei. També desa una còpia privada de la configuració local i verifica el manifest de la còpia abans de continuar. Amb `--keep-stopped`, el web i l’API queden aturats fins que el backend aplica les migracions.

```sh
cd ~/cardiolab
(
  set -eu
  umask 022
  test "$(git branch --show-current)" = production
  test -z "$(git status --porcelain --untracked-files=no)"
  git fetch origin production
  git merge-base --is-ancestor HEAD origin/production
  unset GARMIN_ENCRYPTION_KEY
  sh scripts/compose.sh config -q
  sh scripts/compose.sh run --rm --no-deps -T --entrypoint python backend -c \
    'from app.garmin import encryption; import sys; sys.exit(0 if encryption() is not None else "GARMIN_ENCRYPTION_KEY absent o invàlida. Recupera el secret original de la còpia privada abans de continuar.")'
  backup_dir="backups/abans-garmin-$(date +%Y%m%d-%H%M%S)"
  (
    umask 077
    sh scripts/backup.sh --keep-stopped "$backup_dir"
    (cd "$backup_dir" && sha256sum -c manifest.txt)
    install -m 600 .env "$backup_dir/config.env"
  )
  git pull --ff-only origin production
  chmod -R a+rX deploy/web
  chmod a+r frontend/nginx.conf.template
  sh scripts/compose.sh config -q
  sh scripts/compose.sh up -d --no-deps --build --wait backend
  sh scripts/compose.sh exec -T backend alembic current
  sh scripts/compose.sh up -d --no-deps --force-recreate --wait web
  sh scripts/compose.sh ps
)
```

Per a la versió que introdueix Garmin complet, la consulta d’Alembic ha de mostrar `006 (head)`. Comprova el login, una sessió existent amb un adjunt i la comparació de sessions. Mantén la còpia de `.env` juntament amb la còpia de dades en un lloc privat.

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
(umask 022 && git switch --detach "$(cat backups/abans-actualitzacio/commit.txt)")
docker compose -f compose.yaml -f compose.prod.yaml build
sh scripts/restore.sh backups/abans-actualitzacio --confirm-replace
```

Després de solucionar la incidència, torna a `(umask 022 && git switch production)` al VPS o a `git switch main` a la VM, crea una nova còpia i aplica l’actualització. Mai cal eliminar els volums. Abans d’una versió amb migracions, prova actualització i restauració sobre una còpia fictícia a la VM.

## Administració i seguretat

El restabliment per consola invalida les sessions del compte indicat.

```sh
cd ~/cardiolab
sh scripts/compose.sh exec backend python -m app.admin reset-password nom-dusuari
```

L’esportista també pot canviar-la amb la contrasenya actual des del web. Mínim 12 caràcters, Argon2id, galeta HttpOnly/SameSite Strict amb caducitat de 12 hores i Secure forçat al VPS. Les escriptures necessiten `Origin` correcte i `X-CSRF-Token`; el login també comprova l’origen. Els endpoints de dades, exports, documentació i adjunts exigeixen sessió. Les càrregues es validen abans de persistir. CSV/JSON es lliuren com a descàrrega; les imatges privades només es mostren després d’autoritzar la petició.

La limitació d’intents persisteix a MariaDB: 5 intents fallits per IP en 15 minuts, amb límit global de 30. Els logs identifiquen `auth_failed ip=...` i `auth_rate_limit ip=...` sense usuari, contrasenya, galeta ni contingut de sessions. No comparteixis `.env` ni la sortida expandida de `docker compose config` (usa `config -q`).

### Comprovar la IP amb Traefik

Nginx confia només en `TRUSTED_PROXY_CIDR`, resol `X-Forwarded-For` rebut del Traefik i **reemplaça** la capçalera cap al backend. Uvicorn rep el trànsit del web per la xarxa privada i confia en aquest proxy intern. El backend fa les peticions HTTPS a Garmin per una xarxa de sortida pròpia. No exposis el port 8000 ni connectis contenidors no fiables a aquesta xarxa.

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

La IP registrada ha de continuar sent la IP real del client, no `192.0.2.123` ni la IP del contenidor. Comprova també que Traefik no confia en capçaleres arbitràries d’Internet. El propietari configurarà i provarà Fail2Ban separadament al VPS, després de validar el filtre i la IP real ([referència de la jail de CardioLab](docs/FAIL2BAN-VPS.md)); no s’instal·la a la VM ni s’habilita automàticament.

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

Per executar el frontend local amb backend local, configura `APP_ORIGIN=http://localhost:5173` i `DATABASE_URL` cap a una BD de proves, aplica `alembic upgrade head` des de `backend/`, crea un administrador amb `python -m app.admin create-account --role admin` i arrenca `uvicorn app.main:app --host 127.0.0.1 --port 8000`. Des de l’arrel del repositori arrenca `npm --prefix frontend run dev -- --host localhost`.

El fitxer de traspàs personal `md/CardioLab_traspaso_ChatGPT_Work.md` es conserva localment. L’especificació original de la v1 està versionada i els permisos vigents es descriuen a la [documentació d’usuaris](docs/usuaris-i-permisos.md). No s’han d’afegir entrenaments reals, exportacions, credencials, backups ni adjunts al repositori.

Proves de navegador sobre una base de dades de prova. Crea un administrador fictici amb la consola del backend. Crea l’esportista fictici `prova` des de **Usuaris**, deixa-li el perfil pendent i deixa lliure el compte de convidat perquè el test el pugui crear.

```sh
# Amb el backend i Vite locals ja arrencats com s’indica més amunt:
npm --prefix frontend exec -- playwright install chromium
ALLOW_SYNTHETIC_TESTS=yes \
  SYNTHETIC_PASSWORD='contrasenya-ficticia-de-prova' \
  CARDIOLAB_ADMIN_USERNAME='admin-prova' \
  CARDIOLAB_ADMIN_PASSWORD='contrasenya-ficticia-de-l-admin' \
  sh scripts/test-browser.sh
```

Per a la primera execució el compte pot estar sense inicialitzar: el test completa el perfil amb mesures fictícies. La bateria comprova la regressió esportiva, el tauler d’usuaris, la vista de l’entrenador i el convidat. Els escenaris de permisos requereixen les dues variables `CARDIOLAB_ADMIN_*`. Per incloure el flux de Garmin, habilita un secret fictici al backend de proves i afegeix `CARDIOLAB_TEST_GARMIN=yes` a l’ordre. Playwright simula el resultat de la prova de connexió. Les proves no s’han d’executar contra el VPS ni contra un compte amb dades reals. Si es prova Compose local en lloc de Vite, defineix `CARDIOLAB_TEST_URL=http://localhost:8080`.
