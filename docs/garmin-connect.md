# Garmin Connect Personal API

A **Dades d’usuari → Garmin Connect**, cada esportista pot desar la seva clau personal i provar la connexió. L’obtenció d’un token confirma que Garmin ha acceptat la clau. El token es descarta al servidor després de cada prova o consulta. Les sessions ja registrades es conserven quan es desconnecta Garmin. [Documentació de Garmin Connect Personal API](https://developer.garmin.com/gc-developer-program/personal/personal-faq/)

A **Registra una sessió → Importa de Garmin Connect**, es consulta un bloc de 30 activitats. Es mostren fins a 10 pendents per pestanya després de filtrar els identificadors ja vinculats. **Carrega més activitats** aprofita primer les disponibles a memòria i consulta el següent bloc amb `offset` quan cal. Un bloc ple permet consultar l’anterior encara que no hi hagi cap activitat pendent. Si el darrer bloc té exactament 30 resultats, cal una consulta més per confirmar el final. Les pestanyes **Cinta** i **Força** mostren les activitats del tipus corresponent que encara no tenen un entrenament vinculat al compte. Selecciona una targeta per revisar i confirmar la importació. Amb una clau disponible i vigent, s’obre el selector una sola vegada en entrar. Tancar-lo o rebre un error de consulta no provoca reintents automàtics. Sense configuració o passada la data de caducitat, es prioritza **Puja fitxers**.

La durada es mostra en hores, minuts i segons sencers, a partir de la durada de Garmin. Els títols genèrics reconeguts es mostren en català i els altres noms es conserven tal com els retorna Garmin.

En desar una clau, indica la data de creació i la validesa triada a Garmin, o copia directament la data de caducitat que hi figura. Amb la primera opció, el formulari proposa la data d’avui i una validesa d’un any. Si falten 30 dies o menys, la targeta destaca la caducitat. Quan la data ja ha passat, es mostra «Clau caducada».

La migració `005` conserva les claus existents. Fes servir **Indica la caducitat** per completar la data i **Prova la connexió** per registrar la primera comprovació amb aquest seguiment. En les comprovacions posteriors, la data d’últim èxit només canvia quan Garmin accepta la clau.

## Secret de xifratge al VPS

En una [instal·lació nova](../README.md#si-cardiolab-encara-no-és-al-vps), `sh scripts/init-env.sh` crea un `.env` amb permisos `600` i un secret Fernet aleatori. Si el fitxer ja existeix, el script el conserva. El secret no apareix a la sortida.

El [procediment d’actualització](../README.md#actualització-conservant-bd-i-adjunts) valida el secret amb el backend abans d’aturar cap contenidor. Si falta o és invàlid, restaura l’original des de la còpia privada abans de continuar. Una clau amb format correcte encara ha de coincidir amb la que va xifrar les credencials desades.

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
4. Recarrega la pàgina i comprova que continua indicant **Clau desada** i que el camp ha desaparegut. A **Registra una sessió**, comprova que el selector s’obre i que, després de tancar-lo, pots triar **Puja fitxers**.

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
| Velocitat, potència i dinàmica | Mostres FIT `record` de velocitat, potència, cadència, longitud del pas, contacte amb el terra, oscil·lació i ràtio vertical. Per a cinta i cursa, la cadència en passos/min és 2 × (`cadence` + `fractional_cadence` ja descodificada). Sense part fraccionària es fa servir només l’entera. Sense part entera la mostra és desconeguda. Si falta la mitjana en passos/min de Garmin, s’aplica la mateixa conversió a `avg_cadence` i `avg_fractional_cadence` de la sessió. Les taules tècniques i el FIT original conserven els camps de partida. La longitud del pas i l’oscil·lació es divideixen per 10 per mostrar centímetres. |
| Eix temporal | Segons entre `session.start_time` i `record.timestamp`. Si falta l’inici de sessió, es pren la primera mostra amb instant. Els gràfics interrompen la línia als buits, inclosos els salts de més de dos segons entre mostres. |
| Exercicis, càrregues i descansos | Resums JSON de Garmin i missatges FIT `set`, quan existeixen. Els zeros dels resums i els valors buits del FIT es poden consultar per separat. |

Els gràfics s’alimenten només de l’arxiu desat. Les dades amb significat o unitat sense confirmar es poden consultar a les taules amb el número de camp original i descarregar-les. Al JSON, `sources` conserva els objectes de Garmin, `original_json` inclou el text del detall i les dades vinculades, i `fit` inclou les definicions, valors crus, valors descodificats, unitats i camps derivats pel lector. El mateix JSON inclou el FIT original en Base64, disponible també com a descàrrega binària. Els CSV de les taules codifiquen els valors com a literals JSON. Una cel·la sense contingut indica absència, `null` representa un buit i `0` és un zero registrat. [Esquema de Garmin Connect Personal API](https://developer.garmin.com/gc-developer-program/personal/swagger-docs/) · [SDK FIT de Garmin](https://github.com/garmin/fit-python-sdk)

### Consulta de les sessions desades

Obre **Entrenaments** i tria una sessió importada. **Resum** mostra els totals de la sessió. A **Cor i respiració**, cada barra cobreix el percentatge de la durada total, calculat com a `100 × segons de la zona / durada de la sessió en segons`. Els límits provenen de `time_in_zone.hr_zone_high_boundary` del FIT de sessió. S’indica a part el temps registrat fora dels límits i, si queda durada sense atribuir, la diferència entre el total i la suma dels temps registrats. Si manca la durada total o és zero, el percentatge queda sense calcular.

Toca el gràfic, passa-hi el ratolí o utilitza les fletxes esquerra i dreta amb el gràfic enfocat. Arrossega en horitzontal per ampliar un tram comú i selecciona **Tota la sessió** o prem Esc per restablir-lo. El mínim, la mitjana aritmètica i el màxim es calculen amb les mostres numèriques de l’interval visible, inclosos els zeros. S’ometen els buits. La mitjana de les mostres pot diferir de la que Garmin registra per a la sessió.

**Totes les dades de Garmin** agrupa els camps segons el significat i conserva les lectures de cada font. Les taules de sèries mostren 20 files per pàgina. Es poden desplaçar horitzontalment i permeten saltar a qualsevol pàgina. «Def.» identifica la definició FIT de la fila dins del missatge. A **Dades tècniques** es poden consultar els camps declarats a cada definició.

### Distància i calibratge de la cinta

Garmin descriu l’acció «Calibrate & Save» al rellotge. La documentació consultada i els camps de l’activitat de cinta revisada no proporcionen un indicador fiable que confirmi si es va fer servir en aquella sessió. Els camps que indiquen una activitat introduïda manualment i les correccions d’altitud tenen altres significats. [Manual de Garmin](https://www8.garmin.com/manuals/webhelp/GUID-A315BE5B-E191-4238-9712-D9C368997ADB/EN-US/GUID-86541696-B60E-44BC-9A46-4349C86A1CD8.html) · [Perfil FIT de Garmin](https://developer.garmin.com/fit/).

CardioLab conserva el total de la sessió de Garmin Connect o el total `session.total_distance` del FIT local i, si hi ha mostres, l’últim `record.distance`. Conserva també els fitxers originals. Les distàncies poden diferir, i el calibratge queda **desconegut** sense evidència explícita. Si vas introduir la distància final al rellotge, pots confirmar-ho opcionalment en importar des de Garmin Connect.

La vista de detall i el resum de l’exportació indiquen `distance_calibration`: `confirmed` per a una confirmació de l’usuari, `unknown` si no consta i `not_applicable` fora de cinta. Una confirmació antiga es conserva. Un `manual_distance: false` antic només indica que no consta cap confirmació.

### Actualització i fitxers locals

**Accions → Actualitza des de Garmin** demana confirmació. `POST /api/workouts/{id}/refresh?revision=…` comprova la propietat, busca l’activitat pel mateix identificador i valida de nou el detall, la resposta de plans i el FIT. Un error de font, un canvi de clau o una revisió obsoleta impedeixen substituir les dades. La transacció actualitza l’arxiu, el document normalitzat i la data, mantenint ID, pla, valoració, marca de calibratge i adjunts. La nova consulta dels gràfics i les estadístiques utilitza aquests resultats. La cerca s’atura si Garmin repeteix el bloc o supera 100 blocs anteriors.

**Registra una sessió → Puja fitxers** envia un FIT de fins a 8 MiB en el camp multipart `file` de `POST /api/import-fit`. S’admet una sola sessió, de cinta, força o cursa. L’hora FIT es representa a Europe/Madrid. El resum utilitza la sessió del FIT. La importació és idempotent pel SHA-256 dels bytes dins de cada espai. **Totes les dades del FIT** permet consultar les fonts existents. No es consulta Garmin ni es dedueix cap vincle amb una sessió manual. El fitxer i les lectures es conserven en només lectura. Per substituir un FIT local cal importar el fitxer corregit i revisar les dues sessions abans d’eliminar-ne cap.

### Exportació per a l’entrenador

Les descàrregues del menú **Accions** inclouen la sessió sencera, independentment del zoom i la pàgina. L’API comprova els permisos a cada petició. L’entrenador ha d’indicar l’esportista assignat amb `athlete_id`. La revocació impedeix noves consultes i descàrregues. Els fitxers ja descarregats poden contenir informació privada de salut i del dispositiu.

| `GET /api/workouts/{id}/garmin/export` | Contingut |
|---|---|
| `?format=json` | JSON complet per a l’entrenador amb `export_version: 2`. |
| `?format=zip` | Totes les taules en CSV, incloses les definicions FIT. |
| `?format=csv&table=fit:20` | Una taula individual, en aquest exemple les mostres del rellotge. Cada CSV utilitza UTF-8 amb BOM i el separador `;`. |
| `?format=fit` | Els bytes originals del FIT desat. |

El JSON inclou `origin` (`garmin`, `fit` o `demo`) i `workout`, el document normalitzat amb el pla i la valoració si existeixen. En una pujada FIT no hi ha respostes de Connect i `sources` és buit. El JSON conserva els camps anteriors i afegeix una versió pròpia de l’exportació. `version` continua indicant la versió de l’arxiu intern. El format d’importació manual i les exportacions generals de CardioLab es mantenen.

1. Comença per `summary`. Conté identificador, modalitat, inici local en format ISO 8601, indicador de distància manual i mètriques. A `metrics`, cada lectura inclou `value`, `unit`, `source` i `kind`. Quan es coneix la lectura de partida, també indica el camp, el valor original, la unitat i la conversió. El ritme derivat inclou `calculation` i `inputs`. `last_record_distance` selecciona l’última distància numèrica de la sèrie. `zone_calculations` documenta els càlculs de les zones.
2. Consulta `categories` per localitzar camps de `session`, `heart`, `movement`, `power`, `laps`, `sets`, `samples` i `technical`. Cada entrada indica taula, font, ruta, camps i recompte. El punt separa nivells, `[]` recorre una llista i `*` indica tots els missatges FIT. Per consultar un valor del detall, parteix de `sources.detail` i segueix el nom del camp, per exemple `summaryDTO.averageHR`. Les unitats es consulten per taula a `json_fields` o al diccionari `fields` de cada missatge FIT. Una unitat nul·la indica que no s’ha confirmat.
3. Per a les mostres, recorre `fit.messages["20"].rows` en ordre. Cada fila conserva `definition`, `values` amb els valors descodificats i l’instant quan consta, `raw` amb els originals i `derived` amb els camps calculats pel lector. La taula de definicions agrupa `definitions` per identificador de missatge i de definició. Les voltes, els trams i les sèries segueixen la mateixa estructura als missatges corresponents.
4. Conserva la distinció de `missing_values` entre zero numèric, valor nul i clau absent. Una cadena buida, una llista buida i un objecte buit conserven el seu tipus. `fit_original_base64` permet recuperar el binari original.

### Contrast dels gràfics

A la VM s’han contrastat les lectures de freqüència cardíaca, velocitat, dinàmica, potència i temperatura amb les sèries FIT oficials disponibles i els totals amb els JSON de l’API. Les dues activitats de referència no inclouen una sèrie ni un valor agregat de respiració amb un camp de significat confirmat. Els missatges FIT de semàntica desconeguda continuen disponibles com a dades i es podran contrastar si se n’identifica la font. Queda pendent comparar la presentació i el conjunt de gràfics amb el visor web de Garmin Connect.

### Actualització i còpies

La migració `006` afegeix `garmin_imports` a la base de dades existent. La taula conté l’arxiu comprimit i el FIT original i queda inclosa al `database.sql` que genera el mecanisme de [còpia i restauració](../README.md#còpies-i-restauració-coherent). Actualitza el backend amb el [procediment d’actualització](../README.md#actualització-conservant-bd-i-adjunts), conservant la configuració i els volums. L’esportista i els entrenadors assignats poden recuperar les dades desades encara que la clau s’hagi eliminat o hagi caducat.
