# Usuaris i permisos

Tots els comptes entren pel mateix formulari. El servidor aplica el rol i les assignacions vigents a cada consulta o escriptura. El tauler **Usuaris** gestiona els comptes d’esportista, entrenador i convidat. L’alta i el restabliment d’un administrador es fan a la consola del servidor. [Ordres al README](../README.md#arrenca-cardiolab-i-crea-el-primer-administrador).

| Rol | Espai esportiu | Operacions |
|---|---|---|
| Administrador | Cap | Gestionar comptes i assignacions. |
| Esportista | El seu | Completar el perfil i consultar, afegir, importar, exportar, editar o eliminar les seves dades i fitxers. |
| Entrenador | Esportistes assignats | Consultar perfil esportiu, historial, estadístiques i comparacions. Exportar les dades filtrades i descarregar els adjunts. |
| Convidat | Mostra fictícia | Consultar, exportar i descarregar la mostra. |

## Espais i assignacions

El compte autenticat i l’espai que consulta tenen identificadors diferents. Els perfils esportius, pesatges, entrenaments i operacions d’importació són de l’espai. Els adjunts pertanyen a un entrenament dins del seu espai. Un canvi de nom d’usuari conserva la propietat de totes les dades.

Els entrenadors trien un esportista al desplegable **Entrenant a**. A **Perfil esportiu** poden consultar-ne el nom i cognoms, l’alçada, el pes actual i l’historial de pesatges. La pantalla és de només lectura i segueix l’esportista seleccionat. Diversos entrenadors poden consultar el mateix esportista. Les assignacions retirades deixen de donar accés a partir de la següent consulta. Un enllaç de detall, exportació o adjunt passa per la mateixa comprovació.

A partir del tauler es pot passar d’esportista a entrenador i viceversa. El compte conserva les seves dades esportives privades. En deixar de ser entrenador se’n retiren les assignacions sortints. Quan un esportista canvia de rol o se suprimeix, es retiren les seves assignacions i s’actualitza la revisió dels entrenadors afectats dins de la mateixa transacció. Si un administrador tenia oberta una d’aquestes files, el tauler li demana que recarregui el llistat. Les assignacions noves es fan explícitament.

## Comptes i sessions

El botó **Afegir** obre el formulari d’alta en una finestra modal amb el rol de la secció. Si hi ha un error en crear el compte, el formulari mostra l’error i conserva els camps. Per editar un compte existent, el ✓ desa la fila i la ✕ descarta l’esborrany.

El tauler permet editar el nom i els cognoms d’esportistes, entrenadors i convidats. La columna **Esportistes assignats** apareix a **Entrenadors**. En afegir o editar un entrenador, el cercador mostra fins a tres esportistes disponibles. Amb la cerca buida mostra els comptes més recents. Tria un resultat per afegir-lo i fes servir la ✕ de la seva targeta per retirar-lo. En canviar un esportista a entrenador, les assignacions es poden triar abans de desar el canvi de rol.

Els noms d’usuari es normalitzen a minúscules i admeten lletres sense accents, números, punts, guions i guions baixos. El restabliment de contrasenya invalida totes les sessions del compte afectat. En eliminar un compte es retiren les seves sessions, assignacions, espai privat i metadades. Si diversos espais fan servir el mateix fitxer físic, el fitxer continua disponible per a les referències que es conserven. La neteja d’adjunts orfes es fa amb el backend aturat. [Ordres de neteja i procediment de còpies](../README.md#administració-i-seguretat).

Quan un esportista canvia el nom o els cognoms des del perfil, també s’actualitza la revisió del compte. Si una fila del tauler s’havia obert abans del canvi, cal recarregar el llistat abans de desar-la.

## Mostra del convidat

La mostra té un espai estable a MariaDB i un CSV fictici al volum privat d’adjunts. Es crea una vegada, fins i tot si encara no hi ha cap compte convidat. Inclou el perfil, tres sessions amb objectius i resultats, mostres temporals per als gràfics i tres pesatges. El període inicial dels gràfics es calcula a partir de la data de l’última sessió de mostra. Els filtres manuals continuen funcionant.

La base de dades admet un sol compte convidat. Canviar-ne les credencials, eliminar-lo o tornar-lo a crear conserva la mostra i l’adjunt. La baixa invalida totes les sessions del convidat anterior.

## API

- `GET /api/me` retorna la identitat, el rol vigent i el CSRF. Per a un esportista inclou el perfil propi i per a un entrenador inclou la llista d’esportistes assignats.
- `GET /api/sport-profile`, l’historial, els pesatges, les estadístiques, les comparacions, els adjunts i les exportacions resolen l’espai de la petició. L’entrenador hi envia `athlete_id` amb l’identificador del compte seleccionat. L’esportista consulta el seu espai i el convidat consulta la mostra. Un espai aliè o una assignació retirada retornen `404`.
- `/api/users` permet llistar i crear comptes gestionables. `PUT /api/users/{id}` desa el conjunt de canvis amb `revision` i `DELETE /api/users/{id}?revision=…` elimina el compte corresponent. Una revisió desfasada retorna `409`. Les modificacions exigeixen la sessió, l’origen i el CSRF vàlids.
- El JSON esportiu manté la versió d’esquema `1`. Els identificadors de sessió, Garmin i operació es resolen dins de l’espai. La identitat propietària s’obté del servidor quan es confirma una importació. [Contracte JSON](contracte-json.md).

La migració `003` crea l’esquema d’espais. Si detecta registres de la v1, s’atura abans de modificar les taules. El procediment per substituir els volums és explícit i s’aplica una vegada quan es passa d’una instal·lació existent de la v1. [Reinstal·lació neta](../README.md#si-ja-hi-ha-cardiolab-v1-al-vps).
