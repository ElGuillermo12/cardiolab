# CardioLab v1 · Especificación de desarrollo para Codex

## Encargo y límites

Construye, prueba y documenta CardioLab en la VM Debian ya preparada por el propietario. Usa el repositorio https://github.com/ElGuillermo12/cardiolab. Inspecciona primero el árbol, el estado de Git, la rama y las instrucciones existentes. Conserva el trabajo previo y utiliza la autenticación de GitHub ya configurada en la VM. Trabaja por bloques verificables, haz commits siguiendo Conventional Commits y sube los cambios a la rama de trabajo acordada o indicada por el repositorio. Informa de la rama y del commit final. El propietario se ocupa de actualizar y desplegar en el VPS. La VM trabaja de forma independiente y carece de acceso al VPS.

Este documento consolida las decisiones posteriores al traspaso inicial de CardioLab. En caso de discrepancia con ese traspaso, aplica esta especificación. Resuelve los detalles de implementación compatibles con los requisitos. Documenta las decisiones que afecten al formato de datos, persistencia, instalación o uso habitual.

## Por qué existe CardioLab

CardioLab es un registro privado para preparar resistencia cardiovascular y carrera de cara a la Course Navette de Mossos d'Esquadra. El usuario suele entrenar unas tres veces por semana, con frecuencia variable, principalmente en cinta. Una sesión habitual ronda los 30 minutos, con duración y tramos adaptados a los datos recientes. El objetivo del producto es facilitar el seguimiento y la siguiente decisión de entrenamiento con datos comparables. El propietario también quiere poder consultar su progreso y auditar qué ocurrió en cada sesión.

Un chat asume la dirección del proyecto y coordina con Codex el desarrollo y mantenimiento de la aplicación. Un chat distinto asume el entrenamiento, interpreta los datos que facilite el propietario, prepara los planes y produce el JSON. Garmin Connect sigue siendo la fuente de los registros del reloj y el Forerunner 165 es el modelo de referencia. Las métricas disponibles en las primeras actividades reales podrán motivar ajustes. La app debe ser usable desde el primer día con datos de la cinta, un registro manual o un JSON parcial. Las pruebas usan únicamente datos sintéticos.

El usuario prefiere mediciones objetivas y quiere enviar capturas sin reconstruir minutos ni estimar el esfuerzo. El flujo previsto es:

1. El usuario pide en el chat de entrenamiento el siguiente entrenamiento y le facilita el historial y las estadísticas disponibles. El chat prepara allí el objetivo y el plan.
2. El usuario entrena y registra una actividad normal si dispone del reloj. Comparte con el chat de entrenamiento las capturas de Garmin Connect, datos de la cinta y, cuando resulte útil, un CSV de divisiones u otro archivo disponible.
3. El chat de entrenamiento prepara un único JSON con la sesión, el plan original, el resultado y la valoración. En v1 el usuario puede subirlo junto con los adjuntos en una sola operación o registrar la sesión manualmente.
4. CardioLab conserva el historial y calcula las comparaciones y tendencias. El ciclo se repite con los últimos datos relevantes.

Las instrucciones del siguiente entrenamiento se entregan en el chat. El plan aparece en CardioLab como parte de una sesión histórica. La lectura y escritura directa desde Work se evaluarán después de que estén listos frontend y backend. La versión inicial se sostiene con formularios e importación/exportación JSON. Alojamiento íntegro en el VPS existente, sin IA integrada, API de pago, suscripciones adicionales ni sincronización automática con Garmin. PWA, temporizador, MCP e importación automática de FIT quedan para fases posteriores.

## Interfaz y navegación

Toda la aplicación se mostrará exclusivamente en catalán de Cataluña (`ca-ES`), con diseño adaptable y modo claro y oscuro. Este requisito cubre navegación, títulos, formularios, botones, mensajes de validación y error (incluidos los que devuelve el backend y se muestran en pantalla), confirmaciones, estados vacíos, avisos, etiquetas accesibles, gráficos y sus leyendas, etiquetas de origen de datos, valoraciones generadas y textos visibles de exportación, como las cabeceras del CSV. Usar formatos catalanes para fechas y números en pantalla. Mantener estables las claves técnicas del JSON y demás identificadores internos, y preservar literalmente los textos y archivos aportados por el usuario. Revisar toda la aplicación, incluidos los flujos de error, para evitar textos en castellano o inglés procedentes de componentes o librerías. La cabecera muestra el logotipo a la izquierda. A la derecha, iconos de tema y el nombre y apellidos del usuario, con flecha y menú de **Dades d’usuari** y **Tanca la sessió**. El tema se conserva entre visitas. La navegación principal consta exactamente de **Inici**, **Entrenaments** y **Estadístiques**.

### Inici

Mostrar la última sesión, accesible desde su resumen, y una lectura rápida del progreso en duración y distancia. Los minutos caminando y corriendo y el trote continuo más largo se consultan en Estadístiques cuando hay datos para calcularlos. Mostrar estados vacíos claros hasta tener registros. Una semana sin actividad es un dato del historial. No establecer cuotas semanales obligatorias.

El botón **Registra una sessió** abre el formulario de alta desde Inici. Es un flujo secundario, fuera de la navegación principal. Añadir una tarjeta de peso con último valor, fecha y acción **Registra el pes**.

### Registra una sessió

Ofrecer **Puja fitxers** e **Introdueix les dades manualment**. La subida admite un JSON de CardioLab y, juntos en la misma operación, capturas de Garmin o cinta y CSV de Garmin como adjuntos opcionales. Se conserva el JSON original asociado a la sesión. Los adjuntos son evidencia y el JSON aporta los datos estructurados en v1. Cargar capturas o CSV no activa extracción automática.

Antes de confirmar, mostrar fecha, objetivo, plan, resultados principales, archivos y avisos de validación o duplicado. Un único guardado confirma el conjunto y abre el detalle en Entrenaments. El formulario manual utiliza el mismo modelo y admite datos parciales y adjuntos.

Usar un único formulario sin selector de modalidad. Asumir cinta por defecto. Si la fuente identifica con claridad una carrera exterior, admitir esa clasificación en el JSON y conservar los datos con el mismo flujo. Un registro exterior también cuenta en el historial y en las estadísticas generales.

### Entrenaments

Añadir selector **Cronològic / Calendari**. La lista se ordena con los más recientes primero y permite invertir el orden. Filtros rápidos de últimos 7 días, últimos 30 días, este mes y este año, más fechas de inicio y fin personalizadas. Calendario mensual sencillo con selector de mes y marcas en los días con una o más sesiones. Al elegir un día mostrar sus tarjetas. Aplicar los filtros y días en la zona local del usuario.

Cada sesión se muestra como tarjeta con fecha y estado en cabecera:

- Columna izquierda con objetivo, descripción e indicaciones previstas, incluidas las metas numéricas pertinentes, como tiempo, distancia o rango de FC.
- Columna derecha con **Resultats generals** y **Resultats específics**. Base general provisional de duración total, distancia total, FC media y FC máxima. Mostrar «No registrat» cuando corresponda. Los específicos destacan solo las métricas más relevantes para el objetivo de la sesión.
- Usar verde para un resultado específico favorable según el objetivo, rojo para una desviación desfavorable y texto gris o normal para un resultado neutral. Añadir una etiqueta o texto que comunique el estado también sin depender del color. Un dato desconocido carece de valoración.
- Franja inferior unida a la tarjeta con una frase corta de valoración general y fondo verde, naranja o rojo. Naranja significa resultado mixto o punto a revisar. La valoración viene del análisis comunicado por Work o de una edición manual. Si está ausente, mostrar estado neutral sin inventarla.
- En móvil apilar ambas columnas. Pulsar la tarjeta abre el detalle dentro de Entrenaments.

En la vista de historial incluir **Exporta-ho tot** y **Exporta el filtre actual**, ambos con un desplegable común de CSV y JSON. El filtro actual corresponde al conjunto de sesiones coincidente con los filtros activos o con el día seleccionado en calendario, con independencia de la paginación.

### Detalle de sesión

Mostrar siempre las mismas categorías y campos, en el mismo orden, con el texto exacto **«No registrat»** para valores ausentes. Organizar en tarjetas de clave y valor. Dentro de cada fila mostrar **Mètrica | Resultat** y, solo si existe objetivo para esa métrica, las columnas **Objectiu | Diferència**, sin reservar espacio para ellas en las demás filas. Aplicar colores a comparaciones evaluables según el objetivo. Una meta con resultado ausente tendrá diferencia «No registrat». Admitir un diseño apilado en móvil manteniendo el resultado primero.

Categorías mínimas:

- **Dades generals** con duración, distancia y calorías estimadas en kcal, además de fecha y estado.
- **Pla i execució** con objetivo, indicaciones, resumen de cambios y tabla de tramos previstos y realizados identificables.
- **Freqüència cardíaca** con FC media, máxima y métricas de recuperación disponibles, distinguiendo el protocolo y el tiempo de medición.
- **Velocitat, ritme i pendent** con velocidades media y máxima, ritmo medio y mejor ritmo, inclinación máxima de cinta (%) y desnivel positivo (m) cuando conste. Mantener sus unidades y orígenes diferenciados.
- **Dinàmica de cursa** con cadencia, longitud de zancada, oscilación vertical, tiempo de contacto con el suelo y ratio vertical.
- **Estimacions de Garmin** con efecto aeróbico, anaeróbico y tiempo de recuperación cuando se disponga de ellos.
- **Observacions, valoració i fitxers adjunts** con los cambios, incidencias, análisis breve, capturas ampliables y archivos descargables.

Añadir una tarjeta **FC durant la sessió** inmediatamente debajo del resumen de FC. Usar gráfica temporal con eje de tiempo y pulsaciones si existen muestras con tiempo. Mostrar un estado explícito si faltan. Una imagen de curva queda disponible como captura. Usar el mismo patrón para otras gráficas temporales si se dispone de datos suficientes.

Acciones **Edita**, **Suprimeix** con confirmación y **Exporta** con el desplegable común de CSV y JSON. Editar permite corregir resultados, adjuntos, valoración y errores de transcripción del plan original. Una corrección actualiza las estadísticas y las comparaciones.

### Datos de usuario y peso

Una cuenta privada. Mostrar nombre, apellidos, cambio de contraseña y bloque **Alçada i pes**. La altura es editable. Mostrar el último peso y su fecha. En el primer acceso, si falta completar el perfil inicial, pedir altura y peso. Guardar la altura y crear la primera medición fechada en la misma operación, evitando duplicados por reintentos. Las nuevas mediciones se registran desde Inici con fecha de hoy editable. Usar centímetros y kilogramos. El perfil de la app se limita a datos de cuenta y corporales.

## Datos, importación y exportación

Usar MariaDB como servicio propio de Compose con persistencia. Una base de datos CardioLab. Entidades lógicas de referencia: cuenta, perfil, pesajes, sesión, plan, tramos previstos, resultado, tramos realizados, mediciones temporales, observaciones y adjuntos. La sesión identifica el entrenamiento y vincula el plan y el resultado. Los tramos realizados se pueden vincular con un tramo previsto cuando exista evidencia suficiente. Los planes ausentes en registros manuales o históricos se representan como desconocidos. Guardar la valoración breve y su estado por separado de las mediciones. Codex puede ajustar la distribución de tablas con migraciones versionadas.

Adoptar un contrato JSON versionado y documentado, con un ejemplo completo y otro parcial, ambos ficticios. Usar un identificador estable por sesión y dos bloques principales, **plan** y **resultado**, además de los metadatos de sesión que hagan falta. Plan contiene objetivo, indicaciones, tramos previstos y objetivos estructurados, compatibles con valores concretos, rangos y límites. Resultado contiene medidas generales y, cuando existan, tramos, muestras, observaciones y valoración. La fecha local identifica el día de entrenamiento y la hora es opcional. Registrar hora UTC y zona cuando se conozca un instante real. Una fecha deducida de una referencia inequívoca del chat puede usarse con su procedencia. Nunca confundir la fecha del mensaje con la de la sesión.

Normalizar unidades según contrato: segundos, metros, km/h, porcentaje de inclinación, bpm, kcal y unidades documentadas de dinámica de carrera. Validar rangos, fechas y coherencia temporal. Distinguir cero de desconocido, medición de estimación, y dato observado de cálculo. Registrar fuente efectiva por dato cuando se conozca y, si aporta valor, el archivo de origen. Entre fuentes del mismo dato usar por defecto **Garmin → cinta → información del usuario**. Conservar las discrepancias relevantes y su procedencia. Para inclinación máxima, utilizar el dato visible de la cinta. El desnivel en metros solo se registra cuando la fuente lo proporciona para esa actividad. El máximo de pendiente por sí solo no permite derivar desnivel ni pendientes por tramos.

Garmin estima ritmo y distancia en cinta y puede mostrar resúmenes y vueltas. El modo cinta sin programación previa es el flujo normal del usuario. El CSV de divisiones o una captura pueden aportar detalle, pero su presencia no garantiza que se distingan caminata y trote. Los tramos realizados son opcionales. Registrar solo los tramos respaldados por datos o por una confirmación explícita, conservando la diferencia entre lo planificado y lo medido. La FC o una diferencia de ritmo por sí solas no justifican inventar cortes exactos. Un resumen sin tramos sigue siendo una sesión válida. Las gráficas temporales se construyen con muestras reales con marca de tiempo. Dejar cortes donde se conozcan huecos y conservar las capturas originales como evidencia.

Validar íntegramente antes de persistir y aplicar altas/correcciones de forma consistente con sus adjuntos. La repetición de la misma importación debe ser idempotente. Usar el ID estable, aprovechar el ID externo de Garmin cuando exista y tratar coincidencias por fecha/duración como avisos revisables, pues puede haber varias sesiones el mismo día. La vista previa de correcciones muestra los cambios. Un campo omitido conserva su valor previo. Documentar cómo se borra expresamente un valor y cómo funciona el borrado con adjuntos. Proteger contra incoherencias si falla una carga o se repite una confirmación.

El JSON exportado conserva el contenido estructurado, las fuentes y las relaciones. Documentar el formato de exportación múltiple y cómo se relaciona con la importación individual. El CSV debe ser cómodo para análisis tabular. Documentar qué campos incluye, sus unidades y la cobertura de plan/resultado. Los adjuntos binarios se descargan en el detalle y forman parte de las copias de seguridad.

## Estadísticas y comparación

Calcular en el backend y actualizar a partir de los registros actuales. Utilizar los mismos criterios en Inici, Estadístiques y los datos que se consulten en el futuro para planificar. Mostrar periodo, unidades y cobertura en cada cálculo donde falten datos.

| Cálculo | Criterio |
|---|---|
| Sesiones, duración, distancia | Recuento y suma por semana, mes o rango elegido. Informar de cuántas sesiones aportaron cada métrica. |
| Evolución | Mostrar duración y distancia por sesión. Comparar las últimas cuatro semanas completas con las cuatro anteriores. Mostrar diferencia absoluta cuando la referencia sea cero. |
| Caminar y trotar | Sumar solo tramos identificados. Si falta parte, marcar los minutos como parciales. Cero requiere evidencia de que no se hizo esa actividad. |
| Trote continuo | Unir tramos de trote contiguos. Una pausa o hueco desconocido corta la continuidad. Si la cobertura es parcial, etiquetar «Tram continu confirmat més llarg». |
| Respuesta cardíaca | Comparar bloques del mismo tipo con velocidad, pendiente y duración comparables. Documentar las tolerancias elegidas y mostrar carga y número de bloques. Si falta evidencia, mostrar los valores descriptivos disponibles. |
| Objetivo y resultado | Para una meta puntual, mostrar resultado menos objetivo. Para un rango, indicar si está dentro o la desviación respecto al límite rebasado. Determinar el color según la regla de la meta. Más minutos, km o FC pueden representar exceso de carga cuando el plan pide un límite. |
| Evolución del peso | Graficar pesajes fechados y mostrar el cambio entre la primera y la última medición del periodo. Con una sola medición, mostrar el valor y el estado de cobertura. |

En **Estadístiques**, ofrecer control de periodo, tendencias por sesión y volumen semanal/mensual, evolución de trote, respuesta cardíaca, comparación de dos sesiones y evolución del peso. Cuando sea posible, enlazar los puntos o las sesiones comparadas a su detalle. La app calcula métricas y diferencias. El entrenador interpreta sus implicaciones y dicta el siguiente plan en el chat.

## Stack, entornos y despliegue

- FastAPI/Python, React/TypeScript, Tailwind CSS, Chart.js, MariaDB, OpenAPI y Docker Compose. Documentación de API protegida. Una API común abastece a la interfaz y queda documentada para futuras integraciones.
- Un repositorio y un Compose base con los servicios web, backend y base de datos y dos archivos pequeños de configuración. **VM** usa el Compose base más el archivo de desarrollo y sirve la web por un puerto local. La VM ya está preparada y no llevará Traefik. **VPS** usa el Compose base más el archivo de producción. Sugerencia de nombres: compose.yaml, compose.dev.yaml y compose.prod.yaml. Documentar comandos exactos.
- En el VPS Debian 13 de OVH, el propietario clona el repositorio en **~/cardiolab** y configura su entorno. El DNS **cardiolab.gserrat.cat** ya está configurado en Nominalia según el propietario.
- El VPS ya tiene Traefik v3.7 con proveedor Docker, exposición por defecto deshabilitada, red externa **proxy**, entrypoints **web** en 80 y **websecure** en 443, redirección HTTP a HTTPS, resolutor **myresolver** con ACME TLS challenge y access log JSON en **/var/log/traefik/access.log** dentro del contenedor. Conservar la instalación existente. Usar un router y servicio propios de CardioLab con etiquetas explícitas. Regla Host para cardiolab.gserrat.cat, entrypoint websecure, TLS y certresolver myresolver. Fijar traefik.docker.network=proxy y el puerto interno del servicio web. Solo el servicio web se une a proxy. Backend y MariaDB usan la red privada y la web ofrece una API del mismo origen mediante proxy interno. Evitar puertos públicos adicionales en producción.
- Configuración y credenciales independientes mediante .env local y .env.example sin secretos. Usar volúmenes persistentes para MariaDB y adjuntos. Asegurar nombres de proyecto y volúmenes estables para que git pull --ff-only y reconstruir los contenedores reutilicen los datos. Documentar migraciones, copia antes de cambios de esquema, restauración coherente de MariaDB y archivos, y recuperación si una actualización falla. No modificar otros servicios del VPS.

## Cuenta privada, seguridad y Git

Crear la única cuenta de Guillem con un comando administrativo interactivo y sin contraseñas por defecto. Cambio desde Dades d’usuari con contraseña actual y restablecimiento por consola. Invalidar las sesiones anteriores tras cambio o restablecimiento. Usar hash robusto, cookies HttpOnly y Secure en producción, SameSite adecuado, protección CSRF y validaciones del backend. Aplicar autorización también a documentación OpenAPI, exportaciones y descarga de adjuntos. Limitar intentos en la aplicación. Evitar registro público, secretos en logs y exposición de métricas o adjuntos por rutas directas. Validar tipo y tamaño de adjuntos y servir CSV y JSON como descargas. Registrar fallos de autenticación de forma identificable sin credenciales, cookies ni contenido sensible. Documentar cómo comprobar la IP del cliente con el Traefik de confianza.

El propietario configurará Fail2Ban en el VPS aparte de CardioLab con una prueba del filtro y de la IP real antes de habilitar bloqueos. La VM no llevará Fail2Ban. Los tokens de integración se decidirán después de validar la conexión con Work.

Configurar .gitignore y .dockerignore para excluir .env reales, secretos, datos personales, adjuntos reales, exportaciones, backups, volcados y artefactos locales. Revisar el contenido preparado para commit. Incorporar solo ejemplos ficticios. Usar commits pequeños y descriptivos con Conventional Commits, por ejemplo feat: add workout import, fix: preserve data on workout reimport y docs: describe VPS deployment. Evitar force push y conservar la configuración de visibilidad del repositorio.

## Definición de terminado y entrega

1. Arranque reproducible en la VM con Docker Compose y cuenta de prueba. Inicio de sesión, primer acceso con altura y peso, cambio de contraseña y nuevo pesaje.
2. Alta manual e importación con JSON más adjuntos. Probar una sesión con desglose y otra con solo resumen, reintento idempotente, corrección parcial y fallo de validación. Verificar que el plan original y los resultados se comparan correctamente.
3. Consultar una sesión en la lista y calendario, comprobar filtros, abrir detalle y capturas, editar, eliminar con confirmación y exportar sesión, filtro y conjunto completo en CSV y JSON.
4. Verificar cálculo de estadísticas, datos ausentes, diferencias de metas y peso. Comprobar diseño en móvil y escritorio, modo claro/oscuro, textos visibles íntegramente en catalán (también en errores, gráficos y exportaciones) y acceso denegado sin sesión a datos y adjuntos.
5. Probar en la VM que una actualización y recreación conservan datos y que una copia de BD y adjuntos permite restaurarlos. Validar la configuración de Compose de producción sin desplegarla desde la VM. El propietario comprobará finalmente DNS, HTTPS y enrutamiento real en el VPS.
6. Entregar código, historial de commits, README con puesta en marcha y comandos de actualización/recuperación, contrato JSON y ejemplos ficticios. Indicar verificaciones ejecutadas y sus resultados, rama y commit, y pasos del propietario en el VPS. La conexión de Work se tratará en una fase posterior.

Construye por bloques que puedan comprobarse: base y autenticación, registro y persistencia, historial y detalle, estadísticas y peso, y comprobaciones de despliegue y recuperación. Completa la primera versión siguiendo estos criterios.
