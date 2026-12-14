# Origen dels gràfics i de les dades visibles

Els números de CardioLab surten de les sessions i dels pesatges desats a MariaDB. Aquesta guia relaciona els noms que es veuen a la pantalla amb els camps del document de sessió o de l’API privada. Els [criteris estadístics](estadistiques.md) detallen les fórmules i el [contracte JSON](contracte-json.md) defineix les unitats, els formats i les fonts admeses.

Cada pantalla consulta l’espai autoritzat. L’esportista veu el seu, l’entrenador veu el de l’esportista seleccionat i el convidat veu la mostra fictícia. La mostra usa l’última sessió com a data de referència inicial dels gràfics. [Usuaris i permisos](usuaris-i-permisos.md).

## Com entren les dades

1. Una sessió s’introdueix manualment o s’importa des d’un JSON. La previsualització valida i normalitza el document. Un cop confirmat, l’API desa el resultat de la validació. L’historial, els gràfics i les comparacions llegeixen la versió desada més recent.
2. `plan` conté l’objectiu, la descripció, les indicacions, els objectius numèrics i els trams previstos. `resultado` conté les mètriques, els trams realitzats, les mostres, la recuperació i els textos. La valoració general és el text i l’estat aportats a `resultado.assessment`. Els colors de cada objectiu es calculen per separat.
3. Cada mètrica pot indicar la font amb `source`, el tipus de lectura amb `kind` i el fitxer d’evidència amb `file`. Si hi ha diverses lectures, es dona prioritat a Garmin, cinta, usuari, càlcul i font desconeguda, en aquest ordre. Per al pendent màxim, la cinta passa davant de Garmin. En cas d’empat es conserva la primera lectura. Al detall es poden consultar les fonts alternatives.
4. Les captures i els CSV adjunts es conserven com a evidència. Els valors representats han d’estar introduïts als camps de la sessió. Un nom de fitxer a `file` indica l’origen declarat del valor.

## Inici i Entrenaments

| Què es mostra | D’on surt |
|---|---|
| **Sessions dels últims 90 dies**, **Temps acumulat** i **Distància acumulada** | `GET /api/statistics`, camp `treadmill.volume` (només cinta). El període per defecte va d’avui menys 89 dies fins avui, inclosos els extrems. Es compten les sessions registrades i se sumen els valors coneguts de `duration_s` i `distance_m`. El recompte de sessions amb dada surt de `duration_s_coverage` i `distance_m_coverage`. |
| **Últim entrenament** | Primera sessió de `GET /api/workouts`, que ordena de més recent a més antiga per data local, hora local si consta i ID com a desempat. Aquesta targeta pot mostrar una sessió anterior als últims 90 dies. |
| **Pla**, **resultats generals** i **resultats específics** de la targeta | Pla i límits de `document.plan`. Durada amb segons sencers, FC mitjana i màxima i, segons `modality`, calories estimades per a força o distància per a cinta. Els valors provenen de `document.resultado.metrics`. Els resultats específics mostren el valor mesurat per a cada mètrica amb objectiu i el judici de l’API a `comparisons`. |
| **Temps per sessió** i **Distància per sessió** | `GET /api/statistics`, camp `treadmill.evolution` (només cinta), en el període de 90 dies. Cada punt correspon a una sessió i utilitza `duration_s / 60` en minuts o `distance_m / 1000` en km. En clicar un punt s’obre la sessió corresponent. |
| **Últim pes registrat** | `GET /api/me` per al perfil propi o `GET /api/sport-profile` per a un perfil de lectura, camp `last_weight`. És el pesatge amb la data més recent i, si n’hi ha més d’un aquell dia, el darrer registrat. |
| **Historial** i **Calendari** | `GET /api/workouts`. Tant aquesta consulta com `GET /api/export` admeten `modality=treadmill` o `modality=strength` (omet el paràmetre per a Tot), `order=asc` o `desc`, `start`, `end` i `day`. Els filtres de dates consulten `local_date` i l’ordre es pot invertir. El calendari agrupa les sessions per dia local i compta les que compleixen el filtre. |

## Detall d’un entrenament

La pantalla rep `GET /api/workouts/{id}`. L’API retorna el document desat, la revisió, els adjunts, les comparacions amb el pla i el resum d’activitat.

Quan `garmin_import` és cert, el detall utilitza `GET /api/workouts/{id}/garmin` per consultar l’arxiu local. Vegeu [fonts de Garmin, càlculs dels gràfics i exportacions](garmin-connect.md#importació-i-fonts-de-les-dades). La taula següent descriu el detall de les altres sessions.

| Què es mostra | D’on surt |
|---|---|
| **Data**, **estat**, **procedència de la data** i **modalitat** | `local_date`, `local_time`, `status`, `date_source` i `modality` del document. La data i l’hora són les de l’entrenament. |
| **Resultat**, **font**, **objectiu** i **diferència** | `resultado.metrics`, `plan.targets` i `comparisons`. Per a un valor puntual, la diferència és resultat menys objectiu. Per a un rang, és zero dins del rang i, fora, es calcula respecte del límit superat. La regla de l’objectiu determina el judici. |
| **Trams previstos i realitzats** | `plan.segments` i `resultado.segments`. Cada tram realitzat que té `planned_id` apareix a la mateixa fila que el tram previst corresponent. Els trams sense vincle o sense resultat també es mostren. |
| **FC durant la sessió** | `resultado.samples.hr_avg_bpm` o `hr_max_bpm` si falta la primera sèrie. Cada punt és el valor de FC registrat a l’instant `time_s`, mostrat en minuts transcorreguts. El nom de la clau no fa que l’app calculi una mitjana de la sèrie. |
| **Altres mètriques durant la sessió** | Una sèrie per cada altra clau present a `resultado.samples`, per exemple velocitat. L’eix X és el temps transcorregut i l’eix Y conserva la unitat de la mètrica. Un valor `null` o un `gap_before` talla la corba. |
| **Recuperació cardíaca**, **observacions** i **valoració** | `resultado.recovery` conserva el protocol i les mesures aportades, amb la seva font. Els textos venen de `resultado.changes`, `resultado.observations` i `resultado.assessment`. |
| **Fitxers adjunts** | Metadades a `attachments` i contingut privat a `GET /api/attachments/{id}`. La imatge o el CSV és el fitxer aportat amb la sessió. |

## Estadístiques i pes

Els períodes de `GET /api/statistics?start=...&end=...` inclouen les dues dates. Cada sessió s’assigna al període amb `local_date` i cada pesatge amb la seva data. Les últimes quatre setmanes completes són una comparació fixa, independent del filtre.

| Què es mostra | D’on surt |
|---|---|
| **Sessions**, **Durada total** i **Distància total** | Camp `treadmill.volume` del període. S’usen les mateixes mètriques desades que a Inici. |
| **Durada per sessió** i **Distància per sessió** | Camp `sport_evolution` del període, seleccionant només cinta. Un punt per sessió amb la lectura principal de la mètrica. |
| **Volum d’entrenament** | Camps `treadmill.weekly` i `treadmill.monthly`. Sumes de durada i distància de les sessions del període agrupades per setmana (des de dilluns) o mes. El primer i l’últim grup poden ser parcials. |
| **Últimes quatre setmanes completes** | Camp `treadmill.four_weeks`. Compara sessions, durada i distància de les quatre setmanes anteriors al dilluns actual amb les quatre precedents. El percentatge requereix una referència coneguda i diferent de zero. |
| **Minuts confirmats per activitat** i **Tram continu confirmat més llarg** | Camps `walk_s`, `run_s` i `longest_run_s` dins de `treadmill.evolution`. Es calculen sobre els trams realitzats. La continuïtat suma trams de cursa adjacents. Una pausa, un altre tipus de tram o un buit la talla. |
| **Resposta cardíaca a càrregues comparables** | Camp `treadmill.heart_groups`. Cada grup inclou blocs d’almenys dues sessions amb la mateixa activitat i modalitat. La FC es pondera per la durada dels blocs. El detall de toleràncies i grups és als [criteris estadístics](estadistiques.md). |
| **Freqüència cardíaca registrada** | Camp `sport_evolution`, separat per modalitat. Cada punt prové de la FC mitjana o màxima registrada com a mètrica global de la sessió. Aquest gràfic és descriptiu, independent del gràfic de mostres temporals. |
| **Compara dues sessions** | `GET /api/compare?first=...&second=...` retorna el valor principal de cada mètrica per a cada sessió i la diferència signada, segona menys primera. Per exemple, passar de 30 a 25 minuts es mostra com «−5 min 0 s». |
| **Evolució del pes** a Estadístiques | Camps `weights` i `weight_change_kg`. Un punt per pesatge del període, per data i ordre de registre dins del dia. El canvi és el pes de l’última mesura menys el de la primera. |
| **Evolució del pes** a Dades d’usuari i a Perfil esportiu | `GET /api/weights` retorna tot l’historial de l’espai autoritzat. La mateixa targeta dibuixa tots els registres i calcula el canvi visible com últim pes menys primer. Si només hi ha una mesura, es mostra el valor i s’indica que encara falta una segona mesura per calcular el canvi. |
| **Alçada** i **Pes actual** al Perfil esportiu de l’entrenador | `GET /api/sport-profile?athlete_id=…` retorna `height_cm` i `last_weight` per a l’esportista seleccionat a **Entrenant**. |

El nom i l’alçada del perfil provenen de `GET /api/me`. El pes inicial s’introdueix en completar el perfil. Els pesatges posteriors es registren amb data i valor en kg.

## Unitats, buits i un exemple

- Un valor absent es mostra com a buit al gràfic o com a «No registrat» al detall. El zero és un valor conegut. En el volum, un període sense cap sessió té recompte i volum zero. Amb sessions però sense cap lectura disponible, la suma d’aquella mètrica queda desconeguda.
- Per a caminar o córrer, si falta cobertura s’hi mostren els minuts confirmats que consten. Si cap tram confirma l’activitat, el valor queda desconegut fins que hi ha cobertura completa.
- Les unitats de presentació poden diferir de les de l’API i els fitxers exportats. Els objectius, els totals i les etiquetes dels gràfics de temps es presenten en hores, minuts i segons. Els gràfics utilitzen minuts com a escala interna. Els resultats habituals de distància es mostren en km. Les conversions es fan en mostrar les dades.
- Els gràfics per sessió i de pes fan servir les dates com a etiquetes i poden mostrar més d’un punt amb la mateixa data. L’eix horitzontal dels gràfics de mostres dins d’una sessió és lineal i representa minuts transcorreguts.
- A la [sessió fictícia completa](../examples/sessio-completa.json), `plan.targets.duration_s.value` és 1.800 segons i es veu com «≤ 30 min». El resultat desat també és de 1.800 segons. La distància principal és 2.820 m de Garmin i es veu com «2,82 km». La lectura alternativa de la cinta és de 2.833 m. Els gràfics i els totals fan servir els resultats principals de durada i distància.

## Fitxers de referència

- Validació d’entrades, elecció de la font i comparació amb els objectius. [`backend/app/domain.py`](../backend/app/domain.py)
- Càlcul d’estadístiques i camps retornats per l’API. [`backend/app/stats.py`](../backend/app/stats.py) · [`backend/app/main.py`](../backend/app/main.py)
- Pantalles, targetes, gràfics i conversions de presentació. [`sessions.tsx`](../frontend/src/sessions.tsx) · [`personal.tsx`](../frontend/src/personal.tsx) · [`weight-history.tsx`](../frontend/src/weight-history.tsx) · [`ui.tsx`](../frontend/src/ui.tsx) · [`data.ts`](../frontend/src/data.ts)
