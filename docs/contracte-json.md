# Contracte JSON de CardioLab · v1

Tots els exemples són ficticis. Les claus i els identificadors són tècnics i estables; els textos introduïts es conserven literalment. La interfície, les validacions i les exportacions tabulars són en català.

El fitxer `examples/sessio-completa.json` inclou pla, objectius, trams vinculats, mètriques amb fonts alternatives, mostres amb un buit conegut, recuperació i valoració. `examples/sessio-parcial.json` demostra un resum vàlid sense pla ni trams. L’esquema JSON Schema generat és a `docs/schema-v1.json` i també s’inclou en l’OpenAPI privat.

La importació desa la sessió a l’espai de l’esportista autenticat. Els identificadors de sessió i Garmin, els avisos de duplicat i els rebuts dels reintents es resolen dins d’aquell espai. Si dos esportistes importen el mateix JSON, cadascun obté una sessió independent. [Usuaris i permisos](usuaris-i-permisos.md).

## Sobre de sessió

- `schema_version`: enter `1`.
- `id`: identificador estable (1–80 caràcters ASCII alfanumèrics, guió o guió baix). Genera un UUID per a cada sessió nova i reutilitza’l per corregir-la.
- `local_date`: data real de l’entrenament, `AAAA-MM-DD`. Obligatòria en una alta, no futura. No és la data del missatge.
- `local_time`: opcional, `HH:MM` o `HH:MM:SS`. No s’inventa una hora quan només es coneix el dia.
- `occurred_at`: instant amb desplaçament UTC, només si es coneix. `timezone` és aleshores obligatori (p. ex. `Europe/Madrid`). El backend comprova que correspon a la data/hora local, inclosos els canvis d’hora, i el normalitza a UTC.
- `date_source`: procedència de la data, inclosa una referència inequívoca del xat.
- `garmin_id`: ID extern opcional i únic dins de l’espai esportiu. Si ja existeix, la previsualització identifica la sessió canònica a corregir.
- `modality`: `treadmill` per defecte, `outdoor` per a exterior o `strength` per a força.
- `status`: `completed`, `partial` o `interrupted`.
- `plan`: objecte o `null` (pla desconegut).
- `resultado`: objecte; admet un resum parcial sense cap mètrica obligatòria.

## Pla i objectius

El formulari converteix hores, minuts i segons en segons (3.600 × hores + 60 × minuts + segons), quilòmetres en metres (× 1.000) i ritme en segons/km (60 × minuts + segons). Per exemple, 1 h 2 min 3 s, 2,5 km i 6 min 15 s/km corresponen a `3723`, `2500` i `375` per a `duration_s`, `distance_m` i `pace_avg_s_km`. Els límits dels objectius i les diferències segueixen aquestes mateixes unitats normalitzades. Usa números JSON amb punt decimal, sense afegir ni símbols ni unitats. Un zero dins del rang és una dada. Omet la mètrica desconeguda. La mínima no pot superar la mitjana ni la màxima, i la mitjana no pot superar la màxima quan consten.

El pla és opcional per a totes les modalitats i fonts. Per afegir-ne un a una sessió existent, obre **Accions → Objectius en JSON**. Enganxa només l’objecte següent, sense embolcall. En importar una sessió JSON sencera posa aquest mateix objecte a `plan`.

```json
{
  "objective": "Alternar caminada i cursa",
  "description": "Exemple fictici amb dos trams",
  "instructions": "Registra els canvis respecte del pla.",
  "targets": {
    "duration_s": {"kind": "range", "min": 1740, "max": 1860},
    "distance_m": {"kind": "min", "value": 2500},
    "hr_avg_bpm": {"kind": "exact", "value": 135, "rule": "neutral"}
  },
  "segments": [
    {"id": "inici", "activity": "walk", "targets": {"duration_s": {"kind": "exact", "value": 600}}},
    {"id": "cursa", "activity": "run", "targets": {"speed_avg_kmh": {"kind": "min", "value": 7}}}
  ]
}
```

Per programar un marge de ±60 s sobre 1.800 s, utilitza el rang inclusiu de l’exemple. Els valors són nombres en les unitats de la taula inferior. Omet objectius desconeguts. No afegeixis claus lliures. El títol admet fins a 4.000 caràcters, la descripció i les instruccions fins a 8.000 cadascuna. Es permeten fins a 500 trams amb ID únic d’1 a 100 caràcters. Tots els camps del pla són opcionals.

`PUT /api/workouts/{id}/plan` rep `{"revision":1,"plan":{"objective":"Cursa suau"}}`. Utilitza la revisió llegida al detall, la sessió de l’esportista i la capçalera CSRF. Substitueix tot el pla. Un camp buit a la interfície envia `plan: null`. Si hi ha trams realitzats amb `planned_id`, cal mantenir els identificadors referenciats. Una revisió antiga dona 409. Un pla invàlid dona 422. Només s’escriuen el pla i la revisió. Si una importació antiga conté la mètrica només a l’arxiu, la comparació la llegeix sense modificar el resultat. A la resposta de consulta, `comparisons[clau].value` és el valor comparat o `null`. Sense objectius, `comparisons` és buit. Les comparacions de sessió utilitzen verd per a objectiu assolit, vermell per a fora del límit i gris per a lectura absent o neutra. Els trams sense correspondència explícita queden sense associar.

`plan` té `objective`, `description`, `instructions`, `targets` i `segments`. Els tres textos són opcionals. `targets` indexa objectius per clau de mètrica:

```json
{
  "duration_s": {"kind": "max", "value": 1800, "rule": "at_most"},
  "hr_avg_bpm": {"kind": "range", "min": 120, "max": 150, "rule": "match"}
}
```

- `kind=exact`: valor concret. Diferència = resultat − valor. `rule` determina si s’espera coincidència (`match`), almenys aquell valor (`at_least`), com a màxim (`at_most`) o només una comparació descriptiva (`neutral`).
- `kind=min` / `max`: límit inferior / superior. El límit preval sobre una regla genèrica; `neutral` desactiva la valoració.
- `kind=range`: `min` i `max` obligatoris, ordenats; `value` absent o nul. Diferència zero dins del rang; fora, desviació respecte del límit rebasat. Només és favorable dins del rang, llevat de `neutral`.
- Un resultat desconegut sempre té diferència desconeguda i cap judici favorable/desfavorable.

Els trams previstos tenen `id`, `activity` (`walk`, `run`, `rest`, `unknown`), `description` i `targets`. Els ID són únics dins de la sessió. No es converteixen automàticament en trams realitzats.

## Resultat i fonts

`resultado.metrics` indexa mesures per clau. Cada valor és `null` o un objecte:

```json
{
  "value": 2820,
  "source": "garmin",
  "kind": "estimated",
  "file": "resum-garmin.png",
  "alternatives": [{"value": 2833, "source": "treadmill", "kind": "observed", "file": "resum-cinta.png"}]
}
```

`source`: `garmin`, `fit`, `treadmill`, `user`, `calculated`, `unknown`. `kind`: `observed`, `estimated`, `calculated`. `file` és el nom del fitxer d’evidència, no una ruta del servidor. Les alternatives preserven les discrepàncies. Es tria per defecte Garmin → FIT → cinta → usuari → càlcul → desconegut. Per a `incline_max_pct`, cinta té prioritat sobre Garmin. Entre fonts iguals, es manté el primer valor. Per corregir una font equivocada, modifica o elimina també l’alternativa corresponent: el normalitzador torna a aplicar la prioritat.

Zero és un valor. `null` significa desconegut. No es calculen desnivell ni trams a partir del pendent màxim o de la FC. No s’estima automàticament cap mètrica absent.

| Clau | Unitat | Rang admès |
|---|---|---|
| duration_s | segons | 0–86400 |
| distance_m | metres | 0–500000 |
| calories_kcal | kcal estimades | 0–20000 |
| hr_min_bpm, hr_avg_bpm, hr_max_bpm | batecs/min (mínima, mitjana i màxima) | 20–260 |
| resp_min_bpm, resp_avg_bpm, resp_max_bpm | respiracions/min (mínima, mitjana i màxima) | 0–200 |
| speed_avg_kmh, speed_max_kmh | km/h | 0–60 |
| pace_avg_s_km, pace_best_s_km | segons/km | 0–7200 |
| incline_max_pct | % cinta | −30–50 |
| elevation_gain_m | m proporcionats per la font | 0–20000 |
| power_avg_w, power_max_w | W | 0–5000 |
| cadence_spm | passos/min | 0–300 |
| stride_m | metres | 0–5 |
| vertical_oscillation_cm | cm | 0–30 |
| ground_contact_ms | ms | 0–2000 |
| vertical_ratio_pct | % | 0–50 |
| aerobic_effect, anaerobic_effect | índex Garmin | 0–5 |
| recovery_s | segons estimats | 0–604800 |

Les mitjanes de FC i velocitat no poden superar el màxim corresponent.

`resultado.segments`: llista opcional amb `id`, `planned_id` opcional, `start_s`, `end_s`, `activity`, `source`, `evidence`, `speed_kmh`, `incline_pct`, `hr_avg_bpm`. Els temps són segons des de l’inici. Els trams han d’estar ordenats, sense superposicions i dins de la durada coneguda. Un tipus conegut necessita una font o evidència explícita. `planned_id` només s’accepta si el tram previst existeix. Un buit és desconegut, no una pausa inferida.

`resultado.samples`: objecte per clau de mètrica amb mostres `{time_s, value, source, gap_before}`. Valors nuls i `gap_before=true` trenquen les corbes; no es connecten els buits coneguts. El temps és estrictament creixent i no supera la durada. Límit: 20.000 mostres per sèrie; JSON màxim 4 MiB. `hr_avg_bpm` s’utilitza com a clau de la sèrie de FC (el valor de cada mostra és la FC instantània, no una mitjana calculada per l’app).

`resultado.recovery`: llista de mesures `{protocol, after_s, drop_bpm, hr_bpm, source}`. Protocol i temps són obligatoris. No es comparen protocols diferents com si fossin equivalents.

`changes`, `observations` i `assessment` són independents de les mesures. `assessment` té `text` i `status` (`favorable`, `mixed`, `unfavorable`, `neutral`). CardioLab no inventa una valoració ni prescriu la sessió següent.

## Previsualització, confirmació i correccions

`POST /api/workouts/preview`, multipart: `document` (text JSON), `files` repetit, `imported=true` per conservar el JSON original, `removed` (array JSON d’ID d’adjunts per suprimir). Valida el conjunt sense persistir-lo. Retorna les dades normalitzades, avisos de possibles duplicats, diferències abans/després i `revision`.

En obrir una sessió per editar-la manualment, conserva la `revision` de `GET /api/workouts/{id}`. Envia-la com a `expected_revision` tant a la previsualització com a la confirmació. Si la sessió ha canviat, l’API respon amb 409 i demana recarregar-la. En una importació de JSON parcial es pot ometre aquest camp a la previsualització perquè aquesta parteixi de l’estat vigent.

`POST /api/workouts` exigeix `expected_revision` i un `request_id` únic de l’operació. Per a una alta o reimportació, fes servir la revisió retornada per la previsualització. Tots els canvis de BD i metadades dels fitxers es confirmen en una transacció. Repetir exactament una confirmació amb el mateix `request_id` retorna el rebut desat; reutilitzar-lo amb altres dades retorna 409. Reimportar el mateix ID no crea una segona sessió. Coincidències de data/durada només generen avisos, no fusions.

Una correcció és una fusió recursiva:

- Camp omès: conserva el valor anterior.
- `null`: esborra expressament un valor nullable (p. ex. `plan`, una mètrica, un text o la valoració).
- Arrays: substitució completa; `[]` els buida.
- Diccionaris: fusió per clau. Per esborrar totes les mostres, envia cada sèrie existent com a `[]`; `{}` no elimina les claus anteriors.
- Camps obligatoris (`id`, `local_date`, `resultado`) no admeten `null`.
- Suprimir un adjunt requereix el seu ID a `removed`. No suprimeix altres adjunts; eliminar la sessió suprimeix tots els vincles i rebuts.

Fitxers: PNG, JPEG, WebP verificats amb descodificació, i CSV UTF-8. Fins a 12 adjunts nous, 10 MiB cadascun i 40 MiB totals. El JSON original també compta en el total. Les captures i els CSV no s’extreuen. Els blobs es desen per SHA-256 en un volum privat abans de confirmar la BD: un error pot deixar un blob orfe, però cap sessió incompleta ni fitxer públic. `gc-files`, amb backend aturat, elimina els orfes. La mateixa parella contingut/nom es deduplica dins de la sessió.

## Exportació

JSON individual: el document normalitzat, importable directament. JSON múltiple: `{ "schema_version": 1, "sessions": [ ... ] }`; importa individualment cada element de `sessions`. L’importador rebutja el sobre múltiple amb un missatge en català. Es conserven el pla, les mesures, alternatives, trams vinculats, mostres, protocols, textos i noms de fitxer d’origen. Els binaris no s’inclouen: es descarreguen des del detall; per restaurar tots els vincles i fitxers cal una còpia de BD + volum d’adjunts.

CSV: UTF-8 amb BOM, delimitador `;`, una fila per sessió, decimals amb punt per facilitar l’anàlisi. Capçaleres en català. Inclou ID, data local, estat, objectiu i indicacions, valoració i estat; per a cada mètrica, valor en la unitat del contracte, font efectiva, objectiu i diferència; minuts confirmats caminant/corrent, trot continu i cobertura completa. Els camps desconeguts queden buits. Els textos que poden activar fórmules de fulls de càlcul porten un apòstrof protector. CSV no inclou alternatives, mostres ni el detall complet de trams: utilitza JSON per conservar-los.

L’exportació del filtre retorna tot el conjunt i correspon al dia seleccionat o al mes visible del calendari, intersectat amb el rang de dates. La interfície desactiva l’exportació del filtre quan les dates no tenen intersecció. L’exportació completa continua disponible. Tots els endpoints de dades, exports, documentació i fitxers requereixen autenticació.


## Mètriques efectives en consultes i exportacions

Es prioritza la lectura desada. Si falta, les consultes recuperen la mètrica normalitzada del resum Garmin o FIT arxivat i la seva procedència, quan estan disponibles. Si també falta el ritme mitjà i hi ha velocitat mitjana positiva, es calcula com `3600 / speed_avg_kmh` en s/km sempre que el resultat sigui dins del rang del contracte. Un zero explícit es conserva i una velocitat zero no permet calcular el ritme. Cap d’aquestes operacions modifica el document, el FIT o el JSON original.

Les comparacions entre sessions, els objectius i `sport_evolution` fan servir les mateixes lectures efectives. Les comparacions indiquen la lectura i la procedència quan es recupera de l’arxiu o es calcula. El JSON general incorpora les lectures efectives en el format importable, amb `source: "calculated"` i `kind: "calculated"` per al ritme derivat. El CSV general mostra «Càlcul» a la columna de font. Al JSON complet de Garmin, `summary.metrics` incorpora la procedència i, per al ritme derivat, la fórmula i la velocitat que hi intervé. Es conserven `workout`, `sources`, `original_json` i el binari original.
