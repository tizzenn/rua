# Rúa 0.5.0 — versión estable para Android

Primera versión estable del cliente Android nativo.

## Novedades
- Ocultar conciertos descartados y recuperarlos desde Ajustes → Eventos ocultos.
- Conservar localmente las fichas ocultas aunque desaparezcan temporalmente de la agenda remota.
- Excluir los eventos ocultos de la agenda principal y de las notificaciones.
- Recibir notificaciones locales de actividades nuevas que cumplen los filtros configurados.
- Comprobar novedades tras la actualización manual y mediante WorkManager aproximadamente cada seis horas.
- Primera sincronización silenciosa para evitar notificaciones retroactivas.

## Validación
- Pruebas unitarias y compilación release correctas en GitHub Actions.
- APK probada en un dispositivo Android real; funcionamiento confirmado.

## Distribución
Esta versión se publica para descarga directa desde GitHub. La solicitud de inclusión en el repositorio oficial de F-Droid se aplaza hasta cumplir al menos seis meses de mantenimiento público continuado.
