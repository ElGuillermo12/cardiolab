# Garmin Connect Personal API

A **Dades d’usuari → Garmin Connect**, cada esportista pot desar la seva clau personal i provar la connexió. L’obtenció d’un token confirma que Garmin ha acceptat la clau. El token es descarta al servidor després de cada prova o consulta. Les sessions ja registrades es conserven quan es desconnecta Garmin. [Documentació de Garmin Connect Personal API](https://developer.garmin.com/gc-developer-program/personal/personal-faq/)

A **Registra una sessió → Importa de Garmin Connect**, es consulten fins a 30 activitats recents una vegada per obertura. Les pestanyes **Cinta** i **Força** mostren les activitats del tipus corresponent que encara no tenen un entrenament vinculat al compte. La finestra és de només lectura. **Puja fitxers** continua sent la selecció inicial.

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
