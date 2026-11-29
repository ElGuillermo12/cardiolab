# Criteris de càlcul

L’API calcula les estadístiques i les comparacions sobre les sessions i els pesatges desats. Les correccions es reflecteixen en la consulta següent. La guia sobre l’[origen dels gràfics i de les dades visibles](origen-dades.md) indica els camps que utilitza cada pantalla.

- **Període:** dates locals inclusives. La setmana comença dilluns. Els gràfics de volum inclouen setmanes i mesos sense sessions; els extrems poden representar períodes parcials segons el filtre.
- **Sessions:** totes les registrades, incloses les interrompudes i exteriors. No hi ha una quota obligatòria.
- **Durada/distància:** suma de valors coneguts, amb nombre de sessions que aporten la mètrica. Si hi ha sessions però cap valor, resultat desconegut. Una setmana sense sessions es mostra amb volum zero i recompte zero.
- **Evolució:** mesures de cada sessió; els valors absents són buits, no zeros. Els punts enllacen al detall. No es barregen minuts i km en una mateixa escala.
- **Quatre setmanes:** les últimes quatre setmanes completes anteriors al dilluns actual, comparades amb les quatre anteriors; aquesta lectura és independent del filtre. Diferència absoluta i percentatge només quan la referència coneguda és diferent de zero. La cobertura de mètriques apareix per als dos períodes.
- **Caminar/córrer:** suma exclusiva dels trams identificats. La cobertura és completa només si tots els segons de la durada coneguda estan coberts per trams identificats. Sense cobertura completa, l’absència d’un tipus és desconeguda, no zero. Un tipus present té els minuts confirmats i etiqueta de cobertura parcial quan cal.
- **Trot continu:** suma trams `run` adjacents amb final/inici exactament iguals. Una pausa, caminar, un tram desconegut o un buit talla la continuïtat. Amb dades parcials es mostra «Tram continu confirmat més llarg».
- **Resposta cardíaca:** blocs amb activitat, velocitat, pendent, durada i FC mitjana coneguts. Agrupació per activitat i àncora fixa (primer bloc): velocitat ±0,3 km/h, pendent ±0,5 punts percentuals, durada ±10 % de l’àncora amb mínim de 15 segons. No es concatenen toleràncies transitivament. Només es presenten com a comparables grups amb almenys dos blocs de sessions diferents. Es mostra la càrrega de cada bloc, el recompte i la mitjana ponderada per segons; si falta evidència, només valors descriptius. No és una interpretació clínica ni una prescripció.
- **Objectius:** les regles de límit prevalen sobre la idea de «més és millor». Dins d’un rang la diferència és zero, fora és la distància al límit traspassat. Sense resultat no hi ha judici. La valoració breu general és la introduïda per Work o manualment i no es dedueix de la suma de colors.
- **Pes:** mesures ordenades per data i ID estable com a desempat; variació entre la primera i última del període. Una sola mesura no produeix una tendència. Es poden corregir i suprimir pesatges. Diversos pesatges el mateix dia s’admeten amb ID diferents.

Els gràfics de durada i distància es presenten en minuts i km. Els objectius de durada es mostren en hores i minuts, i el contracte JSON conserva segons i metres. La FC, el pendent i el desnivell mantenen unitats i orígens diferenciats.
