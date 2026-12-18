# Continuación de Android — estado para Claude

Fecha de referencia: 2026-12-17.

## Trabajo de interfaz y preparación F-Droid en curso — 2026-12-17

- PR #12 abierta como borrador: https://github.com/tizzenn/rua/pull/12 (rama `android/list-ui-polish-fdroid`).
- Interfaz principal reorganizada como lista desplazable con tarjetas para «Hasta dónde voy», filtros e intereses; centro y radio también están disponibles en Ajustes.
- Fichas: tipografía ampliada, título no repetido en la línea de entidades, categorías y estilos con salto de línea y acciones inferiores con iconos Material Design.
- Icono adaptativo nuevo, rojo sobre negro, sin blanco y con el marcador ampliado. Se revisaron como referencia los iconos Material de Ananás y el diseño de alto contraste de Paqt.
- Versión propuesta: 0.4.0 / versionCode 4. La release unsigned es el artefacto destinado a que F-Droid lo compile y firme; no es instalable directamente. GitHub Actions prepara también una copia de release firmada con la clave debug efímera del runner para probar el build optimizado en Android. Esa firma es solo de pruebas y no se distribuye.
- CI de Android verde en el commit `b59b9aeb0ea06a3d6d8b139ab282c883bd068cf8`: [run 50177743861](https://github.com/tizzenn/rua/actions/runs/50177743861). Tests Kotlin, APK debug, release unsigned, firma/verificación de release test-signed y publicación de artefacto completados.
- Artefacto CI `rua-android-apks`, ID `17174745208` (ZIP `rua-android-0.4.0-final-test.zip`). `app-debug.apk`: 10,067,774 bytes, SHA256 `3566aa594d6529f641bc025a93bd5c622b5da9a45de80df232f190eddf02c147`. `app-release-debug-signed.apk`: 6,915,873 bytes, SHA256 `78340824c3cfc5a736160914b3a3fbaff3a4d39eae727d8356983e8b68c4a21c`. `app-release-unsigned.apk`: 6,896,962 bytes, SHA256 `a18799570ee00d80480b24bbfa599104949c034e2d302a4d172aa40a96a621ad`.
- La release unsigned no es instalable por Android; el APK `app-release-debug-signed.apk` está firmado con clave debug efímera de CI, solo para probar el build release. La prueba de instalación/actualización en dispositivo real sigue pendiente.
- F-Droid aún no ha recibido una solicitud: antes hay que validar el APK release test-signed en un móvil, cerrar el tag 0.4.0, preparar capturas reales y metadatos definitivos, y abrir un Merge Request en el repositorio GitLab `fdroiddata`. No etiquetar ni declarar estable hasta completar esos pasos.

---

Repositorio: https://github.com/tizzenn/rua
Rama integrada: `main`.
PR de privacidad y configuración: [#11](https://github.com/tizzenn/rua/pull/11), fusionada.
Commit de merge: `aaa53654b9662d8c22c2263494a62ce8f6729d80`.


## Estado consolidado actual — 2026-12-17 (prioritario sobre notas históricas inferiores)

- La PR #11 está fusionada en `main`: https://github.com/tizzenn/rua/pull/11.
- Commit de merge: `aaa53654b9662d8c22c2263494a62ce8f6729d80`.
- CI del commit integrado: Python tests y Rúa Android APK completados correctamente. Android ejecutó tests Kotlin y compiló APK debug y release sin firma.
- El despliegue real posterior a la fusión terminó correctamente: [workflow de agenda](https://github.com/tizzenn/rua/actions/runs/49933985003). Restauró la release `rua-state`, pasó los tests Python, ejecutó el recolector, aplicó `review.json`, generó el sitio, guardó el estado, subió el artefacto de Pages y completó `deploy-pages`.
- La corrección de `collector.py` para usar la configuración privada si existe y la plantilla versionada como fallback queda validada en una ejecución real de publicación, no solo en tests.
- El artefacto Android de CI está disponible en [run Android](https://github.com/tizzenn/rua/actions/runs/49933985185), artefacto `rua-android-apks`: contiene APK debug y APK release sin firmar.
- Sigue pendiente una prueba física en Android de importación/restauración de ajustes v3, persistencia tras actualizar y comportamiento de notificaciones filtradas por artista/estilo. CI no sustituye esa prueba.
- No declarar terminada la preparación F-Droid: faltan revisión de dependencias/licencias, prueba en dispositivo, fijar una versión estable/tag y completar metadatos/builds de fdroiddata.
- Las notas inferiores que mencionan PR #10/#11 abiertas, ramas de trabajo, CI pendiente o versiones antiguas de backup son contexto histórico; este bloque describe el estado vigente.



## Objetivo acordado con el usuario

Continuar el cliente Android nativo de Rúa con estos cambios:

1. Elegir como centro la ubicación actual o escribir cualquier ciudad/municipio.
2. Ajustar un radio en kilómetros con un deslizador; el centro + radio es el único sistema de proximidad personal. El filtro rápido de municipio solo filtra el municipio del evento y no crea una lista de municipios favoritos.
3. Mantener el aspecto oscuro, fondo negro y acento rojo; renovar el icono hacia un símbolo Material sencillo.
4. Sacar los filtros, intereses y conmutadores de la pantalla principal y agruparlos en Ajustes.
5. Compartir la agenda completa y compartir cada actividad.
6. Añadir una actividad al calendario de Android.
7. Explicar en la app qué se recoge, qué filtros se aplican y si hay artistas que aparecen siempre.

## Cambios realizados en esta rama

- `Geo.kt`: distancia de gran círculo (Haversine), geocodificación de municipio y lectura de ubicación del dispositivo. Solo acepta ubicaciones cacheadas de hasta 15 minutos; si no hay una reciente, solicita una nueva durante 15 segundos; prueba todos los proveedores permitidos (GPS y red con permiso preciso, solo red con permiso aproximado) y limpia el listener al completar o agotar el tiempo.
- `RuaApi.kt`: parseo opcional de `latitude` y `longitude` en cada actividad; limita las respuestas HTTP a 8 MiB y no sigue redirecciones para evitar respuestas sin límite y cambios silenciosos de destino/protocolo.
- `RuaApiTest.kt`: prueba lectura UTF-8 y rechazo de respuestas que superan el límite.
- `MainActivity.kt`:
  - bloque «Hasta dónde voy», centro por ubicación o ciudad escrita/seleccionada y radio 1–250 km;
  - filtros de municipio/categoría, intereses y avisos en Ajustes;
  - compartir agenda y evento mediante `ACTION_SEND`;
  - añadir al calendario mediante `ACTION_INSERT`, sin permiso de calendario;
  - pantalla «Qué busca Rúa» con explicación del comportamiento real del cliente;
  - muestra la distancia aproximada en las fichas cuando existen coordenadas.
- `Notifications.kt`: el trabajador periódico aplica el centro y el radio guardados, además de los intereses. Mantiene una huella de estado por actividad y avisa tanto de actividades nuevas como de cambios de estado (incluidas cancelaciones); no avisa por primera vez de eventos que ya llegan cancelados. La primera sincronización establece una línea base silenciosa y la migración desde la antigua lista de IDs también crea una línea base sin avisos retroactivos. Si Android no concede permiso de notificaciones, no consume ni marca como conocidas las novedades; podrán avisarse cuando se conceda el permiso. Al importar ajustes, las notificaciones quedan desactivadas si falta el permiso del sistema.
- `SettingsBackup.kt`: copia de ajustes versionada (`es.rua.settings`, v2), exportación/importación JSON con validación completa antes de guardar. Incluye URL, filtros, categorías, municipios, artistas favoritos, radio, centro y coordenadas; excluye historial/IDs de avisos y permisos. Acepta backups v1 y asigna lista de artistas vacía.
- `MainActivity.kt`: acciones EXPORTAR/IMPORTAR en Ajustes mediante Storage Access Framework; al importar se actualiza la interfaz y, si cambia la agenda, se reinicia la línea base de avisos. El editor musical permite elegir estilos y mantener un directorio manual de artistas/grupos con búsqueda, edición y borrado.
- `SettingsBackupTest.kt`: pruebas de formato, compatibilidad v1/v2, lista de artistas, radio, URL HTTPS estricta, coordenadas e intereses vacíos.
- `AndroidManifest.xml`: permisos de ubicación aproximada y precisa. Se solicitan solo al pulsar «Mi ubicación».
- `ic_rua.xml`: pin rojo sobre fondo negro.
- `RuaApiTest.kt` y `GeoTest.kt`: cobertura de parseo de coordenadas y cálculo de distancias.
- `android/app/build.gradle.kts`: versión 0.3.0 / versionCode 3.
- `android/README.md` y README raíz actualizados.
- `.github/workflows/android.yml`: tests Kotlin en PR y fallo bloqueante si no pasan.

## Privacidad y persistencia de ajustes

- Las preferencias viven en `SharedPreferences` privadas (`MODE_PRIVATE`) dentro del almacenamiento interno de la app; una actualización normal de la APK conserva esos datos.
- Android no consulta `/api/profile` ni importa favoritos o centros definidos por el servidor. La primera instalación empieza sin intereses; categorías, municipios, artistas favoritos, radio y centro se eligen localmente. Los artistas se comparan con `entities[].name` de cada actividad y participan en ordenación, filtro de intereses y avisos.
- El servidor mantiene su perfil privado en `RUA_CONFIG_DIR/profile.json`; la API y el sitio estático publican valores neutrales y no publican favoritos, centros personales, radios, niveles de afinidad ni indicadores derivados.
- No subir `profile.json`, `instance.json` ni copias exportadas al repositorio. Para GitHub Actions, la configuración privada opcional se inyecta desde los secretos `RUA_INSTANCE_JSON` y `RUA_PROFILE_JSON`.
- `AndroidManifest.xml` mantiene `allowBackup=false`: el sistema no copia automáticamente datos privados a la copia de Android. Para migrar/restaurar se usa la copia JSON manual de Ajustes.
- El archivo exportado sí contiene la URL de agenda y, si hay centro guardado, sus coordenadas. Tratarlo como información privada y guardarlo en un destino controlado por la persona.
- Desinstalar la app borra sus preferencias locales. Para reinstalar o cambiar de móvil, exportar antes e importar después.
- La importación valida el JSON completo antes de modificar preferencias. Los IDs ya notificados y el baseline no se importan para no trasladar estado de notificaciones entre instalaciones; al cambiar de agenda se establece un baseline nuevo.

## Preparación F-Droid (trabajo iniciado; aún no publicar)
- Política de privacidad: `android/PRIVACY.md`.
- Checklist de preparación: `android/fdroid/README.md`.
- Plantilla de metadatos para fdroiddata: `android/fdroid/metadata.yml.example`. No es una ficha lista para enviar: falta sustituir el commit por un SHA de lanzamiento estable y crear el bloque Builds.
- CI Android ahora compila también `assembleRelease` (APK sin firmar) además de ejecutar pruebas y compilar debug. F-Droid deberá compilar desde el código fuente y firmar su APK.
- Identidad actual: `es.rua.app`, AGPL-3.0-only, AGP 8.7.3, Gradle 8.9, Kotlin 2.0.21, JDK 17, SDK 35. No hay wrapper Gradle en el repo; el CI y la receta F-Droid usan Gradle instalado.
- Antes de enviar: CI verde en el PR, revisión de dependencias/licencias, prueba de instalación/actualización en dispositivos, decisión explícita de estrategia de firma, tag inmutable y MR en fdroiddata.
- No fijar todavía versionName/versionCode como versión de F-Droid: 0.3.0 sigue en desarrollo.

## Decisiones de producto que no se deben cambiar sin hablarlo con el usuario

- La app Android no recolecta ni rastrea webs por su cuenta: consume la agenda Rúa configurada.
- La agenda determina qué fuentes recoge. Android filtra el conjunto publicado.
- No hay una lista fija/oculta de artistas. Los favoritos introducidos en Android se guardan localmente, se comparan con `entities[].name` y afectan a ordenación, filtro de intereses y avisos. No se envían a la agenda. Los niveles avanzados «Sigues / Para ti / Por descubrir» siguen perteneciendo al motor servidor.
- El centro y el radio son preferencias locales del dispositivo.
- Distancia en línea recta, no por carretera.
- Las actividades sin coordenadas se mantienen visibles y se rotulan «Distancia no disponible»; no inventar una distancia ni descartarlas silenciosamente.
- Compartir usa el selector nativo; calendario abre el formulario del proveedor de calendario, no escribe directamente y no requiere permisos de lectura/escritura.
- La ubicación no se solicita al instalar ni al arrancar: solo cuando la persona pulsa el botón.

## Validación pendiente (no declarar terminado aún)

- Última modificación: intereses de artistas favoritos y backup JSON v2. CI correspondiente en ejecución; comprobar el resultado del commit actual antes de integrar.
- No se ha realizado una prueba física en Android de import/export v2, persistencia tras actualizar ni notificaciones filtradas por artista.

1. La CI del commit `beeb619` terminó correctamente (tests Kotlin, APK debug y APK release sin firmar). Los cambios posteriores deben volver a pasar CI; comprobar el último commit antes de cerrar:
   - `gradle -p android testDebugUnitTest`
   - `gradle -p android assembleDebug`
2. Corregir todos los errores de Kotlin/Compose que aparezcan; no hacer los tests «informativos» ni ocultar fallos.
3. Verificar que la API estática y la API Python publican realmente `latitude`/`longitude` en el JSON de actividades.
4. Prueba en un Android físico:
   - permiso de ubicación aproximada y precisa (la aproximada no debe intentar usar GPS);
   - ubicación sin proveedor activo y sin última ubicación conocida; comprobar también fallback GPS → red;
   - geocodificación de un nombre ambiguo y de una ciudad que no aparece en los eventos;
   - radio y distancias en fichas;
   - actividad sin coordenadas;
   - que el trabajador de avisos respete el radio guardado, notifique nuevas actividades y cambios de estado (incluidas cancelaciones), no avise de eventos ya cancelados al descubrirlos por primera vez y no consuma novedades sin permiso POST_NOTIFICATIONS;
   - compartir agenda/evento;
   - apertura del calendario con fecha/hora y fin estimado de dos horas si no existe `ends_at`.
5. Revisar la interfaz en pantalla pequeña: la fila de acciones de cada tarjeta puede necesitar pasar a dos líneas.
6. Geocoder: ahora usa el primer resultado del proveedor del dispositivo y el locale del teléfono. Si se detectan ambigüedades, mejorar la desambiguación sin fijar Galicia/España en el código de una app que debe servir a otras instancias.
7. La posición cacheada del sistema caduca a efectos de lectura a los 15 minutos; el centro elegido se conserva como preferencia hasta que la persona lo cambie. No borrar el centro guardado automáticamente.

## Comandos locales de validación

Desde la raíz del repositorio:

```bash
gradle -p android testDebugUnitTest
gradle -p android assembleDebug
adb install -r android/app/build/outputs/apk/debug/app-debug.apk
```

Para ver los cambios:
```bash
git switch android/geo-experience
git pull
git status --short
```

## Flujo Git

- No empujar estos cambios a `main` directamente.
- Mantener la rama `android/geo-experience`.
- Abrir/usar un PR hacia `main`; el workflow Android ahora se ejecuta en `pull_request`.
- No fusionar hasta tener CI verde en el último commit y revisión funcional del APK. Cuando se valide, actualizar esta nota y el README.
- No incluir base de datos, exportaciones personales ni archivos generados en el commit.

## Nota importante sobre el punto donde quedó Claude

El texto de continuidad de la sesión anterior terminaba justo cuando Claude estaba escribiendo pruebas de la lógica y la pantalla «qué se busca». La rama anterior de GitHub no contenía esos cambios Android: solo estaba integrada la revisión del motor web y el workflow corregido. Esta rama implementa ahora el primer corte de la experiencia Android; la compilación completa y la prueba en dispositivo siguen pendientes.


## Interfaz de personalización — 2026-12-16

- Se ha renovado el panel de Ajustes como una pantalla Compose amplia, desplazable y organizada por secciones: agenda, filtros rápidos, intereses, avisos, copia de seguridad y transparencia.
- El editor de intereses también es una pantalla amplia: permite añadir/quitar artistas y grupos individualmente, añadir municipios manualmente y seleccionar municipios/categorías disponibles.
- El editor devuelve a Ajustes al guardar o cerrar. Las preferencias siguen en SharedPreferences privadas y los botones de copia siguen usando el selector de documentos de Android.
- Los municipios elegidos en este editor son filtros de actividades por municipio; no deben confundirse con los centros geográficos de viaje. Android sigue teniendo un único centro geográfico y un radio global. La importación del antiguo perfil del servidor restaura el primer centro; los demás centros, temporadas y modos avanzados siguen en el JSON original.
- Validación pendiente: volver a ejecutar CI sobre el commit más reciente y probar visualmente en dispositivo la pantalla completa, añadir/quitar favoritos y municipios, y el retorno del editor a Ajustes. No declarar prueba física completada hasta realizarla.


## Preferencias musicales y directorio local — 2026-12-16

- Se simplifica la ubicación personal: centro geográfico + radio. Se retira la selección de ayuntamientos como interés independiente; el filtro rápido de municipio del evento sigue disponible.
- El editor musical ofrece 20 etiquetas combinables: Rap/Hip-hop, Trap/Drill, Reggaetón/Urbano latino, Pop, Indie/Alternativo, Rock, Metal, Punk/Hardcore, Electrónica/Techno, House, Drum & Bass/Breakbeat, Ambient/Experimental, Jazz, Blues/Soul, Funk/Disco, R&B/Neo-soul, Folk/Tradicional, Cantautor, Clásica/Ópera y Flamenco/Fusión.
- Las etiquetas se comparan localmente con título, descripción, categorías y category_ids publicados por la agenda. Es una heurística textual; no se consulta un catálogo musical remoto ni se garantiza clasificar una actividad si la fuente no aporta esas palabras.
- Directorio de artistas y grupos manual: añadir, buscar, editar y quitar nombres libremente. No se valida contra una base externa ni se impide guardar artistas locales o poco conocidos. Los favoritos se comparan con entities[].name publicado por la agenda.
- Backup actualizado a es.rua.settings v3 con music_styles. Sigue aceptando v1/v2; las antiguas selecciones de municipios/categorías dejan de aplicarse y no se importan como preferencias actuales. La migración privada anterior conserva artistas y traduce el interés antiguo «rap» a la etiqueta Rap/Hip-hop.
- Pruebas nuevas para coincidencia de estilos y compatibilidad de copias antiguas. CI pendiente para el último commit; después probar visualmente en dispositivo la edición/guardado, el filtro y la importación/exportación v3.
