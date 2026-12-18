# Preparación de publicación en F-Droid

Este directorio contiene material de preparación. **No significa que Rúa esté publicada ni que esta receta esté lista para enviarse todavía.** La ficha definitiva debe incorporarse al repositorio oficial fdroiddata cuando exista una versión estable etiquetada y verificada.

## Identidad de la aplicación

- Application ID: es.rua.app
- Nombre: Rúa
- Versión de desarrollo prevista en esta rama: 0.4.0 (versionCode 4; aún no es lanzamiento F-Droid) (no declarar todavía como versión final de F-Droid)
- Licencia del repositorio: GNU AGPL v3 (confirmar que todos los recursos y componentes de Android quedan cubiertos y conservar los avisos).
- Código: https://github.com/tizzenn/rua
- Incidencias: https://github.com/tizzenn/rua/issues
- Subproyecto Android: android/

## Metadatos de la ficha upstream

Ya se han añadido descripciones y changelog en `fastlane/metadata/android/en-US/` y `fastlane/metadata/android/es-ES/`, además del icono PNG rojo/negro en la ruta inglesa. Faltan capturas de pantalla reales de la versión final: no se deben sustituir por mockups ni capturas de una build antigua. Tras validar el APK en un dispositivo, añadir al menos dos capturas de la lista y de Ajustes.

## Construcción prevista

El proyecto usa Gradle Kotlin DSL, Android Gradle Plugin 8.7.3, Gradle 8.9, Kotlin 2.0.21, JDK 17 y Android SDK Platform 35. El módulo Android es android/app.

La receta de fdroiddata debe construir desde el código fuente, no descargar el APK de GitHub Actions. Esquema previsto para la ficha externa:

- RepoType: git
- Repo: https://github.com/tizzenn/rua
- Build subdir: android
- Build system: Gradle
- Gradle task de publicación: assembleRelease (F-Droid firma el APK que genera)
- commit: SHA completo de un commit/tag de lanzamiento, nunca una rama móvil.

La plantilla metadata.yml.example es orientativa. Sustituir todos los marcadores por los valores de la versión final y validar con fdroid lint antes de enviar el MR a fdroiddata.

## APK de CI para pruebas

El artefacto `app-release-unsigned.apk` se mantiene para validar la salida que compilaría F-Droid. GitHub Actions genera además `app-release-debug-signed.apk`, firmado con la clave debug efímera del runner, exclusivamente para instalar y probar el comportamiento de release. Esa firma NO sirve para distribuir ni actualizar instalaciones finales y no se debe enviar a F-Droid.

## Requisitos antes de solicitar inclusión

### Código y versiones
- [ ] PR Android integrado en main tras CI verde y revisión funcional.
- [ ] Application ID es.rua.app y la firma de actualización quedan congelados antes de la primera publicación.
- [ ] Definir política de versionCode estrictamente creciente y versionName semántica.
- [ ] Crear tag de lanzamiento firmado o verificable, desde un árbol limpio; la receta debe fijar el SHA completo.
- [ ] No cambiar applicationId ni perder la clave de firma que se use para distribuir APKs fuera de F-Droid. Si F-Droid firma con su propia clave, las instalaciones de F-Droid no serán actualizables con APKs firmados por otra clave; decidir la estrategia de distribución antes de publicar.

### Compilación y dependencias
- [ ] Compilar assembleRelease desde una copia limpia del commit de lanzamiento.
- [ ] Ejecutar testDebugUnitTest y todas las pruebas relevantes.
- [ ] Verificar que F-Droid puede resolver las dependencias desde sus repositorios permitidos y compilar sin descargas ad hoc ni binarios precompilados.
- [ ] Revisar dependencias transitivas y licencias; mantener solo componentes libres y sin SDKs propietarios.
- [ ] Comparar el APK de CI con una compilación independiente y documentar diferencias; objetivo: compilación reproducible.
- [ ] Confirmar que no se incluyen secretos, tokens, claves privadas, perfiles personales ni endpoints de desarrollo.

### Privacidad y permisos
- [ ] Revisar manifest y permisos efectivos del APK (no solo el manifiesto fuente).
- [ ] Confirmar que ubicación es opcional, se pide bajo acción explícita y no se envía al servidor de agenda.
- [ ] Confirmar que no hay telemetría, publicidad, crash reporting ni rastreadores.
- [ ] Mantener ajustes e historial en almacenamiento privado local; no incluirlos en los datos públicos de la agenda.
- [ ] Verificar exportación/importación JSON, validación de archivos y advertencia sobre coordenadas incluidas en la copia.
- [ ] Mantener allowBackup=false y explicar que las copias manuales son la vía de migración.
- [ ] Publicar y enlazar la política de privacidad android/PRIVACY.md.

### Experiencia y materiales
- [ ] Prueba en dispositivos reales: Android mínimo soportado, Android actual, ubicación denegada/aproximada/precisa, notificaciones, reinicio, actualización encima de versión anterior, importación/exportación y cambio de agenda.
- [ ] Revisar accesibilidad, traducciones y textos de permisos.
- [ ] Preparar icono final, capturas reales y descripción corta/larga en los idiomas que se vayan a mantener.
- [ ] Completar changelog por versión y datos de contacto.
- [ ] Revisar que el nombre y la descripción no prometen funciones aún no implementadas.

## Política de firma y distribución

F-Droid compila desde el código fuente y normalmente firma los APK con su clave de repositorio. La firma de F-Droid será distinta de la firma de un APK distribuido directamente por GitHub. Android no permite actualizar una instalación con APK firmado por una clave distinta. Antes del primer lanzamiento hay que decidir si:
1. F-Droid será el canal principal y se aceptará que su firma sea independiente; o
2. se configurará un procedimiento de compilación reproducible y verificación de APKs upstream para conservar una identidad de firma común cuando la infraestructura de F-Droid lo permita.

No subir keystores ni contraseñas al repositorio ni a GitHub Actions.

## Envío

Cuando todos los puntos estén cerrados:
1. Crear la versión y tag definitivos en este repositorio.
2. Probar la receta con fdroidserver y validar metadata con fdroid lint.
3. Crear una rama en https://gitlab.com/fdroid/fdroiddata y añadir metadata/es.rua.app.yml con el SHA exacto del lanzamiento.
4. Abrir el Merge Request siguiendo la guía oficial de F-Droid.
5. Atender la revisión de metadatos, licencia, permisos, dependencias y compilación reproducible.

Referencias oficiales:
- https://f-droid.org/docs/Submitting_to_F-Droid_Quick_Start_Guide/
- https://f-droid.org/docs/Build_Metadata_Reference/
- https://f-droid.org/docs/Reproducible_Builds/


## Publicación automática en el repositorio personal

El workflow `.github/workflows/release-fdroid.yml` publica al crear un tag `v*`.
Compila `android/app:assembleRelease`, crea una GitHub Release y actualiza
el índice del repositorio personal `tizzenn/fdroid`. No usa la firma debug
de CI.

Antes de crear el primer tag, configura estos secretos en
**Settings → Secrets and variables → Actions** del repositorio `tizzenn/rua`:

- `RUA_KEYSTORE_B64`: keystore PKCS12 de firma propia, codificado en Base64.
- `RUA_KEYSTORE_PASS`: contraseña del almacén.
- `RUA_KEY_ALIAS`: alias de la clave (opcional; por defecto `rua`).
- `RUA_KEY_PASS`: contraseña de la clave (opcional; por defecto la del almacén).
- `FDROID_DEPLOY_KEY`: clave privada SSH con acceso de escritura al repositorio `tizzenn/fdroid`.
- `FDROID_KEYSTORE_B64` y `FDROID_KEYSTORE_PASS`: keystore y contraseña del índice F-Droid personal; deben ser los mismos que ya usan Lembra y Bote.

Genera una clave exclusiva de Rúa en una máquina segura con JDK 17:

```bash
keytool -genkeypair -v -keystore rua-release.p12 -storetype PKCS12 \
  -alias rua -keyalg RSA -keysize 4096 -validity 10000
base64 -w0 rua-release.p12
```

Guarda el resultado Base64 como secreto `RUA_KEYSTORE_B64` y conserva
una copia segura del archivo y sus contraseñas fuera de GitHub. La clave
de firma de Rúa no debe compartirse con Lembra ni Bote.

No crees el tag de publicación hasta haber probado la APK en un dispositivo
real y confirmado que todos los secretos están configurados. La primera
publicación fija la identidad de firma para todas las actualizaciones futuras.
