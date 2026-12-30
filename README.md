# Rúa (v3.5 Autogestión)

Agenda local abierta, generalista y autogestionada. La aplicación musical de v3.3 se conserva como módulo heredado mientras se incorpora un modelo universal de actividades, categorías, entidades, lugares y fuentes.

Las preferencias de cada instancia viven fuera del código, en `RUA_CONFIG_DIR`. Una instalación nueva es neutral; las rutas heredadas siguen siendo compatibles sin imponer ciudades ni géneros.

## Arranque local (Arch Linux)

```bash
export RUA_ADMIN_TOKEN="$(openssl rand -hex 24)"
python server.py                 # http://127.0.0.1:8000
python -m unittest discover -s tests -v
```


## v3.5 — Administración y autohospedaje

- Nuevo panel privado en `/admin.html`, protegido por `RUA_ADMIN_TOKEN`.
- Configuración desde navegador: identidad de la instancia, zona horaria, ámbito, municipios y radio predeterminado.
- Edición validada de categorías jerárquicas. Las categorías omitidas se desactivan en vez de borrarse, para no romper referencias históricas.
- Edición de fuentes desde el panel: ICS, RSS/Atom, JSON, JSON-LD, Tribe API y Cultura API. Las fuentes activas requieren HTTPS; no se aceptan credenciales incrustadas en la URL.
- Configuración persistente separada del código mediante `RUA_CONFIG_DIR`; preparada para volúmenes Docker.
- Despliegue autohospedado con Docker Compose, servicio de recolección separado y volumen persistente.
- Copia de seguridad del volumen Docker mediante `deploy/docker-backup.sh`.
- Las operaciones administrativas requieren Bearer token; el panel solo conserva el token en `sessionStorage` de esa pestaña/sesión.
- 26 pruebas automatizadas, incluyendo autorización, validación de configuración, fuentes, categorías y persistencia.

### Panel de administración

1. Configura un token largo en `RUA_ADMIN_TOKEN`.
2. Arranca Rúa y abre `https://tu-dominio/admin.html`.
3. Introduce el token. El panel permite guardar la configuración, categorías y fuentes.
4. Para cambiar las fuentes, activa solo las que hayas probado. Una fuente con error no equivale a una agenda sin eventos.

Rutas administrativas protegidas:

- `GET /api/admin/config`
- `GET /api/admin/check`
- `PUT /api/admin/instance`
- `PUT /api/admin/categories`
- `PUT /api/admin/sources`

El token se envía mediante `Authorization: Bearer ...`. No se incluye en la URL ni en el HTML. Si `RUA_ADMIN_TOKEN` está vacío, la administración permanece deshabilitada.

### Instalación con Docker Compose

```bash
cp .env.example .env
python -c 'import secrets; print(secrets.token_urlsafe(48))'
# Copia el token generado a RUA_ADMIN_TOKEN en .env y configura dominio/correo.
docker compose up -d --build
```

La web escucha solo en `127.0.0.1:8000` del host para colocarla detrás de Caddy, Nginx o Traefik. El volumen `rua-data` conserva SQLite y los JSON de configuración entre actualizaciones. El contenedor de recolección consulta las fuentes cada seis horas por defecto (`RUA_COLLECTOR_INTERVAL`).

Para generar las claves VAPID dentro del volumen persistente (opcional, para notificaciones web):

```bash
docker compose exec rua python push.py genkeys
```

Para copia de seguridad del volumen:

```bash
./deploy/docker-backup.sh
```

Para restaurar, detén los servicios y restaura el contenido del archivo comprimido en el volumen `rua-data`. No publiques el archivo `.env`, el volumen de datos ni las claves VAPID.

Para crear las claves VAPID en esta instalación: `sudo -u rua env RUA_CONFIG_DIR=/var/lib/rua /opt/rua/.venv/bin/python /opt/rua/push.py genkeys`. El panel no permite modificar código ni secretos del servidor. Las categorías y fuentes se validan antes de guardarse. La federación y el registro público todavía no están implementados; el cliente Android nativo sí está disponible en `android/`.

## Cambios de v3.4 Core

- Nuevo modelo universal `activities`, separado del esquema musical heredado `events`.
- Entidades, lugares, categorías múltiples y procedencia de cada fuente.
- Migración aditiva: los eventos musicales existentes se conservan en `events` y se proyectan en `activities`; no se elimina la tabla anterior.
- El estado del evento y el grado de verificación son campos distintos. Las actualizaciones de fuentes secundarias no degradan la verificación existente.
- Ámbito geográfico configurable en `instance.json`; las actividades genéricas se validan contra los municipios de la instancia, no contra una lista global fija.
- Nuevas rutas: `GET /api/activities`, `GET /api/categories`, `GET /api/instance` y `POST /api/activities` (administración autenticada).
- Los conectores pueden declarar `model: "activity"` y `category_ids` para enviar fichas al modelo generalista. Ejemplo: `examples-source-activity.json` (plantilla desactivada, no es una fuente real).
- El endpoint antiguo `/api/events` permanece disponible para no romper la PWA musical durante la transición.
- Pruebas de API, categorías múltiples, entidades, ámbito local y no degradación de verificación.

### Configuración territorial

`instance.json` contiene `geographic_mode`, `municipalities`, `default_radius_km` y `timezone`. Para una instancia local, se admiten actividades en los municipios configurados. `geographic_mode: "unrestricted"` elimina la lista de municipios, pero no se recomienda para una agenda comunitaria local.

### Conector genérico

Una fuente generalista debe declarar explícitamente sus categorías y municipio predeterminado cuando la página no proporciona una localidad inequívoca. No se clasifica automáticamente cualquier contenido como evento. Se puede consultar con `python collector.py --dry-run` antes de activar la escritura.


No necesita dependencias para web, API, RSS ni recolector. Para enviar push: `pip install -r requirements.txt`.

## Cambios de v3.3

- Catálogo ampliado de 1 a 63 artistas y grupos gallegos, con alias controlados, estilos y referencia documental por entrada.
- Detección de varios artistas en un mismo título; se conserva el nombre canónico y se deduplican coincidencias por alias.
- Nuevo lector JSON-LD de schema.org (`Event`, `MusicEvent`, `Festival`): extrae artistas, recinto, fecha, enlace y oferta de entradas. Incluye prueba automatizada.
- Preparadas como candidatas, pero desactivadas hasta validar su HTML real, las agendas de Turismo de Santiago, Turismo de Ourense y Oazis Vigo.
- Para evitar falsos cabezas de cartel, se priorizan las coincidencias del título y solo se analiza la descripción si el título no identifica artistas.
- Corregido el alias incorrecto que asociaba «Lil GZ» a Hard GZ.
- Pruebas de regresión para colaboraciones, alias y cobertura documental del catálogo.

## Cambios de v3.2

- Panel de salud de fuentes: registra cada ejecución, errores, eventos leídos, nuevos, actualizados y descartados.
- Endpoint `/api/status` para consultar la última ejecución de cada fuente sin exponer sus URL.
- La PWA actualiza la agenda al abrirse, al volver a primer plano y cada cinco minutos mientras está visible.
- Filtro geográfico más estricto: evita falsos positivos como Santiago de Chile y corrige topónimos acentuados (A Coruña, O Porriño, Moaña).
- Validación de enlaces de eventos: solo HTTPS, sin credenciales ni esquemas ejecutables.
- La deduplicación impide que una fuente secundaria rebaje un evento de confirmado a anunciado o no verificado.

## Cambios de v3.1

- Catálogo `artists.json`: detecta artistas aunque una ficha no escriba el género en el título. En v3.3 se amplía a 63 artistas/grupos y se admiten varias coincidencias por evento.
- Cada evento puede tener una fuente del evento y otra fuente independiente que acredita el estilo.
- Una ficha oficial puede quedar como **ANUNCIADO** sin que se marque como **CONFIRMADO**.
- La fecha de anuncio no se rellena con la fecha de recolección ni con la fecha de publicación. Solo se guarda cuando la fuente proporciona un campo explícito de anuncio. La preventa se guarda por separado.
- El filtro geográfico da prioridad a la localidad del recinto. Una mención a Vigo en el itinerario no convierte un recinto de Mos u O Porriño en un evento de Vigo.
- Conectores: ICS, RSS/Atom, JSON configurable, JSON-LD schema.org, API REST de The Events Calendar (Concertos do Xacobeo) y lector para la API JSON documentada de Axenda de Cultura (esta última queda desactivada hasta validar su disponibilidad HTTPS actual).
- Migración SQLite automática a esquema 5.
- El envío push ya no marca como notificados los eventos si no se pudo entregar ningún aviso; quedan pendientes para reintentar.
- Interfaz: muestra fuente del evento, fuente del estilo, fecha de anuncio/preventa y estado de verificación.

## Fuentes y recolector

La sección de estado de la PWA distingue fuentes correctas, pendientes y con error. Un error de consulta no equivale a una búsqueda sin resultados. Los registros se guardan en SQLite y se consultan en `/api/status`.

Las fuentes se configuran en `sources.json`. Las fuentes candidatas con lector JSON-LD se mantienen desactivadas hasta confirmar que publican eventos estructurados compatibles; no se presentan como fuentes activas.

```bash
python collector.py --dry-run     # no escribe ni notifica
python collector.py               # importa y notifica nuevos eventos
```

Fuentes activadas:

- **Concertos do Xacobeo**: endpoint REST de The Events Calendar (`/wp-json/tribe/events/v1/events`). Se limita a eventos futuros y después se aplica el filtro estricto de ciudad y estilo.
- **Axenda de Cultura de Galicia**: calendario ICS y RSS del portal oficial Open Data de la Xunta.

La API JSON antigua de Cultura está preparada, pero desactivada: el manual oficial describe `POST /services/abertos` y parámetros como `dini`, `dfin`, `concello`, `paxina` e `idioma`. En una prueba manual comunicada el 15/11/2026, el endpoint devolvió HTTP 403 tanto con el agente de usuario predeterminado como con `Rua-collector/4.0`, acompañado de una página HTML de error de Apache en vez de JSON. No se intenta eludir esa denegación: la fuente queda desactivada hasta que exista una vía pública autorizada y comprobable.

`ics.txt` no se crea automáticamente. Para guardar el ICS configurado y buscar texto en él:

```bash
python -c 'import json; from pathlib import Path; import collector; s=json.loads(Path("sources.json").read_text()); u=next(x["url"] for x in s if x.get("type")=="ics"); d=collector.fetch(u); Path("/tmp/rua-agenda.ics").write_bytes(d); print(f"Guardado: {len(d)} bytes")'
grep -Ei "Rango|Motivos|SIN estilo" /tmp/rua-agenda.ics | head -40
```

El lector de Concertos do Xacobeo usa la API pública estándar del plugin The Events Calendar; su respuesta real debe comprobarse con `--dry-run` en tu equipo antes de desplegar. No se importan como confirmados eventos que solo aparezcan en fichas agregadas. El lector JSON-LD está probado con fixtures locales, pero las tres agendas candidatas siguen desactivadas hasta validar su marcado real.

### Catálogo de artistas

`artists.json` contiene 63 entradas iniciales y acepta:

- `name`: nombre canónico.
- `aliases`: variantes de escritura.
- `styles`: estilos acreditados.
- `style_source_url`: fuente que acredita esos estilos.

Referencias iniciales del catálogo: [Orgullo Galego — música en galego](https://orgullogalego.gal/musica-en-galego/), [iAM R A P — escena gallega](https://www.iamrap.es/articulo/listas-musicales/rap-galicia-emergente-descubrir-2025/20250313163825088450.html), [RTVE — Rap desde Galicia](https://www.rtve.es/play/audios/hyperlevel/hyperlevel-rap-desde-galicia/16140537/) y [La Voz de Galicia — nuevas voces urbanas](https://www.lavozdegalicia.es/noticia/fugas/2025/12/05/span-langgl1spanspan-langgl2spanspan-langgl3spaneles-relevo-da-musica-urbana-galega/0003_202512SF5P1991.htm). Las entradas enlazan la referencia concreta usada para su clasificación.

Añade artistas emergentes y underground cuando haya una fuente razonable que permita acreditar su encaje. El catálogo solo ayuda a detectar artistas: no convierte por sí solo una ficha de evento en confirmación. Las coincidencias del título prevalecen; la descripción solo se usa como respaldo si no hay coincidencias en el título.

### Restricciones geográficas y de género

- La cobertura geográfica la define cada instancia; el núcleo no contiene una lista fija de ciudades.
- La localidad real del recinto prevalece sobre la ciudad mencionada en la descripción o en el itinerario de gira.
- No se infiere la fecha de anuncio a partir de `pubDate`, `updated`, `CREATED`, `DTSTAMP` o la fecha en que se ejecuta el recolector.
- El evento debe tener fecha futura, artista identificable, ciudad permitida y estilo acreditado por texto o catálogo.
- La deduplicación usa artista + ciudad + fecha, no la sala.

### Bandsintown y Songkick

No se hacen llamadas no autorizadas ni se simula que se han consultado. Según la documentación vigente, Bandsintown vincula por defecto cada clave a un artista y exige autorización expresa para usos de plataforma/multiartista; no concede claves públicas para rastrear cualquier artista. Songkick indica actualmente que no tramita nuevas claves para proyectos personales o de hobby y que el acceso de plataforma está sujeto a licencia/partnership. Por tanto, no se activan conectores ficticios ni scraping que incumpla sus condiciones. Referencias: [Bandsintown — acceso y condiciones](https://help.artists.bandsintown.com/en/articles/7053475-what-is-the-bandsintown-api), [Songkick — estado del acceso API](https://www.songkick.com/developer).

## Web Push

```bash
python push.py genkeys
export RUA_VAPID_SUBJECT="mailto:tu@correo.es"
```

- Push requiere HTTPS público o localhost.
- Abre la PWA y pulsa **ACTIVAR AVISOS**.
- Antes del primer envío, ejecuta `python push.py notify --mark-only` si ya hay eventos antiguos en la base de datos.
- Sin novedades no se envía aviso. Si no se puede entregar ningún push, los eventos no se marcan como notificados.
- Prueba extremo a extremo en Android pendiente de un despliegue HTTPS real.

## Despliegue

1. Copia el proyecto a `/opt/rua`.
2. Crea entorno: `python -m venv .venv && .venv/bin/pip install -r requirements.txt`.
3. Configura `/etc/rua.env` con permisos 600: `RUA_ADMIN_TOKEN`, `RUA_BASE_URL=https://rua.tudominio.es`, `RUA_VAPID_SUBJECT`, `RUA_CONFIG_DIR=/var/lib/rua` y `RUA_DB=/var/lib/rua/rua.sqlite3`.
4. Instala `deploy/*.service` y `deploy/rua-collector.timer` en `/etc/systemd/system/`.
5. `StateDirectory=rua` crea `/var/lib/rua` con propietario del servicio.
6. `systemctl enable --now rua.service rua-collector.timer`.
7. Configura Caddy con `deploy/Caddyfile`.

El temporizador del recolector está configurado cada seis horas para detectar anuncios con antelación. El servidor integrado es para uso personal detrás de un proxy inverso.

## Seguridad

- Solo se sirve `public/`; no se exponen SQLite ni el código.
- `RUA_ADMIN_TOKEN` protege la administración y la importación por API.
- En producción, usa HTTPS delante de Rúa y un token aleatorio largo; no expongas directamente el puerto del servidor.
- No subas `vapid_private.pem` ni `rua.sqlite3`. La clave VAPID se guarda en `RUA_CONFIG_DIR/vapid_private.pem` (por defecto, junto a la configuración).
- `/api/push/subscribe` es público y tiene límite configurable (`RUA_MAX_SUBSCRIPTIONS`, 500 por defecto).

## Importación manual

```bash
python server.py import eventos-ejemplo.json
```

## Cliente Android estable 0.5.0

El cliente Android nativo está disponible en `android/` y en las [releases de GitHub](https://github.com/tizzenn/rua/releases). Reutiliza `GET /api/activities`, no requiere cambiar el backend y no incorpora Firebase ni servicios propietarios. Incluye filtros, intereses musicales y de artistas, centro/radio geográfico, avisos locales mediante WorkManager, copias JSON, compartir, añadir al calendario y ocultación recuperable de eventos descartados. Las novedades que cumplen los filtros pueden generar notificaciones locales; la primera sincronización establece una línea base silenciosa. Requiere servidor HTTPS. Instrucciones y privacidad en `android/README.md`. La versión 0.5.0 está validada mediante CI y prueba en un dispositivo Android real. La solicitud de inclusión en el repositorio oficial de F-Droid se aplaza hasta cumplir al menos seis meses de mantenimiento público continuado.

## Perfil privado de la instancia

Las preferencias del motor (artistas seguidos, temas, municipios de referencia, radios, temporadas y modos de viaje)
se guardan en `RUA_CONFIG_DIR/profile.json`, fuera del árbol del código. La configuración geográfica de la instancia
se guarda junto a ella en `instance.json`. En una instalación nueva, Rúa empieza con un perfil neutral y sin lugares
o artistas preseleccionados.

- `presets/*.json` son plantillas genéricas opcionales; no representan los gustos de quien mantiene el proyecto.
- `artists.json` es un catálogo público de entidades y alias para reconocer eventos; no es una lista de favoritos.
- La API pública y el sitio estático no publican artistas seguidos, anclas personales, radios, niveles de afinidad ni
  indicadores derivados del perfil.
- El cliente Android no descarga perfiles de la agenda. Sus preferencias se guardan en el almacenamiento privado del
  dispositivo y se trasladan mediante la copia JSON manual de Ajustes.

Para una ejecución local, configura `RUA_CONFIG_DIR` (por defecto `instance-config/`, ignorado por Git) y ejecuta
`python configure.py`. En GitHub Actions se pueden guardar los JSON privados como secretos del repositorio:
`RUA_INSTANCE_JSON` y `RUA_PROFILE_JSON`. Si no se definen, la publicación será una agenda general sin perfil.

Copia privada completa (instancia + perfil), con validación y sin sobrescribir por accidente:

```bash
python tools/private_config.py export ~/rua-private-instance-backup.json
python tools/private_config.py import ~/rua-private-instance-backup.json --replace
```

El formato `es.rua.private-instance` es una copia del perfil del motor del servidor; no es el backup de Ajustes Android.
Para GitHub Actions, extrae cada objeto y guárdalo como secreto (nunca como archivo del repositorio):

```bash
jq -c '.instance' ~/rua-private-instance-backup.json | gh secret set RUA_INSTANCE_JSON
jq -c '.profile' ~/rua-private-instance-backup.json | gh secret set RUA_PROFILE_JSON
```

## Ámbito geográfico (municipio)
Orden de decisión para cada actividad: 1) **`venues.json`** (municipio real del local; p. ej. *Sala Queen* está en **Mos**,
aunque algún agregador la ponga en Vigo), 2) el campo de municipio de la fuente (ICS: «Lugar - Municipio»; Xacobeo: ciudad
del local), 3) el texto del lugar, 4) el `municipality` de la fuente. `instance.json` admite `municipality_aliases`
(`Orense` → `Ourense`) y `provinces` (una provincia al final del lugar no cuenta como municipio, así Ribadavia no pasa
por «Ourense»). Un municipio fuera de `municipalities` se descarta, salvo `geographic_mode: unrestricted`.

## Fuentes (modelo `activity`)
Xacobeo, el ICS y el RSS de la Axenda pasan al modelo general con categorías; se añade **La Ganzúa** (fichas JSON-LD,
tercero: respeta `robots.txt`, espera 2 s entre peticiones, activable/desactivable con `enabled`). La API JSON de Cultura
sigue **desactivada** (HTTP 403, no se intenta eludir). Las URLs de Santiago y Ourense de La Ganzúa no están verificadas.
Duplicados entre fuentes (mismo municipio y día, título equivalente) se fusionan y conservan todas las procedencias.
Cancelado/aplazado se detecta por texto, `STATUS:CANCELLED` (ICS) y `eventStatus` (JSON-LD), y avisa una vez si ya habías
recibido la actividad.

### Diagnóstico de una fuente
```bash
python collector.py --inspect "Nombre de la fuente" [--all]
```
Muestra los primeros elementos crudos, cuántos se aceptan o descartan y por qué, el reparto por categoría y lo que el
perfil destaca.

## Pruebas

```bash
python -m compileall -q .
python -m unittest discover -s tests -v
```

GitHub Actions ejecuta estas comprobaciones en cada pull request hacia `main`/`master` y en cada push a esas ramas (`.github/workflows/python-tests.yml`). El workflow de publicación mantiene su propia ejecución operativa; las pruebas no dependen de recolectar webs externas.

## Vigilancia de fuentes y revisión de lo inferido
**Fuentes que fallan en silencio.** Una web que cambia de formato suele devolver 0 elementos sin dar error. Una ejecución
cuenta como *mala* si falla o devuelve 0 elementos; tras `RUA_BAD_RUNS_ALERT` (3 por defecto) ejecuciones malas seguidas de
una fuente **activa**, `collector.py` avisa **una vez** por consola y por push («Rúa: fuente sin datos»). Si el push no está
configurado el aviso sale en cada ejecución por consola hasta que se arregle. Al recuperarse la fuente, una nueva avería
vuelve a avisar. `GET /api/status` añade `consecutive_bad` por fuente y `unhealthy` en el resumen.

**Revisión de lo inferido.** Cuando un interés del perfil (p. ej. «rap») se asigna por palabra clave o artista, la actividad
queda con `review: "pending"` (se sigue publicando y avisando: no se pierde antelación). Para corregir falsos positivos:
```bash
curl -H "Authorization: Bearer $RUA_ADMIN_TOKEN" "http://127.0.0.1:8000/api/admin/review?state=pending"
curl -X POST -H "Authorization: Bearer $RUA_ADMIN_TOKEN" -H "Content-Type: application/json" \
     -d '{"id": 12, "action": "reject"}' http://127.0.0.1:8000/api/admin/review     # confirm | reject | restore
```
`reject` oculta la actividad en `/api/activities` y en los avisos, y **no reaparece** aunque la fuente la repita
(`state=rejected` lista las descartadas; `restore` la devuelve a pendiente). `confirm` la marca como verificada.
No hay pantalla de revisión en la web ni en Android todavía: por ahora es solo API.


## Alojamiento GRATIS sin servidor (GitHub Actions + GitHub Pages)
No hace falta ningún servidor ni dejar el PC encendido. El workflow `.github/workflows/rua-agenda.yml`, cada 6 horas
(o con el botón *Run workflow*, o al editar la configuración), hace esto:

1. Restaura la base de datos desde una *release* llamada `rua-state` (así no hay que guardar binarios en el repositorio).
2. Pasa las pruebas y ejecuta `collector.py`.
3. Aplica `review.json` (ver abajo) y, si existe el secreto `NTFY_TOPIC`, manda avisos por **ntfy**.
4. Genera el sitio estático con `publish_static.py` (carpeta `site/`) y lo publica en GitHub Pages.
5. Guarda la base de datos de vuelta en la release.

**Qué publica:** `index.html` (lista general con buscador y filtros), `feed.xml` (RSS general), `activities.json`, `profile.json`, `categories.json`, `status.json` y copias sin extensión en `api/activities`,
`api/profile`, etc., por si un cliente espera las mismas rutas que el servidor. Los JSON no llevan huellas internas, errores ni URLs de fuentes.

**Privacidad del perfil:** en esta modalidad, `profile.json` es público e incluye los nombres de artistas seguidos y las anclas/radios geográficos configurados. `activities.json` también publica los niveles de relevancia (`tier`), los motivos (`why`) y las coordenadas/distancias calculadas para las actividades. Son datos de la agenda que administra la instancia, no datos de visitantes, pero pueden revelar gustos y zonas habituales. No publiques una configuración personal en un repositorio público si no quieres hacer visibles esos datos; una opción de exportación privada/anonimizada queda como mejora pendiente.

**Puesta en marcha (una sola vez):**
1. Sube el código a `main` (el workflow programado solo corre desde la rama principal).
2. GitHub → *Settings → Pages → Build and deployment → Source: **GitHub Actions***.
3. Pestaña *Actions → Rúa agenda → Run workflow*. Al terminar, la web está en `https://<usuario>.github.io/<repo>/`.

**Avisos en el móvil (opcional, gratis):** instala la app **ntfy**, suscríbete a un tema con nombre largo y aleatorio (quien
lo conozca puede leer los avisos) y guárdalo como secreto del repo: *Settings → Secrets and variables → Actions → New
repository secret → `NTFY_TOPIC`*. Se avisa de las categorías privadas configuradas en `instance-config/profile.json` (nuevas y cancelaciones) y de fuentes
rotas. Sin ese secreto simplemente no hay avisos. *Web Push* necesita un servidor que reciba las suscripciones, por eso aquí se usa ntfy.

**Corregir falsos positivos sin servidor: `review.json`.** Edítalo desde la web de GitHub (icono del lápiz) y confirma el
cambio: el siguiente despliegue lo aplica.
```json
{"reject": [{"title": "Nombre de la actividad", "date": "2026-12-04"}], "confirm": [{"title": "Otra"}]}
```
`reject` la oculta para siempre (no reaparece aunque la fuente la repita), `confirm` la marca como verificada, `date` es opcional.
Un `review.json` mal escrito se ignora con un aviso en el registro y no rompe el despliegue.

**Límites y cosas a vigilar**
- **Gratis para repositorios públicos.** En uno privado, Actions tiene minutos limitados y Pages puede no estar disponible en el plan gratuito.
- **Repo público = datos públicos.** La release `rua-state` contiene la base de datos (actividades, no suscripciones: aquí no se guardan).
- **Las ejecuciones programadas se desactivan** si el repo público pasa 60 días sin actividad: se reactivan con un clic en la pestaña Actions.
- **Las webs de origen podrían bloquear las IP de GitHub** (están fuera de España). La primera ejecución lo dirá en su registro; el aviso «fuente sin datos» también.
- Las horas del cron son UTC y GitHub puede retrasar las ejecuciones programadas unos minutos.

## Cambiar de lugar o de público (el ejemplo no ata a nada)
Los lugares de una instancia se guardan en configuración privada, no en el
código: se reparte en tres capas, todas editables.

| Capa | Fichero | Qué decide |
|---|---|---|
| **Dónde** | `instance.json` | municipios, alias (`Orense=Ourense`), provincias, o «cualquier lugar» |
| **Qué** | `profile.json` | qué se destaca y de qué se avisa por defecto, y cómo se reconocen los temas |
| **De dónde salen los datos** | `sources.json`, `venues.json`, `artists.json` | fuentes y locales de ese lugar |

**Lo configura la persona que publica la agenda, y lo ajusta cada persona usuaria.** El perfil de la agenda es solo el punto
de partida: en la web (*Mis intereses*, se guarda en el navegador) y en la app Android cada persona elige sus temas y lugares.

```bash
python configure.py --list                              # perfiles: rap (ejemplo), running, cultura, neutral
python configure.py --name "Agenda de ejemplo" --municipalities "Municipio A,Municipio B" --profile neutral --clear-sources
python configure.py --everywhere --profile neutral      # sin límite geográfico y sin intereses fijos
python configure.py --profile rap                       # vuelve al perfil de ejemplo
```
`--clear-sources` y `--clear-venues` vacían esas listas (guardan copia `.bak`) porque las fuentes de un lugar no valen para otro.
Después añade las fuentes del tuyo en `sources.json` (hay un ejemplo en `examples-source-activity.json`) y comprueba cada una con
`python collector.py --inspect "Nombre"`. Para crear tu propia agenda: haz un *fork* del repositorio, ejecuta `configure.py`,
ajusta las fuentes y activa GitHub Pages (sección «Alojamiento GRATIS»). La app Android solo necesita la dirección de tu sitio.

Los presets son opcionales y no se aplican automáticamente. `neutral` es el punto de partida recomendado.


## Qué buscas y hasta dónde vas (alcance por distancia)
Rúa separa tres preguntas que antes iban mezcladas:

| Pregunta | Dónde se decide | Ejemplo |
|---|---|---|
| **¿Qué recojo?** Todo Galicia, sin filtrar por ciudad | `sources.json` + `reach.ingest_km` | un concierto en Mos, Ribadavia o A Coruña entra |
| **¿Qué me interesa?** Tres niveles | `profile.json` (`follow`, `highlight`/`interests`, `discover`) | Sigues · Para ti · Por descubrir |
| **¿Hasta dónde voy?** | `profile.json › reach` | radios configurables alrededor de los centros privados; temporadas y modos opcionales |

**Niveles de interés** (de más a menos), cada uno con su radio:
- **Sigues** (`follow`): artistas por nombre o alias (`Alias A`). Se aceptan lejos (`reach.tiers.followed`, 250 km) y siempre avisan.
- **Para ti**: encaja con tus temas (`highlight`, p. ej. «rap», detectado por etiquetas, palabras clave o el catálogo `artists.json`). Radio normal de cada ancla.
- **Por descubrir**: música sin etiqueta de tu género en una **sala donde suele haber lo que te gusta** (≥3 actos y ≥30 % de interés, aprendido de tus propios datos). Radio reducido (×0,6). Sirve para encontrar grupos emergentes que no conoces. No avisa salvo que lo pidas en `notify_tiers`.

**Alcance:** cada *ancla* es una ciudad con su radio en km. La distancia es en línea recta al municipio de la actividad
(`places.csv`, 308 municipios gallegos). Lo permitido = `km del ancla × multiplicador del nivel × época × modo`. Las anclas con `"modes": ["escapada"]`
solo cuentan en ese modo. Una actividad entra si cae dentro del radio de **alguna** ancla activa.

La web estática publica una agenda general y no contiene distancias a centros personales, artistas seguidos ni razones de afinidad. Los filtros elegidos en el navegador se guardan localmente.

**Avisos** (`ci_notify.py` / app): el motor del servidor puede usar el perfil privado local para decidir qué avisar; esos datos no se incluyen en la publicación.

```bash
python configure.py --anchors "Ciudad A:25,Ciudad B:25" --follow "Artista A,Artista B"
python configure.py --no-reach                       # vuelve a la lista de municipios
python tools/build_places.py --provinces 15,27,32,36 # regenera places.csv (otra región: otros códigos INE)
```

**Precisión de las coordenadas** (`places.csv`, columna `fuente`): 220 municipios con la posición del núcleo urbano según GeoNames (~3 km), 3 corregidos a mano
(Mos, Ames, Barbadás: GeoNames no los trae) y 85 aproximados por código postal (hasta ~10 km, sobre todo concellos rurales). 5 concellos pequeños no tienen datos. Corrige o añade con `places_overrides.csv`
(`ine,nombre,lat,lon,nota`) y vuelve a ejecutar `tools/build_places.py`. Los lugares que una fuente menciona y no están en la tabla se rechazan con el motivo
«lugar desconocido» y el recolector los resume al final de cada fuente.

**Límites a tener en cuenta**
- La distancia es en línea recta, no por carretera ni por tiempo de viaje.
- Los grupos emergentes que solo anuncian en redes sociales no los ve ninguna fuente: «Por descubrir» solo encuentra lo que está en las agendas y ticketing que se leen.
- La app Android 0.5.0 ya integra tarjetas de ubicación/filtros/intereses, tipografía ampliada, iconos Material Design, ocultación recuperable de eventos y notificaciones locales de novedades. CI y prueba física completadas.

## Revisión técnica (resumen de lo corregido)
Tests aislados de tu configuración (`tests/fixtures`); duplicados que fusionaban eventos distintos; exposiciones largas descartadas como «pasado» (ahora se usa el fin del evento);
alias de artistas que son palabras corrientes («Ánima», «Arce»…) disparando rap; exportación sin tope silencioso y con descripciones acotadas; un elemento defectuoso ya no tumba el recolector;
el workflow no sobrescribe el estado si falla la descarga y comprueba la integridad antes de guardar; clave de «ya avisado» en la app por contenido y no por id; permisos mínimos por trabajo.
