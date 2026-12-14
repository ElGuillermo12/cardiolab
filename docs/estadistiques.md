# Criteris de càlcul

L’API calcula les estadístiques i les comparacions sobre les sessions i els pesatges desats. Les correccions es reflecteixen en la consulta següent. La guia sobre l’[origen dels gràfics i de les dades visibles](origen-dades.md) indica els camps que utilitza cada pantalla.

- **Període:** dates locals inclusives. La setmana comença dilluns. Els gràfics de volum inclouen setmanes i mesos sense sessions; els extrems poden representar períodes parcials segons el filtre.
- **Sessions:** les de cinta a la pantalla de volum, incloses les interrompudes. L’agregat global de l’API inclou també les altres modalitats. No hi ha una quota obligatòria.
- **Durada/distància:** suma de valors coneguts, amb nombre de sessions que aporten la mètrica. Si hi ha sessions però cap valor, resultat desconegut. Una setmana sense sessions es mostra amb volum zero i recompte zero.
- **Evolució:** mesures de cada sessió; els valors absents són buits, no zeros. Els punts enllacen al detall. No es barregen minuts i km en una mateixa escala.
- **Quatre setmanes:** les últimes quatre setmanes completes anteriors al dilluns actual, comparades amb les quatre anteriors; aquesta lectura és independent del filtre. Diferència absoluta i percentatge només quan la referència coneguda és diferent de zero. La cobertura de mètriques apareix per als dos períodes.
- **Caminar/córrer:** suma exclusiva dels trams identificats. La cobertura és completa només si tots els segons de la durada coneguda estan coberts per trams identificats. Sense cobertura completa, l’absència d’un tipus és desconeguda, no zero. Un tipus present té els minuts confirmats i etiqueta de cobertura parcial quan cal.
- **Trot continu:** suma trams `run` adjacents amb final/inici exactament iguals. Una pausa, caminar, un tram desconegut o un buit talla la continuïtat. Amb dades parcials es mostra «Tram continu confirmat més llarg».
- **Resposta cardíaca:** blocs amb activitat, velocitat, pendent, durada i FC mitjana coneguts. Els grups comparteixen activitat i modalitat (cinta o exterior). Les toleràncies respecte del primer bloc són ±0,3 km/h de velocitat, ±0,5 punts percentuals de pendent i ±10 % de durada amb un mínim de 15 segons. No es concatenen toleràncies transitivament. L’API només inclou a `heart_groups` els grups amb blocs de dues sessions diferents com a mínim. Es mostra la càrrega de cada bloc, el recompte i la mitjana ponderada per segons. Els valors globals descriptius continuen a `heart_descriptive`.
- **Objectius:** les regles de límit prevalen sobre la idea de «més és millor». Dins d’un rang la diferència és zero, fora és la distància al límit traspassat. Sense resultat no hi ha judici. La valoració breu general és la introduïda per Work o manualment i no es dedueix de la suma de colors.
- **Comparació entre sessions:** diferència signada, segona menys primera. La durada es mostra en hores, minuts i segons.
- **Pes:** mesures ordenades per data i, dins del mateix dia, per ordre de registre al servidor. Corregir un pesatge manté l’ordre de registre. La variació és l’últim pes menys el primer del període. Una sola mesura no produeix una variació. A Dades d’usuari s’aplica la mateixa regla a l’historial complet. Els pesatges anteriors a la migració 002 no tenien ordre de creació. Dins del mateix dia, la migració situa el pes inicial primer si hi és i manté l’ordre anterior per ID per a la resta.

Els gràfics de durada i distància es presenten en minuts i km. Els objectius de durada es mostren en hores, minuts i segons, i el contracte JSON conserva segons i metres. La FC, el pendent i el desnivell mantenen unitats i orígens diferenciats.

## Evolució per modalitat

El camp `sport_evolution` de `GET /api/statistics` segueix el filtre de dates locals inclusiu. Cada sessió indica modalitat, data, ID, mètriques i procedència. Les targetes de volum, els agregats setmanals i mensuals i les comparacions de períodes de la pantalla utilitzen el bloc `treadmill`, exclusiu de cinta. L’API conserva els agregats globals a l’arrel per compatibilitat. Les corbes de resistència i dinàmica seleccionen la cinta. La força té una secció secundària amb recompte, durada i FC. Els valors absents queden buits.

- El ritme mitjà prové de `pace_avg_s_km` o de 3.600 dividit per la velocitat mitjana positiva en km/h. Es mostra en minuts per quilòmetre. No es recalcula la velocitat amb la distància calibrada.
- La distància de sessió conserva el total final. Les distàncies de caminar i córrer provenen de `split_summary.total_distance` o `splitSummaries.distance`, sense reescalar. Els trams de Garmin es presenten separats dels trams confirmats manualment.
- El temps de cada zona es converteix de segons a minuts. Els límits depenen del rellotge de cada sessió. La cadència en passos per minut només utilitza fonts amb aquesta unitat confirmada. El detall converteix la sèrie FIT a passos/min i conserva les lectures originals a les taules tècniques.
- La longitud del pas es normalitza a metres i l’oscil·lació a centímetres. Els valors FIT en mil·límetres es divideixen per 1.000 i per 10, respectivament. El contacte és en mil·lisegons i la potència en watts.
