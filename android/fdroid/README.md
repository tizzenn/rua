# Preparación de publicación en F-Droid

Este directorio contiene material de preparación. **No significa que Rúa esté publicada en el catálogo oficial de F-Droid ni que la receta esté lista para enviarse.** La inclusión oficial sigue pendiente.

## Estado de la solicitud oficial

- Primera propuesta: [fdroiddata MR !62940](https://gitlab.com/fdroid/fdroiddata/-/merge_requests/62940).
- Estado: cerrada por F-Droid el 18 de diciembre de 2026.
- Motivos indicados por el mantenedor: no se siguió la plantilla de Merge Request y la app todavía no cumplía la política de mantenimiento público durante más de seis meses.
- No fue un rechazo por un error de compilación de la app.
- **No volver a abrir una propuesta equivalente hasta cumplir el requisito temporal** y completar los puntos de la plantilla. Mantener el desarrollo y las versiones de forma pública, con cambios verificables y fechas visibles.

Se ha preparado [SUBMISSION_MR_TEMPLATE.md](SUBMISSION_MR_TEMPLATE.md) con la plantilla oficial de nuevas aplicaciones y respuestas específicas para Rúa. Las casillas pendientes son deliberadas: no se deben marcar como hechas sin evidencia.

## Identidad de la aplicación

- Application ID: `es.rua.app`
- Nombre: Rúa
- Versión del código integrado: 0.4.0 (versionCode 4). No se ha declarado como lanzamiento estable de F-Droid.
- Licencia declarada: AGPL-3.0-only (revisar también licencias de recursos y dependencias antes de solicitar inclusión).
- Código: https://github.com/tizzenn/rua
- Incidencias: https://github.com/tizzenn/rua/issues
- Subproyecto Android: `android/`

## Metadatos de la ficha upstream

La ficha de usuario final debe mantenerse en el repositorio de Rúa, no duplicarse en fdroiddata. La carpeta Fastlane debe incluir descripción, resumen, icono, changelog y capturas reales; el locale `en-US` es obligatorio para la propuesta. Comprobar el árbol actual antes de enviar: las capturas reales de la versión final siguen pendientes según la revisión previa.

La categoría propuesta para la app es `Schedule` (agenda de actividades), en lugar de la categoría generalista `Internet`. Está aplicada en el ejemplo de metadata y en el workflow del repositorio F-Droid personal; validar con `fdroid lint` al preparar una versión.

## Construcción prevista

El proyecto usa Gradle Kotlin DSL, Android Gradle Plugin 8.7.3, Gradle 8.9, Kotlin 2.0.21, JDK 17 y Android SDK Platform 35. El módulo Android es `android/app`.

La receta de fdroiddata debe construir desde el código fuente, no descargar el APK de GitHub Actions:

- `RepoType: git`
- `Repo: https://github.com/tizzenn/rua`
- `subdir: android`
- Gradle: `assembleRelease`
- `commit`: SHA completo e inmutable del lanzamiento, no una rama ni el nombre del tag.

El archivo `metadata.yml.example` es orientativo. Añadir el bloque `Builds` solo cuando exista un tag estable y se haya validado la receta. No activar actualización automática hasta verificar la convención de tags y la compatibilidad con fdroidserver.

## APK de CI y canales de distribución

El artefacto `app-release-unsigned.apk` sirve para comprobar la salida de publicación sin firma. El APK `app-release-debug-signed.apk` generado por CI usa una clave debug efímera y es solo para pruebas: no distribuirlo.

Hay dos canales diferentes y sus firmas no deben confundirse:

1. **Repositorio personal de tizzenn:** el workflow `.github/workflows/release-fdroid.yml` se activa con tags `v*`, firma el APK con la clave de Rúa y publica el índice del repositorio personal. Requiere los secretos indicados más abajo.
2. **Catálogo oficial F-Droid:** fdroiddata compila desde el código fuente y F-Droid gestiona la firma del repositorio, salvo que se habilite y valide el mecanismo de compilaciones reproducibles y firma upstream que exija su política vigente.

Una instalación firmada por una clave no se puede actualizar con otra clave. Antes de publicar el primer APK, decidir y documentar cómo se relacionarán las instalaciones del repositorio personal y las del catálogo oficial. No asumir que serán intercambiables.

## Requisitos antes de solicitar inclusión

### Política y mantenimiento
- [ ] Acreditar más de seis meses de mantenimiento público activo, según la política de inclusión de F-Droid.
- [ ] Conservar un historial público claro: commits relevantes, versiones, incidencias atendidas y changelogs.
- [ ] Completar y revisar la plantilla oficial en `SUBMISSION_MR_TEMPLATE.md`.
- [ ] Encontrar o crear la incidencia RFP y referenciarla en la MR.
- [ ] Confirmar contacto de mantenimiento y que el issue tracker está activo.

### Código y versiones
- [x] PR Android integrada en `main` (PR #12; merge commit `5c4aaacc68ef7b0a9137cc58db78450494198efd`).
- [x] Application ID actual: `es.rua.app`.
- [ ] Definir política de versionCode estrictamente creciente y versionName semántica.
- [ ] Decidir estrategia de firma para ambos canales.
- [ ] Crear tag de lanzamiento desde el árbol final y fijar el SHA completo en metadata.
- [ ] Verificar que la metadata contiene solo la versión actual.

### Compilación y dependencias
- [ ] Compilar `assembleRelease` desde una copia limpia del commit de lanzamiento.
- [ ] Ejecutar `testDebugUnitTest` y las pruebas pertinentes.
- [ ] Verificar que F-Droid puede resolver dependencias con su infraestructura permitida, sin descargas ad hoc ni binarios precompilados.
- [ ] Revisar dependencias transitivas y licencias.
- [ ] Habilitar y demostrar compilaciones reproducibles según la política actual de F-Droid, o documentar una excepción aceptada por sus mantenedores.
- [ ] Comprobar tamaño final y decidir si ABI splits aportarían una reducción significativa.
- [ ] Ejecutar `fdroid lint` y resolver avisos y errores.

### Privacidad y permisos
- [ ] Revisar permisos efectivos del APK generado, no solo el manifiesto fuente.
- [ ] Confirmar ubicación opcional, solicitud bajo acción explícita y que las coordenadas no se envían a la agenda.
- [ ] Confirmar ausencia de telemetría, publicidad, crash reporting y rastreadores.
- [ ] Verificar almacenamiento local de intereses e historial.
- [ ] Verificar exportación/importación JSON y advertencia de que el backup puede incluir URL y coordenadas.
- [ ] Mantener `allowBackup=false` y política de privacidad pública.

### Experiencia y materiales
- [ ] Probar la build final en dispositivos reales y versiones Android representativas.
- [ ] Probar ubicación denegada/aproximada/precisa, notificaciones, reinicio, actualización, backup/restore y cambio de agenda.
- [ ] Revisar accesibilidad y traducciones.
- [ ] Añadir capturas reales de la versión final a Fastlane, incluyendo `en-US`.
- [ ] Completar changelog y revisar que la descripción no prometa funciones ausentes.

## Política de firma y distribución

F-Droid compila desde el código fuente. Si no se habilitan compilaciones reproducibles y el procedimiento de firma upstream requerido, el APK del catálogo oficial se firmará con la clave del repositorio F-Droid. La firma de la distribución personal de tizzenn es independiente. Android no permite actualizar una instalación con un APK firmado por una clave distinta.

No subir keystores ni contraseñas al repositorio ni a GitHub Actions.

## Publicación automática en el repositorio personal

El workflow `.github/workflows/release-fdroid.yml` publica al crear un tag `v*`. Antes de crear el primer tag, configura los secretos en **Settings → Secrets and variables → Actions** de `tizzenn/rua`:

- `RUA_KEYSTORE_B64`: keystore PKCS12 de firma propia codificado en Base64.
- `RUA_KEYSTORE_PASS`: contraseña del almacén.
- `RUA_KEY_ALIAS`: alias (opcional; por defecto `rua`).
- `RUA_KEY_PASS`: contraseña de la clave (opcional; por defecto la del almacén).
- `FDROID_DEPLOY_KEY`: clave privada SSH con acceso de escritura a `tizzenn/fdroid`.
- `FDROID_KEYSTORE_B64` y `FDROID_KEYSTORE_PASS`: keystore y contraseña del índice personal, que deben coincidir con los usados por las otras apps de ese repositorio.

Genera una clave exclusiva de Rúa en una máquina segura con JDK 17:

```bash
keytool -genkeypair -v -keystore rua-release.p12 -storetype PKCS12 \
  -alias rua -keyalg RSA -keysize 4096 -validity 10000
base64 -w0 rua-release.p12
```

Guarda el keystore y sus contraseñas fuera de GitHub en una copia segura. La clave de Rúa no debe compartirse con otras aplicaciones. No crees el tag de publicación hasta haber probado el APK y confirmado todos los secretos.

## Referencias oficiales

- [F-Droid Inclusion Policy](https://f-droid.org/docs/Inclusion_Policy/)
- [Submitting to F-Droid: Quick Start Guide](https://f-droid.org/docs/Submitting_to_F-Droid_Quick_Start_Guide/)
- [Build Metadata Reference](https://f-droid.org/docs/Build_Metadata_Reference/)
- [Reproducible Builds](https://f-droid.org/docs/Reproducible_Builds/)
- [fdroiddata contribution guide](https://gitlab.com/fdroid/fdroiddata/-/blob/master/CONTRIBUTING.md)
