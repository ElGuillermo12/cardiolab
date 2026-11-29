# Verificació de CardioLab v1

Estat del 29 de novembre de 2026: implementació desada; verificació local passada, pendent de la bateria amb Docker/MariaDB abans de declarar acabada la v1. Totes les proves utilitzen dades fictícies.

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

**Motiu de les proves pendents:** Docker ja està instal·lat i el compte `codex` ja pertany al grup `docker`, però el procés d’aquest xat conserva els grups antics. El socket retorna `permission denied` i `NoNewPrivs=1` impedeix renovar-los amb `sg`. El propietari renovarà la sessió gràfica abans de reprendre les proves. No s’ha donat per verificada la persistència real de MariaDB ni la restauració amb Compose.

## Comprovacions automàtiques

- Backend: autenticació, cookies, CSRF, limitació d’intents, perfil inicial atòmic i idempotent, pesatges, invalidació de sessions en canviar la contrasenya.
- Importació: previsualització sense persistència, confirmació amb JSON original + adjunts, reintents, revisió optimista, correccions parcials, esborrat explícit, ID Garmin i avisos de possibles duplicats.
- Validació: fitxers invàlids o massa grans, JSON incorrecte, camps desconeguts, rangs, fonts, trams superposats, mostres fora d’ordre, dates futures i zones horàries.
- Exportacions, filtre complet, dia de calendari, protecció contra fórmules CSV, descàrregues privades, supressió i invalidació dels vincles.
- Estadístiques: cobertura, zero/desconegut, trot continu amb buits, rangs i límits, períodes sense activitat, pesos i càrregues cardíaques comparables.
- Frontend: compilació TypeScript/Vite i proves Playwright d’escriptori/mòbil. Els dos fluxos han passat sobre el backend local amb dades fictícies.
- Compose: resolució de dev/prod, absència de ports en prod, xarxa privada, connexió exclusiva de web a proxy, TLS/myresolver i noms de volums estables.

## Comprovacions que exigeixen Docker disponible

Després de renovar el grup `docker` de la sessió, a la VM:

1. `docker compose -f compose.yaml -f compose.dev.yaml up -d --build --wait`.
2. Crear compte fictici amb el CLI, completar perfil i importar els dos exemples amb PNG/CSV ficticis.
3. Guardar recompte de sessions, pesatges i SHA-256 d’un adjunt descarregat.
4. `CARDIOLAB_ENV=dev sh scripts/backup.sh backups/prova-v1`.
5. `docker compose -f compose.yaml -f compose.dev.yaml up -d --build --force-recreate --wait`; comprovar que recompte, perfil i fitxer coincideixen.
6. Afegir una sessió i un pesatge ficticis, suprimir un dels anteriors i restaurar `CARDIOLAB_ENV=dev sh scripts/restore.sh backups/prova-v1 --confirm-replace`.
7. Verificar que es recupera exactament el conjunt anterior i el contingut dels adjunts; provar login després de la restauració.
8. Provar migracions repetides, reinici de MariaDB i resposta del proxy Nginx a càrregues massa grans.

Aquestes proves són part de la definició de terminat. La validació de sintaxi de Compose o les proves amb SQLite no les substitueixen.

## VPS

El propietari comprovarà finalment DNS, certificat HTTPS, router de Traefik i IP real. No s’ha accedit al VPS ni s’hi ha desplegat res. Fail2Ban i la futura integració de Work queden fora d’aquesta implementació.
