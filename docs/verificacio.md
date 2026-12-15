# Verificació de CardioLab

Les comprovacions de la VM utilitzen dades fictícies. Les comprovacions específiques del VPS corresponen al propietari.

## Garmin Connect

- **49 proves de backend superades.** Amb claus fictícies i respostes simulades s’han comprovat els permisos, el xifratge, el desament concurrent, l’eliminació i la substitució, els errors de connexió i que les respostes i els logs exclouen la clau i el token.
- **Set fluxos Playwright superats** amb Chromium, Vite i MariaDB. El flux de Garmin comprova el perfil i el selector de registre, la persistència de l’estat després de recarregar, la confirmació d’eliminació, els dos temes i la vista a 390 px. TypeScript i Vite han compilat correctament.
- **Migració de MariaDB 11.4 `003 → 004`.** Un projecte Compose aïllat ha conservat els comptes, dues sessions d’accés vigents, el perfil, un entrenament, un pesatge i els bytes de l’adjunt. Amb el secret absent, l’API esportiva ha continuat funcionant. En afegir el secret i recrear el backend sobre els mateixos volums, Garmin ha quedat disponible. Dues altes simultànies han retornat `201` i `409`.
- Configuració Compose de producció validada. El patró de la jail pública s’ha comprovat amb registres JSON sintètics. La prova d’intercanvi amb una clau real queda per al VPS.

## Revisions d’assignacions i perfil esportiu

- **33 proves de backend superades.** Les noves regressions comproven que la baixa o el canvi de rol d’un esportista invalida els esborranys oberts dels entrenadors afectats. Les peticions amb una revisió antiga retornen `409`, fins i tot si l’esportista recupera el seu rol. També s’ha verificat amb dos administradors a MariaDB.
- **Sis fluxos Playwright superats** amb Chromium, Vite i MariaDB. El flux nou comprova el perfil i l’historial de pes en canviar l’esportista a **Entrenant**, l’absència de controls d’edició i la revocació amb el perfil obert. El perfil s’ha comprovat a 390 px.
- Compilació de producció amb TypeScript i Vite superada.

## Usuaris i permisos (1 de desembre de 2026)

### Backend amb SQLite

**31 proves superades.** Inclouen la regressió esportiva de la v1 i comprovacions d’aïllament per propietari, mateix JSON i ID Garmin en dos comptes, exportacions, adjunts compartits, assignacions, revocacions, canvis de rol, convidat únic i invalidació selectiva de sessions. La prova de migració manté l’ordre dels pesatges a `002` i comprova que `003` s’atura davant dades de la v1.

### Navegador amb Chromium

**Cinc fluxos superats** amb Vite i MariaDB a la VM. Proven els quatre rols des del mateix formulari, el perfil nou, la gestió de comptes i l’edició cancel·lada, el canvi d’esportista, la revocació amb el detall obert, la mostra de només lectura i la regressió esportiva a escriptori i a 390 px. TypeScript i Vite han compilat la versió de producció.

### MariaDB 11.4 i Docker Compose

- Instal·lació amb els volums ficticis d’un projecte aïllat. Alembic ha aplicat `003` i els tres serveis han quedat saludables. Un segon inici sense comptes ha conservat l’identificador de la mostra, les tres sessions, els tres pesatges i el SHA-256 de l’adjunt.
- Alta i recuperació interactives d’administrador amb contrasenya oculta i sessions de l’altre administrador intactes.
- Dues altes simultànies del convidat han retornat `201` i `409`. El canvi de nom i contrasenya i la baixa i recreació han conservat els documents i els bytes de la mostra.
- Còpia i restauració conjunta de MariaDB i el volum d’adjunts. S’han recuperat comptes, assignació, perfil, entrenament i fitxers. La neteja d’adjunts orfes ha conservat el blob compartit amb la mostra.
- Validació de la topologia de producció i de la sintaxi dels scripts. La comprovació de DNS, Traefik i HTTPS es farà al VPS durant el desplegament.

## Revisió prèvia al desplegament (29 de novembre de 2026)

S’ha verificat el codi de `c3098ed` i el procediment de desplegament de `c6a11c2`.

### Backend amb SQLite

**27 proves superades.** La bateria comprova que una revisió antiga es rebutja abans de confirmar l’edició, que la reimportació parcial continua funcionant i que els pesatges del mateix dia s’ordenen pel registre. També comprova la migració 001 → 002 amb files existents, la comparació signada i la separació entre cinta i exterior a l’API. Continua apareixent l’avís de deprecació del client de proves de Starlette.

### Navegador amb API i MariaDB a la VM

**Tres fluxos Playwright superats** amb Chromium i Vite sobre un projecte Compose aïllat. El flux afegit obre una sessió en dues pestanyes, verifica que la segona rep un conflicte, comprova que 30 → 25 minuts es mostra com «−5 min» i comprova l’exportació per mes, dia i filtre sense intersecció. També comprova els trams vinculats, els no vinculats i el missatge d’error d’Inici si fallen les estadístiques. TypeScript compila correctament.

### Migració, còpia i restauració amb MariaDB

- En una còpia fictícia amb MariaDB 11.4 s’ha comprovat que, després de migrar de `001` a `002`, els valors 74 → 73 kg del mateix dia es mostren en aquest ordre i la variació és −1 kg.
- S’han comparat el perfil, la sessió, els pesatges i els bytes d’un adjunt abans i després de migrar. El contingut coincideix. El web ha quedat aturat fins que el backend migrat ha estat saludable.
- S’han introduït canvis posteriors a la còpia i s’ha provat el retorn al codi anterior i la restauració conjunta. La base de dades ha tornat a `001` i s’han recuperat el perfil, la sessió, els pesatges i els bytes de l’adjunt de la còpia.
- La VM de treball s’ha actualitzat a `002` després de fer una còpia amb manifest verificat. La base de dades ha conservat el seu contenidor. El web i l’API han arrencat correctament.

## Resultats inicials de la v1 a la VM

| Comprovació | Resultat |
|---|---|
| `python -m pytest -q -p no:cacheprovider` des de backend | **24 proves superades** (5,14 s), amb SQLite temporal |
| `npm run build` des de frontend | **Correcte**, TypeScript i Vite 7.3.8 |
| `npm run test:e2e` amb API i web locals | **2 fluxos superats** (8,7 s), Chromium, escriptori 1440 px i mòbil 390 px |
| Captures de clar/fosc i detall mòbil | **Revisades visualment**, sense desbordament de pàgina |
| Alembic `upgrade head` i `current` sobre SQLite buida | **Correcte**, revisió `001` |
| `python3 scripts/verify-compose.py` | **Correcte**, topologia de producció |
| `docker compose --env-file .env.example -f compose.yaml -f compose.dev.yaml config -q` | **Correcte** |
| `sh -n` sobre els scripts de Compose/còpia/restauració/proves | **Correcte** |
| Auditoria de dependències npm i Python instal·lades | **Cap vulnerabilitat coneguda detectada** després de corregir les versions assenyalades |
| Revisió de fitxers preparats i `git diff --cached --check` | **Correcte**, sense dades reals, secrets ni artefactes de prova |

Avís no bloquejant de la bateria Python: Starlette anuncia la futura migració del client de proves d’httpx a httpx2. No afecta les proves ni el servei de producció.

La VM requereix eines locals temporals perquè no tenia Python venv/Node preparats i el directori compartit no admet alguns enllaços simbòlics. La compilació i Playwright s’han executat amb una còpia del frontend a `/tmp/cardiolab-frontend`, Node a `/tmp/cardiolab-tools` i Python a `/tmp/cardiolab-venv`. Les dependències del repositori queden fixades a `package-lock.json` i `backend/requirements.lock`. No es depèn d’aquests directoris per a Docker.

## Resultats amb Docker i MariaDB (29/11/2026)

- Construcció des de zero i arrencada de MariaDB 11.4, backend i Nginx: correctes; els tres serveis saludables.
- Dos fluxos Playwright contra `http://localhost:8080`: **2 superats en 8,1 s**, amb compte i dades fictícies a MariaDB.
- Migracions repetides sobre MariaDB: revisió `001 (head)`, sense errors.
- Còpia amb `CARDIOLAB_ENV=dev sh scripts/backup.sh backups/prova-v1-compose`: correcta, manifest SHA-256 verificat.
- Reconstrucció i `up -d --build --force-recreate --wait`: perfil, sessions, pesatges i SHA-256 de tots els adjunts idèntics al snapshot anterior.
- Després de suprimir una sessió i afegir un pesatge fictici, restauració amb `CARDIOLAB_ENV=dev sh scripts/restore.sh backups/prova-v1-compose --confirm-replace`: correcta. Comparació íntegra amb el snapshot original, inclosos els bytes dels adjunts: **idèntica**.
- Nginx rebutja una petició amb mida declarada de 60.000.000 bytes amb **413 i missatge en català**, sense enviar-ne el cos.
- Configuració de producció revalidada sense accedir al VPS.

No han calgut correccions de codi en aquesta bateria. Les credencials locals aleatòries, les dades de prova i la còpia romanen fora de Git. Els contenidors de desenvolupament queden disponibles a la VM en loopback.

## Actualització de la interfície

- VM: Chromium ha mostrat una edició temporal de `frontend/index.html` i la seva restauració automàticament. L’API ha respost pel mateix origen i cap dels tres contenidors ha canviat d’identificador ni d’hora d’arrencada.
- Producció simulada a la VM: en un clon de prova de la branca `production`, `git pull --ff-only` ha actualitzat l’HTML i els recursos que servia Nginx. L’arxiu `.env`, el contenidor i els recursos de la versió anterior s’han conservat.

## Comprovacions automàtiques

- Backend: autenticació, cookies, CSRF, limitació d’intents, perfil inicial atòmic i idempotent, pesatges, invalidació de sessions en canviar la contrasenya.
- Importació: previsualització sense persistència, confirmació amb JSON original + adjunts, reintents, revisió optimista, correccions parcials, esborrat explícit, ID Garmin i avisos de possibles duplicats.
- Validació: fitxers invàlids o massa grans, JSON incorrecte, camps desconeguts, rangs, fonts, trams superposats, mostres fora d’ordre, dates futures i zones horàries.
- Exportacions, filtre complet, dia de calendari, protecció contra fórmules CSV, descàrregues privades, supressió i invalidació dels vincles.
- Estadístiques: cobertura, zero/desconegut, trot continu amb buits, rangs i límits, períodes sense activitat, pesos i càrregues cardíaques comparables.
- Frontend: compilació TypeScript/Vite i proves Playwright d’escriptori/mòbil. Els dos fluxos han passat sobre el backend local amb dades fictícies.
- Compose: resolució de dev/prod, absència de ports en prod, xarxa privada, connexió exclusiva de web a proxy, TLS/myresolver i noms de volums estables.

## Procediment de regressió amb Docker (executat)

Procediment que es va seguir amb dades fictícies al codi de la v1:

1. `docker compose -f compose.yaml -f compose.dev.yaml up -d --build --wait`.
2. Crear compte fictici amb el CLI, completar perfil i importar els dos exemples amb PNG/CSV ficticis.
3. Guardar recompte de sessions, pesatges i SHA-256 d’un adjunt descarregat.
4. `CARDIOLAB_ENV=dev sh scripts/backup.sh backups/prova-v1`.
5. `docker compose -f compose.yaml -f compose.dev.yaml up -d --build --force-recreate --wait`; comprovar que recompte, perfil i fitxer coincideixen.
6. Afegir una sessió i un pesatge ficticis, suprimir un dels anteriors i restaurar `CARDIOLAB_ENV=dev sh scripts/restore.sh backups/prova-v1 --confirm-replace`.
7. Verificar que es recupera exactament el conjunt anterior i el contingut dels adjunts; provar login després de la restauració.
8. Provar migracions repetides, reinici de MariaDB i resposta del proxy Nginx a càrregues massa grans.

La bateria de còpia, recreació i restauració indicada s’ha executat amb MariaDB i els volums reals de Compose; no s’ha substituït per SQLite.

## VPS

El propietari comprovarà finalment DNS, certificat HTTPS, router de Traefik i IP real. No s’ha accedit al VPS ni s’hi ha desplegat res. Fail2Ban i la futura integració de Work queden fora d’aquesta implementació.

## Permisos de producció

Després de compilar el frontend amb `npm run build` a `frontend/`, executa `sh scripts/test-deploy-permissions.sh` des de l’arrel. La prova reprodueix els permisos de fitxer i directori d’un checkout amb `umask 077`. Arrenca el backend amb un usuari no privilegiat i comprova que Nginx serveix l’HTML, el JavaScript compilat i el favicon després de corregir els permisos dels recursos públics. Fa servir contenidors i fitxers temporals sense els volums de CardioLab. GitHub Actions executa aquesta prova abans de publicar a `production`.
