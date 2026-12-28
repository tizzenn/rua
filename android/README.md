# Rúa para Android 0.5.0

Primera versión estable del cliente Android nativo de Rúa. Consume la API generalista del servidor v3.5; no duplica el recolector ni la base de datos.

## Una app para cualquier lugar y cualquier público

La app **no lleva ningún lugar ni tema fijado**. Tú indicas la dirección de una agenda Rúa (tu servidor o un sitio de GitHub Pages) y la app:

- Saca los **lugares** de los datos de esa agenda (no hay una lista de ciudades en el código).
- No descarga ningún perfil personal desde la agenda. Cada persona elige **estilos musicales y artistas/grupos favoritos** en *Mis intereses*; todo queda guardado solo en el móvil. Los filtros de municipio y categoría son independientes.
- Compara los artistas favoritos con los nombres de entidad que publica cada actividad. Los estilos musicales y artistas favoritos se combinan como intereses; los filtros rápidos de municipio y categoría restringen la agenda.
- Muestra primero (★) lo que encaja con tus intereses y **solo avisa de eso** cuando activas «Mostrar solo mis intereses». Sin intereses marcados, no presupone gustos.
- Al cambiar de agenda se reinician los intereses y la línea base de avisos, para no recibir avisos falsos ni temas de otra agenda.
- Funciona con el sitio estático de GitHub Pages y con el servidor Python, consultando actividades y categorías; no necesita /api/profile.

## Funciones incluidas

- Centro geográfico: ubicación actual (con permiso puntual) o municipio elegido, con radio ajustable de 1 a 250 km.
- Distancia geodésica en línea recta; las actividades sin coordenadas se conservan y no se les atribuye una distancia ficticia.
- Pantalla principal desplazable con tarjetas para centro/radio, filtros e intereses; los mismos ajustes están disponibles también en Ajustes.
- Compartir la agenda completa o una actividad concreta mediante el selector nativo de Android.
- Añadir una actividad al calendario mediante `ACTION_INSERT`; la app no solicita permiso para leer ni modificar calendarios directamente.
- Pantalla explicativa «Qué busca Rúa»: aclara que Android consume las fuentes de la agenda y no rastrea webs por su cuenta; los artistas favoritos se comparan localmente con las entidades recibidas.
- Agenda de actividades desde `GET /api/activities`.
- Búsqueda de texto y filtros por municipio/categoría.
- Fichas con tipografía ampliada, participantes sin duplicar el título, etiquetas que saltan de línea y acciones Material Design solo con iconos.
- Dirección del servidor configurable; exige HTTPS y no guarda credenciales.
- Ajustes privados guardados en el almacenamiento interno de la app; permanecen al actualizarla y no se publican en la agenda ni en GitHub.
- Copia de seguridad manual JSON `es.rua.settings` v3: exporta/importa URL, filtros, categorías, municipios, artistas favoritos, radio, centro y coordenadas. También importa copias v1 anteriores (sin artistas) y el paquete `es.rua.private-instance` v1 generado por la migración del perfil del servidor.
- La importación valida el formato y todos los valores antes de sustituir la configuración. El historial de avisos y los permisos del sistema no se copian.
- Avisos locales con WorkManager, consultando el servidor cada seis horas aproximadamente cuando Android lo permita.
- Primera consulta de avisos silenciosa para crear una línea base. Las novedades posteriores que cumplen los filtros pueden generar notificación.
- Las fichas descartadas se pueden **ocultar** y recuperar después desde Ajustes → Eventos ocultos. Se conservan localmente y no vuelven a aparecer en la agenda ni generan avisos mientras estén ocultas.
- Kotlin + Jetpack Compose + AndroidX; sin Firebase, Google Play Services, analítica ni SDK propietario.

## Compilar

Requisitos: JDK 17, Android SDK Platform 35 y Gradle 8.9 o compatible con Android Gradle Plugin 8.7.3.

Desde este directorio:

```bash
gradle testDebugUnitTest
gradle assembleDebug
gradle assembleRelease
```

La compilación release se valida en GitHub Actions. La APK de distribución debe generarse con la clave de publicación privada configurada en los secretos del repositorio. La copia firmada con una clave debug efímera que genera el workflow de CI es solo para pruebas y **no se debe distribuir**.

## Instalar

Descarga `rua-v0.5.0.apk` desde [Releases de GitHub](https://github.com/tizzenn/rua/releases) e instala la APK. Si Android indica que la firma no coincide con la de una instalación anterior, no desinstales sin antes exportar la copia JSON de Ajustes.

En el primer arranque, abre Ajustes y configura la URL HTTPS pública de tu instancia Rúa.

## Distribución y privacidad

- Política de privacidad: [PRIVACY.md](PRIVACY.md).
- Preparación F-Droid: [fdroid/README.md](fdroid/README.md) y [fdroid/metadata.yml.example](fdroid/metadata.yml.example).
- La versión estable 0.5.0 se publica primero en GitHub. La solicitud de inclusión en el repositorio oficial de F-Droid se aplaza hasta cumplir al menos seis meses de mantenimiento público continuado y completar la revisión de licencias, dependencias y metadatos.
- No se debe ejecutar manualmente el workflow «Preparar publicación F-Droid» antes de que se cumpla ese plazo.

## Cambios de 0.5.0

- Nueva acción para ocultar conciertos descartados y recuperarlos desde Ajustes → Eventos ocultos.
- Las fichas ocultas se conservan localmente aunque desaparezcan temporalmente de la agenda remota.
- Las fichas ocultas quedan excluidas de la agenda principal y de las notificaciones.
- Notificaciones de actividades nuevas que cumplen los filtros configurados, incluidos municipio, categoría, radio e intereses musicales.
- Comprobación de novedades tras la actualización manual y mediante WorkManager aproximadamente cada seis horas.
- Primera sincronización silenciosa para evitar notificaciones retroactivas.
- Versión validada mediante CI y prueba de uso en dispositivo Android real.

## Cambios de 0.4.0

- Interfaz reorganizada en una lista única desplazable con tarjetas de ubicación, filtros e intereses en portada y en Ajustes.
- Icono adaptativo Material, rojo sobre negro, ampliado y sin blanco.
- Tipografía de las fichas más grande, nombres de entidades duplicados eliminados y etiquetas de música con ajuste automático de línea.
- Acciones inferiores de cada ficha sustituidas por iconos Material Design accesibles.
- Radio geográfico en torno a ubicación actual o ciudad elegida; usa latitud/longitud del evento cuando la API las ofrece.
- Compartir evento/agenda, acceso a calendario y filtros reorganizados en Ajustes.
- Permisos de ubicación solicitados solo al pulsar «Mi ubicación»; elegir ciudad no requiere permiso.

## Cambios de 0.2.0

- Intereses por persona (temas, lugares y artistas/grupos favoritos), guardados en local e incluidos en el backup JSON v2.
- Lugares dinámicos y perfil de la agenda como punto de partida.
- Corrección: un `null` del servidor ya no se muestra como la palabra «null».
- Pruebas unitarias del procesado de datos y de los intereses.

## Limitaciones conocidas

- No hay cuenta ni registro público: el servidor sigue siendo autohospedado y el cliente es de solo lectura.
- Los avisos son sondeo periódico local, no push instantáneo. Android puede retrasar WorkManager por ahorro de batería. No depende de FCM.
