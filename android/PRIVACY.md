# Privacidad de Rúa para Android

Última revisión: 16 de diciembre de 2026.

Rúa para Android es un cliente de solo lectura para una agenda Rúa que la persona configura. No crea una cuenta y no incorpora analítica, publicidad, Firebase, Google Play Services ni SDKs de seguimiento.

## Datos que permanecen en el dispositivo

La aplicación guarda en preferencias privadas locales:
- URL HTTPS de la agenda elegida.
- Filtros, intereses y municipios seleccionados.
- Radio y centro geográfico guardado, incluidas sus coordenadas cuando existen.
- Estado local necesario para evitar repetir avisos (identificadores de actividades ya conocidas y configuración de notificaciones).

Estos datos no se envían como un perfil personal a la agenda. La aplicación consulta los endpoints públicos de la agenda configurada para obtener actividades y categorías. No solicita ni importa el perfil privado de esa agenda. Como en cualquier conexión web, el servidor elegido puede recibir la dirección IP y los datos técnicos habituales de la petición HTTP.

## Ubicación

La ubicación del dispositivo es opcional. Rúa solo solicita permiso de ubicación cuando la persona pulsa la acción para usar su ubicación actual. No necesita ubicación para elegir un municipio manualmente.

Las coordenadas se guardan localmente para calcular distancias y filtrar avisos. No se incluyen en las peticiones a la agenda Rúa. Android o el proveedor de ubicación/geocodificación del dispositivo pueden tratar datos de ubicación conforme a sus propios servicios y políticas.

## Notificaciones

Si se activan, WorkManager consulta la agenda configurada periódicamente (aproximadamente cada seis horas, sujeto a las restricciones de Android). Los identificadores de actividades conocidas se guardan localmente para no repetir avisos. No se usa un servicio push de terceros.

## Copias y actualizaciones

Los datos privados (URL, filtros, categorías, municipios y artistas favoritos, radio y centro geográfico) se guardan en el almacenamiento interno de la aplicación. Los artistas favoritos se comparan localmente con las entidades incluidas en cada actividad; no se envían a la agenda. Las actualizaciones normales de la app conservan esos datos mientras se mantenga el mismo identificador de paquete y la misma firma de actualización.

La copia automática del sistema Android está desactivada (allowBackup=false). Para migrar a otro dispositivo o guardar una copia, la persona puede exportar voluntariamente un archivo JSON desde Ajustes e importarlo después. Ese archivo incluye la URL de agenda y, si está configurado, el centro y sus coordenadas: debe guardarse de forma privada.

Desinstalar la aplicación elimina sus datos locales. Exporta una copia antes de desinstalar si quieres conservarlos.

## Contacto y cambios

Código fuente y contacto para incidencias: https://github.com/tizzenn/rua/issues

Esta política describe el comportamiento de la aplicación Android. La agenda o servidor al que se conecte la persona tiene su propia política y configuración de registros.
