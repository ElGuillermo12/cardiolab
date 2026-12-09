# Garmin Connect Personal API

A **Dades d’usuari → Garmin Connect**, cada esportista pot desar la seva clau personal i provar la connexió. L’obtenció d’un token confirma que Garmin ha acceptat la clau. El token es descarta al servidor després de cada prova o consulta. Les sessions ja registrades es conserven quan es desconnecta Garmin. [Documentació de Garmin Connect Personal API](https://developer.garmin.com/gc-developer-program/personal/personal-faq/)

A **Registra una sessió → Importa de Garmin Connect**, es consulten fins a 30 activitats recents una vegada per obertura. Les pestanyes **Cinta** i **Força** mostren les activitats del tipus corresponent que encara no tenen un entrenament vinculat al compte. Selecciona una targeta per revisar i confirmar la importació. **Puja fitxers** continua sent la selecció inicial.

La durada es mostra en hores, minuts i segons sencers, a partir de la durada de Garmin. Els títols genèrics reconeguts es mostren en català i els altres noms es conserven tal com els retorna Garmin.

En desar una clau, indica la data de creació i la validesa triada a Garmin, o copia directament la data de caducitat que hi figura. Amb la primera opció, el formulari proposa la data d’avui i una validesa d’un any. Si falten 30 dies o menys, la targeta destaca la caducitat. Quan la data ja ha passat, es mostra «Clau caducada».

La migració `005` conserva les claus existents. Fes servir **Indica la caducitat** per completar la data i **Prova la connexió** per registrar la primera comprovació amb aquest seguiment. En les comprovacions posteriors, la data d’últim èxit només canvia quan Garmin accepta la clau.

## Secret de xifratge al VPS

Segueix el [procediment d’actualització que conserva la base de dades i els adjunts](../README.md#actualització-conservant-bd-i-adjunts). La migració `004` afegeix la taula `garmin_credentials` als volums existents. Configura el secret **abans** d’arrencar el backend nou. Si ja hi ha un valor a `.env`, conserva’l.

```sh
cd ~/cardiolab
(
  set -eu
  umask 077
  test -f .env
  chmod 600 .env
  if grep -q '^GARMIN_ENCRYPTION_KEY=' .env; then
    printf '%s\n' 'GARMIN_ENCRYPTION_KEY ja és a .env. Conserva el valor existent.'
  else
    clau=$(openssl rand -base64 32)
    printf '\nGARMIN_ENCRYPTION_KEY=%s\n' "$(printf '%s' "$clau" | tr '+/' '-_')" >> .env
  fi
)
```

Aquest secret del servidor és diferent de la clau personal que introdueix cada esportista. CardioLab xifra les claus personals amb Fernet i desa només el contingut xifrat a MariaDB. El backend rep el secret des de `.env`. Desa’n una còpia al gestor de secrets, separada del bolcat de MariaDB i dels adjunts, i conserva el mateix valor entre reinicis i versions. En una restauració, recupera el secret que correspon a la còpia abans d’arrencar el backend. Si es perd, caldrà tornar a introduir les claus personals afectades. Mantén `.env` fora de Git i utilitza `docker compose … config -q` per validar la configuració.

Si la versió ja està desplegada i acabes d’afegir el secret, aplica’l recreant el backend sobre els mateixos volums.

```sh
cd ~/cardiolab
docker compose -p cardiolab -f compose.yaml -f compose.prod.yaml up -d --wait backend
```

El backend necessita sortida HTTPS cap a `personal.connectapi.garmin.com`. Compose li proporciona sortida a través de la xarxa `garmin_egress`. MariaDB continua a la xarxa interna. La configuració de Traefik i el senyal de Fail2Ban es mantenen. [Referència de Fail2Ban](FAIL2BAN-VPS.md)

## Comprovació amb una clau real al VPS

1. Obre CardioLab amb el teu compte d’esportista i ves a **Dades d’usuari → Garmin Connect**.
2. Introdueix la clau personal i prem **Desa la clau**. Hauries de veure **Clau desada**.
3. Prem **Prova la connexió**. Amb una clau vàlida i Garmin disponible, apareix «Connexió amb Garmin Connect correcta». Una clau rebutjada o una incidència temporal mostren avisos diferents.
4. Recarrega la pàgina i comprova que continua indicant **Clau desada** i que el camp ha desaparegut. A **Registra una sessió**, **Puja fitxers** segueix seleccionada.

Per provar la baixa i la substitució, utilitza un compte de prova amb una clau fictícia. Eliminar la clau de CardioLab desconnecta el compte local. Si també la vols revocar a Garmin, fes-ho a la configuració de Garmin Connect. [Gestió de la clau a Garmin](https://developer.garmin.com/gc-developer-program/personal/personal-faq/)

## Importació i fonts de les dades

Selecciona una activitat a **Registra una sessió → Importa de Garmin Connect** i confirma-la. Si vas introduir la distància de cinta al rellotge, marca-ho a la confirmació. CardioLab desa l’activitat quan ha obtingut l’entrada del llistat, el detall, la resposta dels entrenaments vinculats i el FIT original. Una resposta correcta amb una llista de plans buida es conserva. Si falla una font, la sessió continua pendent i es pot tornar a provar la importació. El servidor reutilitza la sessió ja creada si es repeteix la confirmació del mateix identificador Garmin dins del compte.

| Dada | Font i tractament |
| --- | --- |
| Durada, distància final, velocitats, freqüència cardíaca i calories | Primer el resum del detall JSON, després el llistat i finalment el missatge FIT `session`. Les velocitats es converteixen de m/s a km/h multiplicant per 3,6. La procedència manual de la distància es pot indicar a la confirmació. |
| Distància de les mostres | `record.distance` al FIT. Es conserva separadament del total de sessió. |
| Cor i respiració | `record.heart_rate` i, si hi són, `record.enhanced_respiration_rate` o `record.respiration_rate`. Si només hi ha respiració agregada, es mostra el valor del resum. |
| Temps per zones de freqüència cardíaca | `hrTimeInZone_*` del llistat o índexs de `time_in_zone.time_in_hr_zone` referits a la sessió del FIT. |
| Caminar, córrer i aturat | `split_summary.total_timer_time` del FIT o `splitSummaries.duration` del detall, segons la classificació de Garmin. |
| Velocitat, potència i dinàmica | Mostres FIT `record` de velocitat, potència, cadència, longitud del pas, contacte amb el terra, oscil·lació i ràtio vertical. La cadència es mostra en cicles per minut del FIT. La longitud del pas i l’oscil·lació es divideixen per 10 per mostrar centímetres. |
| Eix temporal | Segons entre `session.start_time` i `record.timestamp`. Si falta l’inici de sessió, es pren la primera mostra amb instant. Els gràfics interrompen la línia als buits, inclosos els salts de més de dos segons entre mostres. |
| Exercicis, càrregues i descansos | Resums JSON de Garmin i missatges FIT `set`, quan existeixen. Els zeros dels resums i els valors buits del FIT es poden consultar per separat. |

Els gràfics s’alimenten només de l’arxiu desat. Les dades amb significat o unitat sense confirmar es poden consultar a les taules amb el número de camp original i descarregar-les. Al JSON, `sources` conserva els objectes de Garmin, `original_json` inclou el text del detall i les dades vinculades, i `fit` inclou les definicions, valors crus, valors descodificats, unitats i camps derivats pel lector. El mateix JSON inclou el FIT original en Base64, disponible també com a descàrrega binària. Els CSV de les taules codifiquen els valors com a literals JSON. Una cel·la sense contingut indica absència, `null` representa un buit i `0` és un zero registrat. [Esquema de Garmin Connect Personal API](https://developer.garmin.com/gc-developer-program/personal/swagger-docs/) · [SDK FIT de Garmin](https://github.com/garmin/fit-python-sdk)

### Contrast dels gràfics

A la VM s’han contrastat les lectures de freqüència cardíaca, velocitat, dinàmica, potència i temperatura amb les sèries FIT oficials disponibles i els totals amb els JSON de l’API. Les dues activitats de referència no inclouen una sèrie ni un valor agregat de respiració amb un camp de significat confirmat. Els missatges FIT de semàntica desconeguda continuen disponibles com a dades i es podran contrastar si se n’identifica la font. Queda pendent comparar la presentació i el conjunt de gràfics amb el visor web de Garmin Connect.

### Actualització i còpies

La migració `006` afegeix `garmin_imports` a la base de dades existent. La taula conté l’arxiu comprimit i el FIT original i queda inclosa al `database.sql` que genera el mecanisme de [còpia i restauració](../README.md#còpies-i-restauració-coherent). Actualitza el backend amb el [procediment d’actualització](../README.md#actualització-conservant-bd-i-adjunts), conservant la configuració i els volums. L’esportista i els entrenadors assignats poden recuperar les dades desades encara que la clau s’hagi eliminat o hagi caducat.
