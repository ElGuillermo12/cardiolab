# Verificació de CardioLab v1

Estat del 29 de novembre de 2026: implementació i bateria local amb Docker/MariaDB verificades. Les comprovacions específiques del VPS corresponen al propietari. Totes les proves utilitzen dades fictícies.

## Resultats executats a la VM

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

## Publicació independent de la interfície

- La migració inicial ha recreat només Nginx a la VM. El backend i MariaDB han conservat els seus contenidors.
- Una edició temporal de `.local/web/index.html` s’ha vist a l’inici i en una ruta interna fins i tot amb una petició amb `If-Modified-Since`.
- `sh scripts/publish-web.sh` ha compilat i publicat els fitxers. S’han comprovat l’HTML, els recursos versionats, el 404 d’un recurs inexistent i `/api/health`. Els tres contenidors han mantingut l’identificador i l’hora d’arrencada durant l’edició i la publicació.

## Comprovacions automàtiques

- Backend: autenticació, cookies, CSRF, limitació d’intents, perfil inicial atòmic i idempotent, pesatges, invalidació de sessions en canviar la contrasenya.
- Importació: previsualització sense persistència, confirmació amb JSON original + adjunts, reintents, revisió optimista, correccions parcials, esborrat explícit, ID Garmin i avisos de possibles duplicats.
- Validació: fitxers invàlids o massa grans, JSON incorrecte, camps desconeguts, rangs, fonts, trams superposats, mostres fora d’ordre, dates futures i zones horàries.
- Exportacions, filtre complet, dia de calendari, protecció contra fórmules CSV, descàrregues privades, supressió i invalidació dels vincles.
- Estadístiques: cobertura, zero/desconegut, trot continu amb buits, rangs i límits, períodes sense activitat, pesos i càrregues cardíaques comparables.
- Frontend: compilació TypeScript/Vite i proves Playwright d’escriptori/mòbil. Els dos fluxos han passat sobre el backend local amb dades fictícies.
- Compose: resolució de dev/prod, absència de ports en prod, xarxa privada, connexió exclusiva de web a proxy, TLS/myresolver i noms de volums estables.

## Procediment de regressió amb Docker (executat)

Per repetir les proves sobre dades fictícies a la VM:

1. `sh scripts/publish-web.sh` i `docker compose -f compose.yaml -f compose.dev.yaml up -d --build --wait`.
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
