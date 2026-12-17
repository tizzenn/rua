# Rúa para Android (cliente nativo)

Primera implementación del cliente Android de Rúa. Consume la API generalista ya existente del servidor v3.5; no duplica el recolector ni la base de datos.

## Una app para cualquier lugar y cualquier público
La app **no lleva ningún lugar ni tema fijado**. Tú indicas la dirección de una agenda Rúa (tu servidor o un sitio de GitHub Pages) y la app:
- Saca los **lugares** de los datos de esa agenda (no hay una lista de ciudades en el código).
- No descarga ningún perfil personal desde la agenda. Cada persona elige **estilos musicales y artistas/grupos favoritos** en *Mis intereses*; todo queda guardado solo en el móvil. Los filtros de municipio y categoría son independientes.
- Compara los artistas favoritos con los nombres de entidad que publica cada actividad. Los estilos musicales y artistas favoritos se combinan como intereses; los filtros rápidos de municipio y categoría restringen la agenda.
- Muestra primero (★) lo que encaja con tus intereses y **solo avisa de eso** cuando activas «Mostrar solo mis intereses». Sin intereses marcados, no presupone gustos.
- Al cambiar de agenda se reinician los intereses y la línea base de avisos, para no recibir avisos falsos ni temas de otra agenda.
- Funciona con el sitio estático de GitHub Pages y con el servidor Python, consultando actividades y categorías; no necesita /api/profile.

## Funciones de esta versión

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
- Copia de seguridad manual JSON es.rua.settings v3: exporta/importa URL, filtros, categorías, municipios, artistas favoritos, radio, centro y coordenadas. También importa copias v1 anteriores (sin artistas) y el paquete es.rua.private-instance v1 generado por la migración del perfil del servidor. Este último restaura artistas, categorías y el primer centro/radio; no puede representar los centros adicionales, temporadas y modos avanzados del servidor.
- La importación valida el formato y todos los valores antes de sustituir la configuración. El historial de avisos y los permisos del sistema no se copian.
- Avisos locales con WorkManager, consultando el servidor cada seis horas aproximadamente cuando Android lo permita.
- La primera consulta de avisos establece una línea base silenciosa; solo las actividades descubiertas después pueden generar notificación. Los IDs se guardan localmente para evitar repeticiones.
- Kotlin + Jetpack Compose + AndroidX; sin Firebase, Google Play Services, analítica ni SDK propietario.

## Compilar

Requisitos: JDK 17, Android SDK Platform 35 y Gradle 8.9 o compatible con Android Gradle Plugin 8.7.3.

Desde este directorio:

```bash
gradle assembleDebug
```

APK de depuración: `app/build/outputs/apk/debug/app-debug.apk`.

Para comprobar también el artefacto de publicación (sin firmar, listo para que F-Droid lo firme):

```bash
gradle testDebugUnitTest
gradle assembleRelease
```

La compilación `release` se valida también en GitHub Actions. El workflow adjunta además `app-release-debug-signed.apk`, firmado solo con una clave debug efímera para poder instalar y probar el build optimizado. Esa firma es de pruebas y no se debe distribuir. F-Droid debe compilar desde el código fuente y firmar su propia distribución; no se debe subir el APK de CI como binario de origen.

Para instalar en un dispositivo conectado:

```bash
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

En el primer arranque, abre Ajustes y configura la URL HTTPS pública de tu instancia Rúa.

## Distribución y privacidad

- Política de privacidad: [PRIVACY.md](PRIVACY.md).
- Preparación F-Droid, lista de comprobación y plantilla de metadatos: [fdroid/README.md](fdroid/README.md) y [fdroid/metadata.yml.example](fdroid/metadata.yml.example).
- La inclusión en F-Droid queda pendiente de una versión estable, tag inmutable, compilación independiente, revisión de licencias/dependencias y pruebas en dispositivos reales.

## Cambios de 0.4.0 (en desarrollo)
- Interfaz reorganizada en una lista única desplazable con tarjetas de ubicación, filtros e intereses en portada y en Ajustes.
- Icono adaptativo Material, rojo sobre negro, ampliado y sin blanco.
- Tipografía de las fichas más grande, nombres de entidades duplicados eliminados y etiquetas de música con ajuste automático de línea.
- Acciones inferiores de cada ficha sustituidas por iconos Material Design accesibles.
- Build de CI: APK release unsigned para F-Droid y copia release firmada con clave debug efímera para pruebas de instalación.
- Radio geográfico en torno a ubicación actual o ciudad elegida; usa latitud/longitud del evento cuando la API las ofrece.
- Compartir evento/agenda, acceso a calendario y filtros reorganizados en Ajustes.
- Permisos de ubicación solicitados solo al pulsar «Mi ubicación»; elegir ciudad no requiere permiso.

## Cambios de 0.2.0
- Intereses por persona (temas, lugares y artistas/grupos favoritos), guardados en local y incluidos en el backup JSON v2.
- Lugares dinámicos (antes el filtro llevaba tres ciudades fijas) y perfil de la agenda como punto de partida.
- Corrección: un `null` del servidor (p. ej. recinto sin datos) ya no se muestra como la palabra «null».
- Pruebas unitarias del procesado de datos y de los intereses (`gradle testDebugUnitTest`).
- El APK de depuración se genera en GitHub Actions y se descarga como artefacto `rua-android-debug`.

## Limitaciones conocidas de 0.1.0

- No hay cuenta ni registro público: el servidor sigue siendo autohospedado y el cliente es de solo lectura.
- Los avisos son sondeo periódico local, no push instantáneo. Android puede retrasar WorkManager por ahorro de batería. No depende de FCM.
- La publicación F-Droid/Play, firma de release, iconografía final, enlaces profundos, modo sin conexión y pruebas en dispositivos reales quedan pendientes.
- La compilación de CI no sustituye las pruebas en un dispositivo físico: comprobar permisos de ubicación aproximada/precisa, geocodificación, selector de compartir y apertura del calendario.
