package es.rua.app

import android.Manifest
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.location.Location
import android.content.pm.PackageManager
import android.provider.CalendarContract
import androidx.core.content.ContextCompat
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.util.Locale

private val Ink = Color(0xFF111111)
private val SurfaceDark = Color(0xFF1C1C1C)
private val Accent = Color(0xFFE65B43)
private val Muted = Color(0xFFAAAAAA)

/** Agenda de demostración (perfil de ejemplo: rap en Galicia). Solo es una sugerencia: cualquier URL HTTPS de una agenda Rúa sirve. */
private const val DEMO_URL = "https://tizzenn.github.io/rua"

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        RuaNotifications.channel(this)
        setContent { RuaTheme { RuaHome() } }
    }
}

@Composable
private fun RuaTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = darkColorScheme(primary = Accent, secondary = Color(0xFFFFB19F), background = Ink,
            surface = SurfaceDark, onPrimary = Color.White, onBackground = Color.White, onSurface = Color.White),
        content = content
    )
}

@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
private fun RuaHome() {
    val context = LocalContext.current
    val prefs = remember { context.getSharedPreferences("rua", Context.MODE_PRIVATE) }
    var serverUrl by remember { mutableStateOf(prefs.getString("server_url", "") ?: "") }
    var notifications by remember { mutableStateOf(prefs.getBoolean("notifications_enabled", false)) }
    var hiddenIds by remember { mutableStateOf(prefs.getStringSet("hidden_activity_ids", emptySet()).orEmpty().toSet()) }
    var hiddenActivities by remember { mutableStateOf(runCatching { RuaApi.parseActivities(prefs.getString("hidden_activity_archive", """{"activities":[]}""") ?: """{"activities":[]}""") }.getOrDefault(emptyList())) }
    var hiddenOpen by remember { mutableStateOf(false) }
    var activities by remember { mutableStateOf<List<RuaActivity>>(emptyList()) }
    var loading by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    var lastUpdated by remember { mutableStateOf<String?>(null) }
    var search by remember { mutableStateOf("") }
    var filterCity by remember { mutableStateOf(prefs.getString("filter_city", "Todas") ?: "Todas") }
    var filterCategory by remember { mutableStateOf(prefs.getString("filter_category", "Todas") ?: "Todas") }
    var radiusKm by remember { mutableFloatStateOf(prefs.getFloat("radius_km", 25f)) }
    var anchorCity by remember { mutableStateOf(prefs.getString("anchor_city", "") ?: "") }
    var cityQuery by remember { mutableStateOf(prefs.getString("anchor_city", "") ?: "") }
    var anchor by remember { mutableStateOf(prefs.getString("anchor_lat", null)?.toDoubleOrNull()?.let { lat -> prefs.getString("anchor_lon", null)?.toDoubleOrNull()?.let { lon -> GeoAnchor(prefs.getString("anchor_label", "Centro") ?: "Centro", lat, lon) } }) }
    var anchorLabel by remember { mutableStateOf(prefs.getString("anchor_label", "") ?: "") }
    var locationStatus by remember { mutableStateOf("Elige una ciudad o usa tu ubicación") }
    var aboutOpen by remember { mutableStateOf(false) }
    var settingsOpen by remember { mutableStateOf(serverUrl.isBlank()) }
    var interests by remember { mutableStateOf(Interests(
        followedArtists = prefs.getStringSet("interest_artists", emptySet()).orEmpty().toSet(),
        musicStyles = prefs.getStringSet("interest_music_styles", emptySet()).orEmpty().toSet())) }
    var onlyInterests by remember { mutableStateOf(prefs.getBoolean("only_interests", false) && (prefs.getStringSet("interest_artists", emptySet()).orEmpty().isNotEmpty() || prefs.getStringSet("interest_music_styles", emptySet()).orEmpty().isNotEmpty())) }
    var interestsOpen by remember { mutableStateOf(false) }
    var locationExpanded by remember { mutableStateOf(false) }
    var filtersExpanded by remember { mutableStateOf(false) }
    var categoryNames by remember { mutableStateOf<Map<String, String>>(emptyMap()) }
    val scope = rememberCoroutineScope()
    var backupStatus by remember { mutableStateOf<String?>(null) }
    val exportSettingsLauncher = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("application/json")) { uri ->
        if (uri != null) {
            backupStatus = runCatching {
                val json = RuaSettingsBackup.export(prefs)
                context.contentResolver.openOutputStream(uri)?.bufferedWriter(Charsets.UTF_8)?.use { it.write(json) }
                    ?: error("No se pudo abrir el archivo de destino.")
                "Copia de ajustes exportada correctamente."
            }.getOrElse { "No se pudo exportar: ${it.message ?: "error desconocido"}" }
        }
    }
    val exportFavoritesLauncher = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("application/json")) { uri ->
        if (uri != null) {
            backupStatus = runCatching {
                val json = RuaSettingsBackup.exportFavorites(interests.followedArtists)
                context.contentResolver.openOutputStream(uri)?.bufferedWriter(Charsets.UTF_8)?.use { it.write(json) }
                    ?: error("No se pudo abrir el archivo de destino.")
                "Lista de favoritos exportada correctamente."
            }.getOrElse { "No se pudo exportar: ${it.message ?: "error desconocido"}" }
        }
    }
    val importSettingsLauncher = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) {
            backupStatus = runCatching {
                val json = readSettingsBackup(context, uri)
                val imported = RuaSettingsBackup.parse(json)
                if (imported.favoritesOnly) {
                    val previous = interests.followedArtists
                    val merged = (previous + imported.followedArtists)
                        .distinctBy { it.lowercase(Locale.ROOT) }.toSet()
                    val added = merged.size - previous.size
                    check(prefs.edit().putStringSet("interest_artists", merged)
                        .putBoolean("interests_initialized", true).commit()) {
                        "No se pudieron guardar los favoritos."
                    }
                    interests = interests.copy(followedArtists = merged)
                    if (added == 0) "La lista no añadía nombres nuevos; ya estaban todos guardados."
                    else "Se añadieron $added favoritos. Ahora tienes ${merged.size} artistas y grupos."
                } else {
                    val newUrl = if (imported.preserveServerUrl) serverUrl
                        else if (imported.serverUrl.isBlank()) "" else RuaApi.normalizeBaseUrl(imported.serverUrl)
                    val sourceChanged = newUrl != serverUrl
                    val requestedNotifications = if (imported.includesNotifications) imported.notifications else notifications
                    val notificationsAllowed = !requestedNotifications || RuaNotifications.hasPermission(context)
                    val restoredNotifications = requestedNotifications && notificationsAllowed
                    RuaSettingsBackup.apply(prefs, imported.copy(serverUrl = newUrl, notifications = restoredNotifications))
                    serverUrl = newUrl
                    notifications = restoredNotifications
                    filterCity = imported.filterCity
                    filterCategory = imported.filterCategory
                    radiusKm = imported.radiusKm
                    anchorCity = imported.anchorCity
                    cityQuery = imported.anchorCity
                    anchorLabel = imported.anchorLabel
                    anchor = imported.anchorLat?.toDoubleOrNull()?.let { lat ->
                        imported.anchorLon?.toDoubleOrNull()?.let { lon -> GeoAnchor(imported.anchorLabel.ifBlank { "Centro" }, lat, lon) }
                    }
                    interests = Interests(followedArtists = imported.followedArtists, musicStyles = imported.musicStyles)
                    onlyInterests = imported.onlyInterests
                    if (sourceChanged) {
                        prefs.edit().putBoolean("interests_initialized", true).putBoolean("baseline_initialized", false)
                            .remove("known_activity_ids").remove("known_activity_states").remove("hidden_activity_ids")
                            .remove("hidden_activity_archive").apply()
                        hiddenIds = emptySet()
                        hiddenActivities = emptyList()
                        activities = emptyList()
                        lastUpdated = null
                    }
                    RuaNotifications.schedule(context, restoredNotifications)
                    "Ajustes importados correctamente." +
                        (imported.migrationNotice?.let { " $it" } ?: "") +
                        (if (sourceChanged) " La agenda ha cambiado; se iniciará una nueva sincronización." else "") +
                        (if (imported.notifications && !notificationsAllowed) " Los avisos se han dejado desactivados porque Android no ha concedido el permiso de notificaciones." else "")
                }
            }.getOrElse { "No se pudo importar: ${it.message ?: "archivo no válido"}" }
        }
    }

    fun chooseCity(value: String) {
        anchorCity = value
        cityQuery = value
        prefs.edit().putString("anchor_city", value).putString("anchor_mode", "city").apply()
        scope.launch {
            locationStatus = "Localizando $value…"
            val found = withContext(Dispatchers.IO) { Geo.geocode(context, value) }
            anchor = found
            anchorLabel = value
            if (found != null) prefs.edit().putString("anchor_lat", found.latitude.toString()).putString("anchor_lon", found.longitude.toString()).putString("anchor_label", value).apply()
            else prefs.edit().remove("anchor_lat").remove("anchor_lon").remove("anchor_label").apply()
            locationStatus = if (found != null) "Centro: $value" else "No pude localizar $value; el radio no se aplicará."
        }
    }

    fun acceptCurrentLocation(location: Location?) {
        if (location == null) { locationStatus = "No hay ubicación reciente. Activa la ubicación del dispositivo e inténtalo de nuevo."; return }
        anchor = GeoAnchor("Mi ubicación", location.latitude, location.longitude)
        anchorLabel = "Mi ubicación"
        prefs.edit().putString("anchor_mode", "current").putString("anchor_lat", location.latitude.toString()).putString("anchor_lon", location.longitude.toString()).putString("anchor_label", "Mi ubicación").apply()
        locationStatus = "Centro: mi ubicación"
    }

    val locationPermissionLauncher = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { result ->
        if (result.values.any { it }) Geo.currentLocation(context, ::acceptCurrentLocation)
        else locationStatus = "Permiso denegado. Puedes elegir una ciudad."
    }

    fun requestCurrentLocation() {
        val fine = ContextCompat.checkSelfPermission(context, Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED
        val coarse = ContextCompat.checkSelfPermission(context, Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED
        if (!fine && !coarse) locationPermissionLauncher.launch(arrayOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION))
        else Geo.currentLocation(context, ::acceptCurrentLocation)
    }

    LaunchedEffect(activities, anchorCity) { if (anchor == null && anchorCity.isNotBlank()) chooseCity(anchorCity) }

    fun hideActivity(activity: RuaActivity) {
        val key = Activities.key(activity)
        val next = hiddenIds + key
        hiddenIds = next
        hiddenActivities = (hiddenActivities.filterNot { Activities.key(it) == key } + activity)
        prefs.edit().putStringSet("hidden_activity_ids", next)
            .putString("hidden_activity_archive", RuaApi.encodeActivities(hiddenActivities)).apply()
    }

    fun restoreActivity(activity: RuaActivity) {
        val key = Activities.key(activity)
        hiddenIds = hiddenIds - key
        hiddenActivities = hiddenActivities.filterNot { Activities.key(it) == key }
        prefs.edit().putStringSet("hidden_activity_ids", hiddenIds)
            .putString("hidden_activity_archive", RuaApi.encodeActivities(hiddenActivities)).apply()
    }

    fun saveInterests(value: Interests) {
        interests = value
        prefs.edit().putStringSet("interest_categories", emptySet())
            .putStringSet("interest_municipalities", emptySet())
            .putStringSet("interest_artists", value.followedArtists)
            .putStringSet("interest_music_styles", value.musicStyles).apply()
        if (value.isEmpty && onlyInterests) { onlyInterests = false; prefs.edit().putBoolean("only_interests", false).apply() }
    }

    fun refresh() {
        if (serverUrl.isBlank()) { settingsOpen = true; return }
        scope.launch {
            loading = true; error = null
            try {
                val loaded = withContext(Dispatchers.IO) {
                    Pair(RuaApi.activities(serverUrl), RuaApi.categoryNames(serverUrl))
                }
                activities = loaded.first; categoryNames = loaded.second
                if (notifications) RuaNotifications.checkNow(context)
                // Una agenda remota nunca inicializa preferencias personales.
                // La instalación empieza neutral; solo importación o elección local las modifica.
                if (!prefs.getBoolean("interests_initialized", false)) {
                    prefs.edit().putBoolean("interests_initialized", true).apply()
                }
                lastUpdated = java.time.LocalDateTime.now().format(DateTimeFormatter.ofPattern("HH:mm", Locale("es", "ES")))
            } catch (e: Exception) { error = e.message ?: "No se pudo conectar con Rúa." }
            finally { loading = false }
        }
    }

    val permissionLauncher = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        notifications = granted
        prefs.edit().putBoolean("notifications_enabled", granted).apply()
        RuaNotifications.schedule(context, granted)
    }

    LaunchedEffect(serverUrl) { if (serverUrl.isNotBlank()) refresh() }

    val categories = remember(activities) { activities.flatMap { it.categories }.distinct().sorted() }
    val cities = remember(activities) { Activities.municipalities(activities) }
    LaunchedEffect(cities) { if (filterCity != "Todas" && filterCity !in cities) { filterCity = "Todas"; prefs.edit().putString("filter_city", "Todas").apply() } }
    val visible = remember(activities, hiddenIds, search, filterCity, filterCategory, interests, onlyInterests, anchor, radiusKm) {
        Activities.ordered(activities.filter { a ->
            Activities.key(a) !in hiddenIds &&
            (filterCity == "Todas" || a.municipality.equals(filterCity, true)) &&
            (filterCategory == "Todas" || a.categories.any { it.equals(filterCategory, true) }) &&
            (anchor == null || Geo.withinRadius(a.latitude, a.longitude, anchor!!.latitude, anchor!!.longitude, radiusKm.toDouble())) &&
            (!onlyInterests || interests.matches(a)) &&
            listOf(a.title, a.description, a.municipality, a.venue, a.entities.joinToString(" "), a.categories.joinToString(" "))
                .joinToString(" ").contains(search, ignoreCase = true)
        }, interests)
    }

    Scaffold(containerColor = Ink, topBar = {
        TopAppBar(
            title = { Column { Text("RÚA", fontWeight = FontWeight.Black, letterSpacing = 3.sp); Text("AGENDA ABIERTA", fontSize = 10.sp, color = Muted, letterSpacing = 2.sp) } },
            actions = {
                IconButton(onClick = { shareText(context, "Agenda de Rúa", serverUrl) }, enabled = serverUrl.isNotBlank()) { Icon(painterResource(R.drawable.ic_share), contentDescription = "Compartir agenda", tint = Muted) }
                IconButton(onClick = { settingsOpen = true }) { Icon(painterResource(R.drawable.ic_settings), contentDescription = "Ajustes", tint = Color.White) }
                IconButton(onClick = { refresh() }, enabled = !loading) { Icon(painterResource(R.drawable.ic_refresh), contentDescription = "Actualizar agenda", tint = Accent) }
            }, colors = TopAppBarDefaults.topAppBarColors(containerColor = Ink, titleContentColor = Color.White)
        )
    }) { padding ->
        LazyColumn(
            modifier = Modifier.fillMaxSize().padding(padding),
            contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 8.dp, bottom = 36.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            item {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                        Surface(color = if (error == null && activities.isNotEmpty()) Color(0xFF214D38) else Color(0xFF4A3028), shape = RoundedCornerShape(50)) {
                            Text(if (error == null && activities.isNotEmpty()) "  CONECTADO  " else "  ${if (error != null) "SIN CONEXIÓN" else "CONFIGURA EL SERVIDOR"}  ",
                                modifier = Modifier.padding(vertical = 5.dp), fontSize = 11.sp, fontWeight = FontWeight.Bold)
                        }
                        Spacer(Modifier.width(10.dp))
                        Text(lastUpdated?.let { "Actualizado $it" } ?: "", color = Muted, fontSize = 13.sp)
                        Spacer(Modifier.weight(1f))
                        Text("${visible.size} eventos", color = Muted, fontSize = 14.sp)
                    }
                    if (error != null) Text(error!!, color = Color(0xFFFF9D88), modifier = Modifier.fillMaxWidth(), fontSize = 14.sp)
                    OutlinedTextField(value = search, onValueChange = { search = it }, modifier = Modifier.fillMaxWidth(),
                        placeholder = { Text("Buscar artistas, salas, actividades…", color = Muted) }, singleLine = true,
                        shape = RoundedCornerShape(12.dp), colors = OutlinedTextFieldDefaults.colors(focusedBorderColor = Accent, unfocusedBorderColor = Color.DarkGray))
                    Card(Modifier.fillMaxWidth(), colors = CardDefaults.cardColors(containerColor = SurfaceDark)) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(7.dp)) {
                            Row(
                                Modifier.fillMaxWidth().clickable { locationExpanded = !locationExpanded },
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Column(Modifier.weight(1f)) {
                                    Text("HASTA DÓNDE VOY", color = Accent, fontSize = 13.sp, fontWeight = FontWeight.Bold, letterSpacing = 1.sp)
                                    Text(
                                        "${anchorLabel.ifBlank { "Sin centro" }} · ${radiusKm.toInt()} km",
                                        color = Muted, fontSize = 13.sp
                                    )
                                }
                                Text(if (locationExpanded) "⌃" else "⌄", color = Accent, fontSize = 24.sp)
                            }
                            if (locationExpanded) {
                                Text(locationStatus, color = Muted, fontSize = 13.sp, lineHeight = 19.sp)
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                                    TextButton(onClick = { requestCurrentLocation() }) { Text("MI UBICACIÓN", color = Accent, fontSize = 12.sp) }
                                    if (cities.isNotEmpty()) {
                                        var cityMenu by remember { mutableStateOf(false) }
                                        Box {
                                            TextButton(onClick = { cityMenu = true }) { Text("CIUDADES DE LA AGENDA ▾", color = Accent, fontSize = 12.sp) }
                                            DropdownMenu(expanded = cityMenu, onDismissRequest = { cityMenu = false }) {
                                                cities.forEach { place -> DropdownMenuItem(text = { Text(place) }, onClick = { cityMenu = false; chooseCity(place) }) }
                                            }
                                        }
                                    }
                                }
                                Row(verticalAlignment = Alignment.CenterVertically) {
                                    OutlinedTextField(value = cityQuery, onValueChange = { cityQuery = it }, modifier = Modifier.weight(1f),
                                        label = { Text("Cualquier ciudad o municipio") }, singleLine = true)
                                    TextButton(onClick = { if (cityQuery.isNotBlank()) chooseCity(cityQuery.trim()) }) { Text("IR", color = Accent) }
                                }
                                Row(verticalAlignment = Alignment.CenterVertically) {
                                    Text("Radio", color = Muted, fontSize = 14.sp)
                                    Spacer(Modifier.weight(1f))
                                    Text("${radiusKm.toInt()} km", color = Color.White, fontWeight = FontWeight.Bold, fontSize = 15.sp)
                                }
                                Slider(value = radiusKm, onValueChange = { radiusKm = it }, onValueChangeFinished = { prefs.edit().putFloat("radius_km", radiusKm).apply() }, valueRange = 1f..250f, steps = 48)
                            }
                        }
                    }
                    Card(Modifier.fillMaxWidth(), colors = CardDefaults.cardColors(containerColor = SurfaceDark)) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Row(
                                Modifier.fillMaxWidth().clickable { filtersExpanded = !filtersExpanded },
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Column(Modifier.weight(1f)) {
                                    Text("FILTROS", color = Accent, fontSize = 13.sp, fontWeight = FontWeight.Bold, letterSpacing = 1.sp)
                                    Text(
                                        listOf(
                                            if (filterCity == "Todas") "Todos los municipios" else filterCity,
                                            if (filterCategory == "Todas") "Todas las categorías" else filterCategory
                                        ).joinToString(" · "),
                                        color = Muted, fontSize = 13.sp
                                    )
                                }
                                Text(if (filtersExpanded) "⌃" else "⌄", color = Accent, fontSize = 24.sp)
                            }
                            if (filtersExpanded) {
                                FilterRow("MUNICIPIO", listOf("Todas") + cities, filterCity) { filterCity = it; prefs.edit().putString("filter_city", it).apply() }
                                FilterRow("CATEGORÍA", listOf("Todas") + categories, filterCategory) { filterCategory = it; prefs.edit().putString("filter_category", it).apply() }
                            }
                        }
                    }
                    Card(Modifier.fillMaxWidth(), colors = CardDefaults.cardColors(containerColor = SurfaceDark)) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Column(Modifier.weight(1f)) {
                                    Text("INTERESES", color = Accent, fontSize = 13.sp, fontWeight = FontWeight.Bold, letterSpacing = 1.sp)
                                    Text("${interests.musicStyles.size} estilos · ${interests.followedArtists.size} artistas y grupos", color = Muted, fontSize = 13.sp)
                                }
                                Switch(checked = onlyInterests, onCheckedChange = { onlyInterests = it; prefs.edit().putBoolean("only_interests", it).apply() })
                            }
                            val selectedStyleLabels = MusicStyles.all.filter { it.id in interests.musicStyles }.map { it.label }
                            if (selectedStyleLabels.isNotEmpty()) {
                                FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                    selectedStyleLabels.forEach { label ->
                                        Surface(color = Accent.copy(alpha = 0.18f), shape = RoundedCornerShape(50)) {
                                            Text(label, color = Color.White, fontSize = 12.sp, modifier = Modifier.padding(horizontal = 10.dp, vertical = 5.dp))
                                        }
                                    }
                                }
                            }
                            if (interests.followedArtists.isNotEmpty()) {
                                Text(interests.followedArtists.sorted().joinToString(" · "), color = Muted, fontSize = 13.sp, maxLines = 2, overflow = TextOverflow.Ellipsis)
                            }
                            TextButton(onClick = { interestsOpen = true }, modifier = Modifier.align(Alignment.End)) {
                                Text("EDITAR ESTILOS Y ARTISTAS", color = Accent, fontSize = 12.sp)
                            }
                        }
                    }
                    HorizontalDivider(color = Color(0xFF333333))
                }
            }
            if (!loading && visible.isEmpty()) {
                item {
                    Box(Modifier.fillMaxWidth().heightIn(min = 220.dp), contentAlignment = Alignment.Center) {
                        Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.padding(28.dp)) {
                            Text(if (error != null) "No se pudo cargar la agenda" else "Todavía no hay actividades", fontSize = 20.sp, fontWeight = FontWeight.Bold)
                            Spacer(Modifier.height(8.dp))
                            Text(if (error != null) "Comprueba la dirección del servidor y vuelve a intentarlo." else "Cuando las fuentes publiquen actividades verificadas, aparecerán aquí.",
                                color = Muted, fontSize = 15.sp, lineHeight = 23.sp)
                            Spacer(Modifier.height(18.dp))
                            TextButton(onClick = { if (error != null) settingsOpen = true else refresh() }) { Text(if (error != null) "CONFIGURAR SERVIDOR" else "RECARGAR", color = Accent) }
                        }
                    }
                }
            } else {
                items(visible, key = { it.id.ifBlank { it.title + it.startsAt } }) {
                    ActivityCard(it, !interests.isEmpty && interests.matches(it), serverUrl, anchor, onHide = { hideActivity(it) })
                }
            }
        }
    }

    if (interestsOpen) InterestsDialog(interests,
        onDismiss = { interestsOpen = false },
        onSave = { saveInterests(it); interestsOpen = false })

    if (settingsOpen) SettingsDialog(serverUrl, notifications, filterCity, filterCategory, cities, categories, onlyInterests, backupStatus,
        anchorLabel, cityQuery, radiusKm, locationStatus, interests,
        hiddenCount = hiddenActivities.size, onShowHidden = { settingsOpen = false; hiddenOpen = true },
        onDismiss = { settingsOpen = false }, onEditInterests = { settingsOpen = false; interestsOpen = true },
        onCityQuery = { cityQuery = it }, onChooseCity = { if (it.isNotBlank()) chooseCity(it.trim()) },
        onCurrentLocation = { requestCurrentLocation() }, onRadiusChange = { radiusKm = it },
        onRadiusFinished = { prefs.edit().putFloat("radius_km", radiusKm).apply() },
        onExportSettings = { backupStatus = null; exportSettingsLauncher.launch("rua-ajustes.json") },
        onExportFavorites = { backupStatus = null; exportFavoritesLauncher.launch("rua-favoritos.json") },
        onImportSettings = { backupStatus = null; importSettingsLauncher.launch(arrayOf("application/json", "text/json", "text/plain")) },
        onAbout = { aboutOpen = true }, onCity = { filterCity = it; prefs.edit().putString("filter_city", it).apply() },
        onCategory = { filterCategory = it; prefs.edit().putString("filter_category", it).apply() },
        onOnlyInterests = { onlyInterests = it; prefs.edit().putBoolean("only_interests", it).apply() },
        onNotifications = { enabled ->
            if (enabled && Build.VERSION.SDK_INT >= 33 && !RuaNotifications.hasPermission(context)) permissionLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
            else { notifications = enabled; prefs.edit().putBoolean("notifications_enabled", enabled).apply(); RuaNotifications.schedule(context, enabled) }
        }, onSave = { value ->
        try {
            val newUrl = RuaApi.normalizeBaseUrl(value)
            if (newUrl != serverUrl) {
                // Otra agenda: sus temas y actividades no son los de la anterior (sin avisos falsos ni intereses ajenos).
                prefs.edit().putBoolean("interests_initialized", false).putBoolean("baseline_initialized", false)
                    .remove("known_activity_ids").remove("known_activity_states").remove("hidden_activity_ids")
                    .remove("hidden_activity_archive").remove("interest_categories").remove("interest_municipalities").remove("interest_artists").apply()
                hiddenIds = emptySet()
                hiddenActivities = emptyList()
                interests = Interests(); onlyInterests = false
            }
            serverUrl = newUrl
            prefs.edit().putString("server_url", serverUrl).apply()
            settingsOpen = false
        } catch (e: Exception) { error = e.message }
    })
    if (hiddenOpen) HiddenActivitiesDialog(
        activities = hiddenActivities,
        agendaUrl = serverUrl,
        anchor = anchor,
        onRestore = ::restoreActivity,
        onDismiss = { hiddenOpen = false }
    )
    if (aboutOpen) AboutSearchDialog(onDismiss = { aboutOpen = false })
}


@Composable
private fun HiddenActivitiesDialog(
    activities: List<RuaActivity>,
    agendaUrl: String,
    anchor: GeoAnchor?,
    onRestore: (RuaActivity) -> Unit,
    onDismiss: () -> Unit
) {
    Dialog(onDismissRequest = onDismiss, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        Surface(
            modifier = Modifier.fillMaxWidth(0.96f).fillMaxHeight(0.90f),
            shape = RoundedCornerShape(22.dp), color = SurfaceDark
        ) {
            Column(Modifier.fillMaxSize().padding(horizontal = 16.dp, vertical = 14.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text("ARCHIVO PERSONAL", color = Accent, fontSize = 10.sp, fontWeight = FontWeight.Bold, letterSpacing = 1.5.sp)
                        Text("Fichas ocultadas", fontSize = 23.sp, fontWeight = FontWeight.Black)
                    }
                    TextButton(onClick = onDismiss) { Text("CERRAR", color = Muted) }
                }
                Text("No se eliminan de la agenda. Puedes recuperarlas cuando quieras.", color = Muted, fontSize = 13.sp)
                HorizontalDivider(color = Color(0xFF393939), modifier = Modifier.padding(vertical = 8.dp))
                if (activities.isEmpty()) {
                    Box(Modifier.weight(1f).fillMaxWidth(), contentAlignment = Alignment.Center) {
                        Text("No hay fichas ocultadas disponibles en esta agenda.", color = Muted)
                    }
                } else {
                    LazyColumn(
                        modifier = Modifier.weight(1f).fillMaxWidth(),
                        contentPadding = PaddingValues(bottom = 16.dp),
                        verticalArrangement = Arrangement.spacedBy(10.dp)
                    ) {
                        items(activities, key = { Activities.key(it) }) { activity ->
                            ActivityCard(activity, agendaUrl = agendaUrl, anchor = anchor, hidden = true, onRestore = { onRestore(activity) })
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun FilterRow(label: String, options: List<String>, selected: String, onSelect: (String) -> Unit) {
    Column(Modifier.fillMaxWidth().padding(top = 5.dp)) {
        Text(label, color = Muted, fontSize = 12.sp, fontWeight = FontWeight.Bold, letterSpacing = 1.2.sp, modifier = Modifier.padding(horizontal = 16.dp, vertical = 3.dp))
        Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 12.dp), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            options.forEach { option ->
                FilterChip(selected = selected == option, onClick = { onSelect(option) }, label = { Text(option, fontSize = 13.sp, lineHeight = 18.sp) },
                    colors = FilterChipDefaults.filterChipColors(selectedContainerColor = Accent, selectedLabelColor = Color.White))
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun ActivityCard(
    activity: RuaActivity, starred: Boolean = false, agendaUrl: String = "", anchor: GeoAnchor? = null,
    hidden: Boolean = false, onHide: () -> Unit = {}, onRestore: () -> Unit = {}
) {
    val context = LocalContext.current
    val date = activity.startsAt.take(10).let { raw ->
        runCatching { LocalDate.parse(raw).format(DateTimeFormatter.ofPattern("EEE, d MMM", Locale("es", "ES"))).uppercase(Locale("es", "ES")) }.getOrDefault(raw)
    }
    val status = when (activity.status.lowercase()) {
        "scheduled" -> "PROGRAMADO"
        "cancelled" -> "CANCELADO"
        "postponed" -> "APLAZADO"
        "completed" -> "FINALIZADO"
        else -> activity.status.ifBlank { "ESTADO PENDIENTE" }.uppercase()
    }
    val verification = when (activity.verification.lowercase()) {
        "official" -> "FUENTE OFICIAL"
        "multiple_sources" -> "VARIAS FUENTES"
        "single_source" -> "UNA FUENTE"
        "unverified" -> "SIN VERIFICAR"
        else -> activity.verification.ifBlank { "VERIFICACIÓN PENDIENTE" }.uppercase()
    }
    Card(colors = CardDefaults.cardColors(containerColor = SurfaceDark), shape = RoundedCornerShape(16.dp), modifier = Modifier.fillMaxWidth()) {
        Column(Modifier.padding(15.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                if (starred) Text("★ ", color = Accent, fontSize = 12.sp, fontWeight = FontWeight.Black)
                Text(date, color = Accent, fontSize = 14.sp, fontWeight = FontWeight.Black, letterSpacing = 1.sp)
                Spacer(Modifier.weight(1f))
                Text(status, color = if (activity.status == "scheduled") Color(0xFF8DD6A8) else Color(0xFFFFC08A), fontSize = 9.sp, fontWeight = FontWeight.Bold)
            }
            Spacer(Modifier.height(4.dp))
            Text(verification, color = Muted, fontSize = 12.sp, letterSpacing = 0.8.sp, lineHeight = 18.sp)
            Spacer(Modifier.height(8.dp))
            Text(activity.title, fontSize = 22.sp, fontWeight = FontWeight.Bold, lineHeight = 29.sp)
            val visibleEntities = activity.entities.filterNot { it.equals(activity.title, ignoreCase = true) }.distinctBy { it.lowercase(Locale.ROOT) }
            if (visibleEntities.isNotEmpty()) Text(visibleEntities.joinToString(" · "), color = Color(0xFFFFB19F), fontSize = 16.sp, lineHeight = 23.sp)
            Spacer(Modifier.height(5.dp))
            Text(listOf(activity.municipality, activity.venue).filter { it.isNotBlank() }.joinToString(" · "), color = Muted, fontSize = 15.sp, lineHeight = 22.sp)
            if (anchor != null) {
                val km = Geo.distanceKm(activity.latitude, activity.longitude, anchor.latitude, anchor.longitude)
                Text(km?.let { "${it.toInt()} km desde ${anchor.label}" } ?: "Distancia no disponible", color = Muted, fontSize = 13.sp, lineHeight = 20.sp)
            }
            if (activity.categories.isNotEmpty()) {
                Spacer(Modifier.height(9.dp))
                FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    activity.categories.take(5).forEach { category -> AssistChip(onClick = {}, label = { Text(category, fontSize = 13.sp, lineHeight = 18.sp) }, enabled = false) }
                }
            }
            if (activity.description.isNotBlank()) {
                Spacer(Modifier.height(9.dp)); Text(activity.description, color = Color(0xFFCCCCCC), fontSize = 15.sp, lineHeight = 24.sp, maxLines = 4, overflow = TextOverflow.Ellipsis)
            }
            val dates = listOfNotNull(activity.announcedAt.takeIf { it.isNotBlank() }?.let { "Anuncio: $it" }, activity.registrationOpensAt.takeIf { it.isNotBlank() }?.let { "Preventa: $it" })
            if (dates.isNotEmpty()) { Spacer(Modifier.height(8.dp)); Text(dates.joinToString(" · "), color = Muted, fontSize = 13.sp, lineHeight = 19.sp) }
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End, verticalAlignment = Alignment.CenterVertically) {
                TextButton(onClick = if (hidden) onRestore else onHide) {
                    Text(if (hidden) "RECUPERAR" else "OCULTAR", color = if (hidden) Accent else Muted, fontSize = 11.sp, fontWeight = FontWeight.Bold)
                }
                IconButton(onClick = { shareActivity(context, activity, agendaUrl) }) { Icon(painterResource(R.drawable.ic_share), contentDescription = "Compartir actividad", tint = Muted) }
                IconButton(onClick = { addToCalendar(context, activity) }) { Icon(painterResource(R.drawable.ic_calendar_month), contentDescription = "Añadir al calendario", tint = Accent) }
                if (activity.sourceUrl.startsWith("https://")) IconButton(onClick = { openUrl(context, activity.sourceUrl) }) { Icon(painterResource(R.drawable.ic_open_in_new), contentDescription = "Abrir fuente", tint = Muted) }
                if (activity.ticketUrl.startsWith("https://")) IconButton(onClick = { openUrl(context, activity.ticketUrl) }) { Icon(painterResource(R.drawable.ic_confirmation_number), contentDescription = "Entradas", tint = Accent) }
            }
        }
    }
}

private fun shareText(context: Context, subject: String, text: String) {
    val intent = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_SUBJECT, subject).putExtra(Intent.EXTRA_TEXT, text)
    context.startActivity(Intent.createChooser(intent, subject))
}

private fun shareActivity(context: Context, a: RuaActivity, agendaUrl: String) {
    val place = listOf(a.venue, a.municipality).filter { it.isNotBlank() }.joinToString(" · ")
    val body = buildString {
        append(a.title).append("\n").append(a.startsAt.take(16).replace("T", " "))
        if (place.isNotBlank()) append("\n").append(place)
        if (a.description.isNotBlank()) append("\n\n").append(a.description)
        if (a.ticketUrl.startsWith("https://")) append("\n\nEntradas: ").append(a.ticketUrl)
        else if (a.sourceUrl.startsWith("https://")) append("\n\nMás información: ").append(a.sourceUrl)
        if (agendaUrl.isNotBlank()) append("\n\nAgenda: ").append(agendaUrl)
    }
    shareText(context, a.title, body)
}

private fun addToCalendar(context: Context, a: RuaActivity) {
    fun millis(value: String): Long? = runCatching { java.time.OffsetDateTime.parse(value).toInstant().toEpochMilli() }.getOrElse {
        runCatching { java.time.LocalDateTime.parse(value).atZone(java.time.ZoneId.systemDefault()).toInstant().toEpochMilli() }.getOrElse {
            runCatching { LocalDate.parse(value.take(10)).atStartOfDay(java.time.ZoneId.systemDefault()).toInstant().toEpochMilli() }.getOrNull()
        }
    }
    val start = millis(a.startsAt) ?: return
    val end = millis(a.endsAt) ?: (start + 2 * 60 * 60 * 1000L)
    val location = listOf(a.venue, a.municipality).filter { it.isNotBlank() }.joinToString(", ")
    val intent = Intent(Intent.ACTION_INSERT).setData(CalendarContract.Events.CONTENT_URI)
        .putExtra(CalendarContract.Events.TITLE, a.title)
        .putExtra(CalendarContract.Events.DESCRIPTION, a.description)
        .putExtra(CalendarContract.Events.EVENT_LOCATION, location)
        .putExtra(CalendarContract.EXTRA_EVENT_BEGIN_TIME, start)
        .putExtra(CalendarContract.EXTRA_EVENT_END_TIME, end)
    runCatching { context.startActivity(intent) }
}
private fun openUrl(context: Context, url: String) {
    runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url))) }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun SettingsDialog(
    current: String, notifications: Boolean, selectedCity: String, selectedCategory: String,
    cities: List<String>, categories: List<String>, onlyInterests: Boolean, backupStatus: String?,
    anchorLabel: String, cityQuery: String, radiusKm: Float, locationStatus: String, interests: Interests,
    hiddenCount: Int, onShowHidden: () -> Unit,
    onDismiss: () -> Unit, onEditInterests: () -> Unit, onExportSettings: () -> Unit,
    onExportFavorites: () -> Unit, onImportSettings: () -> Unit, onAbout: () -> Unit, onCity: (String) -> Unit,
    onCategory: (String) -> Unit, onOnlyInterests: (Boolean) -> Unit,
    onNotifications: (Boolean) -> Unit, onSave: (String) -> Unit,
    onCityQuery: (String) -> Unit, onChooseCity: (String) -> Unit, onCurrentLocation: () -> Unit,
    onRadiusChange: (Float) -> Unit, onRadiusFinished: () -> Unit
) {
    val context = LocalContext.current
    var value by remember(current) { mutableStateOf(current) }
    Dialog(onDismissRequest = onDismiss, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        Surface(
            modifier = Modifier.fillMaxWidth(0.96f).fillMaxHeight(0.90f),
            shape = RoundedCornerShape(22.dp), color = SurfaceDark
        ) {
            Column(Modifier.fillMaxSize().padding(horizontal = 18.dp, vertical = 14.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text("PERSONALIZA RÚA", color = Accent, fontSize = 10.sp, fontWeight = FontWeight.Bold, letterSpacing = 1.5.sp)
                        Text("Ajustes", fontSize = 24.sp, fontWeight = FontWeight.Black)
                    }
                    TextButton(onClick = onDismiss) { Text("CERRAR", color = Muted) }
                }
                HorizontalDivider(color = Color(0xFF393939))
                Column(Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState()).padding(vertical = 12.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
                    SettingsSection("HASTA DÓNDE VOY", "Define el centro geográfico y la distancia máxima de los eventos.") {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text(anchorLabel.ifBlank { "Sin centro definido" }, color = Color.White, fontWeight = FontWeight.SemiBold, modifier = Modifier.weight(1f))
                            TextButton(onClick = onCurrentLocation) { Text("MI UBICACIÓN", color = Accent, fontSize = 12.sp) }
                        }
                        Text(locationStatus, color = Muted, fontSize = 13.sp, lineHeight = 19.sp)
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            OutlinedTextField(value = cityQuery, onValueChange = onCityQuery, modifier = Modifier.weight(1f),
                                label = { Text("Ciudad o municipio") }, singleLine = true)
                            TextButton(onClick = { onChooseCity(cityQuery) }) { Text("IR", color = Accent) }
                        }
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text("Radio máximo", color = Muted, fontSize = 14.sp)
                            Spacer(Modifier.weight(1f))
                            Text("${radiusKm.toInt()} km", color = Color.White, fontWeight = FontWeight.Bold, fontSize = 15.sp)
                        }
                        Slider(value = radiusKm, onValueChange = onRadiusChange, onValueChangeFinished = onRadiusFinished, valueRange = 1f..250f, steps = 48)
                    }
                    SettingsSection("TU AGENDA", "Elige qué agenda consultar. La dirección se guarda solo en este dispositivo.") {
                        OutlinedTextField(
                            value = value, onValueChange = { value = it }, modifier = Modifier.fillMaxWidth(),
                            label = { Text("Dirección HTTPS de la agenda") },
                            placeholder = { Text("https://rua.tudominio.es") }, singleLine = true
                        )
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            TextButton(onClick = { value = DEMO_URL }) {
                                Text("PROBAR AGENDA DE EJEMPLO", color = Accent, fontSize = 11.sp)
                            }
                            Spacer(Modifier.weight(1f))
                            IconButton(
                                onClick = {
                                    val url = value.trim()
                                    if (url.startsWith("https://")) {
                                        shareText(context, "Agenda de Rúa", url)
                                    }
                                },
                                enabled = value.trim().startsWith("https://")
                            ) {
                                Icon(
                                    painter = painterResource(R.drawable.ic_share),
                                    contentDescription = "Compartir dirección de la agenda",
                                    tint = if (value.trim().startsWith("https://")) Accent else Muted
                                )
                            }
                        }
                    }
                    SettingsSection("FILTROS RÁPIDOS", "Limita la lista por municipio o categoría, además del radio geográfico.") {
                        FilterRow("MUNICIPIO DEL EVENTO", listOf("Todas") + cities, selectedCity, onCity)
                        FilterRow("CATEGORÍA", listOf("Todas") + categories, selectedCategory, onCategory)
                    }
                    SettingsSection("TUS INTERESES", "Estilos musicales y artistas o grupos que quieres seguir.") {
                        val selectedLabels = MusicStyles.all.filter { it.id in interests.musicStyles }.map { it.label }
                        if (selectedLabels.isNotEmpty()) FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(5.dp)) {
                            selectedLabels.forEach { label -> Surface(color = Accent.copy(alpha = 0.18f), shape = RoundedCornerShape(50)) {
                                Text(label, color = Color.White, fontSize = 12.sp, modifier = Modifier.padding(horizontal = 10.dp, vertical = 5.dp))
                            } }
                        }
                        Text("${interests.followedArtists.size} artistas y grupos guardados", color = Muted, fontSize = 13.sp)
                        TextButton(onClick = onEditInterests, modifier = Modifier.fillMaxWidth()) {
                            Text("EDITAR ESTILOS Y ARTISTAS", color = Accent)
                        }
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Column(Modifier.weight(1f)) {
                                Text("Mostrar solo mis intereses", fontWeight = FontWeight.SemiBold)
                                Text("Oculta el resto de actividades.", color = Muted, fontSize = 11.sp)
                            }
                            Switch(checked = onlyInterests, onCheckedChange = onOnlyInterests)
                        }
                    }
                    SettingsSection("AVISOS", "Avisos cuando aparecen eventos nuevos en tu lista y cuando cambia su estado.") {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Column(Modifier.weight(1f)) {
                                Text("Avisos activados", fontWeight = FontWeight.SemiBold)
                                Text("Al actualizar manualmente y, en segundo plano, cada 6 horas aproximadamente.", color = Muted, fontSize = 11.sp)
                            }
                            Switch(checked = notifications, onCheckedChange = onNotifications)
                        }
                        Text("Solo avisa de eventos nuevos que cumplen tus filtros y no están ocultos. La primera sincronización es silenciosa para evitar avisos retroactivos. Android puede retrasar los avisos según el ahorro de batería.", color = Muted, fontSize = 11.sp)
                    }
                    SettingsSection("EVENTOS OCULTOS", "Las fichas que descartes desaparecen de la agenda principal, pero se conservan aquí para poder recuperarlas.") {
                        Text("$hiddenCount fichas ocultadas", color = Muted, fontSize = 13.sp)
                        OutlinedButton(onClick = onShowHidden, modifier = Modifier.fillMaxWidth()) {
                            Text("VER FICHAS OCULTADAS", color = Accent)
                        }
                    }
                    SettingsSection("COPIA DE SEGURIDAD", "Guarda tus preferencias completas o mueve tus favoritos por separado.") {
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                            OutlinedButton(onClick = onExportSettings, modifier = Modifier.weight(1f)) { Text("EXPORTAR AJUSTES") }
                            OutlinedButton(onClick = onImportSettings, modifier = Modifier.weight(1f)) { Text("IMPORTAR JSON") }
                        }
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                            OutlinedButton(onClick = onExportFavorites, modifier = Modifier.weight(1f)) { Text("EXPORTAR FAVORITOS") }
                        }
                        if (backupStatus != null) Text(backupStatus, color = if (backupStatus.contains("correctamente", true) || backupStatus.contains("añadieron", true)) Color(0xFF8DD6A8) else Color(0xFFFFB19F), fontSize = 12.sp)
                        Text("Al importar un JSON de favoritos, sus nombres se suman a los actuales sin duplicados ni cambios en el resto de ajustes. Si importas una copia completa, se restauran los ajustes guardados.", color = Muted, fontSize = 11.sp)
                    }
                    SettingsSection("TRANSPARENCIA", "Rúa no rastrea Internet desde el móvil. Solo consulta la agenda que hayas configurado.") {
                        TextButton(onClick = onAbout) { Text("QUÉ BUSCA RÚA Y CÓMO FILTRA  →", color = Accent) }
                    }
                }
                HorizontalDivider(color = Color(0xFF393939))
                Row(Modifier.fillMaxWidth().padding(top = 8.dp, bottom = 16.dp), horizontalArrangement = Arrangement.End) {
                    TextButton(onClick = onDismiss) { Text("CANCELAR", color = Muted) }
                    Button(onClick = { onSave(value) }, colors = ButtonDefaults.buttonColors(containerColor = Accent)) { Text("GUARDAR AGENDA") }
                }
            }
        }
    }
}

@Composable
private fun SettingsSection(title: String, description: String, content: @Composable ColumnScope.() -> Unit) {
    Card(colors = CardDefaults.cardColors(containerColor = Color(0xFF252525)), shape = RoundedCornerShape(16.dp)) {
        Column(Modifier.fillMaxWidth().padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(title, color = Accent, fontSize = 12.sp, fontWeight = FontWeight.Bold, letterSpacing = 1.2.sp)
            Text(description, color = Muted, fontSize = 14.sp, lineHeight = 21.sp)
            content()
        }
    }
}

@Composable
private fun AboutSearchDialog(onDismiss: () -> Unit) {
    AlertDialog(onDismissRequest = onDismiss, title = { Text("Qué busca Rúa") },
        text = { Column(Modifier.verticalScroll(rememberScrollState())) {
            Text("Rúa no rastrea Internet desde el móvil. La agenda conectada recoge actividades de sus fuentes y la app consulta esa agenda.", color = Color.White, fontSize = 13.sp)
            Spacer(Modifier.height(10.dp))
            Text("1. Fuentes: webs, calendarios y plataformas configuradas por quien mantiene la agenda. Si una fuente no publica un evento, Android no puede encontrarlo por su cuenta.", color = Muted, fontSize = 12.sp)
            Spacer(Modifier.height(8.dp))
            Text("2. Temas y artistas: puedes elegir estilos musicales y escribir artistas o grupos favoritos. La app compara los estilos con los metadatos de cada actividad y los artistas con las entidades publicadas; no realiza búsquedas externas.", color = Muted, fontSize = 12.sp)
            Spacer(Modifier.height(8.dp))
            Text("3. Lugar: el radio se calcula en línea recta desde tu ubicación o desde la ciudad elegida, usando las coordenadas que publique la actividad. Los eventos sin coordenadas se mantienen visibles porque no se puede medir su distancia.", color = Muted, fontSize = 12.sp)
            Spacer(Modifier.height(8.dp))
            Text("4. Filtros: municipio y categoría restringen la lista; los estilos musicales y artistas favoritos determinan coincidencias y ordenación. Puedes activar «Mostrar solo mis intereses» para ocultar el resto de actividades.", color = Muted, fontSize = 12.sp)
            Spacer(Modifier.height(8.dp))
            Text("Los artistas favoritos se comparan con los nombres de entidades que publica la agenda. Rúa no busca artistas por su cuenta ni envía esta lista al servidor.", color = Muted, fontSize = 12.sp)
        } }, confirmButton = { TextButton(onClick = onDismiss) { Text("ENTENDIDO", color = Accent) } }, containerColor = SurfaceDark)
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun InterestsDialog(
    interests: Interests,
    onDismiss: () -> Unit,
    onSave: (Interests) -> Unit
) {
    var styles by remember(interests) { mutableStateOf(interests.musicStyles) }
    var artists by remember(interests) { mutableStateOf(interests.followedArtists.toList().sorted()) }
    var artistDraft by remember(interests) { mutableStateOf("") }
    var editingArtist by remember(interests) { mutableStateOf<String?>(null) }
    var artistSearch by remember(interests) { mutableStateOf("") }

    fun saveArtist() {
        val name = artistDraft.trim()
        if (name.isBlank()) return
        val old = editingArtist
        artists = (if (old == null) artists else artists - old)
            .filterNot { it.equals(name, true) }.plus(name).distinctBy { it.lowercase(Locale.ROOT) }.sorted()
        artistDraft = ""
        editingArtist = null
    }

    Dialog(onDismissRequest = onDismiss, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        Surface(
            modifier = Modifier.fillMaxWidth(0.96f).fillMaxHeight(0.94f),
            shape = RoundedCornerShape(22.dp), color = SurfaceDark
        ) {
            Column(Modifier.fillMaxSize().padding(horizontal = 18.dp, vertical = 14.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text("TU PERFIL MUSICAL", color = Accent, fontSize = 10.sp, fontWeight = FontWeight.Bold, letterSpacing = 1.5.sp)
                        Text("Estilos y artistas", fontSize = 22.sp, fontWeight = FontWeight.Black)
                    }
                    TextButton(onClick = onDismiss) { Text("CERRAR", color = Muted) }
                }
                Text("Tus preferencias se guardan en este dispositivo. No se envían a la agenda ni a ningún catálogo externo.", color = Muted, fontSize = 12.sp)
                HorizontalDivider(color = Color(0xFF393939))
                Column(Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState()).padding(vertical = 12.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
                    SettingsSection("ESTILOS MUSICALES", "Combina todas las etiquetas que quieras. Rúa buscará coincidencias en los datos publicados de cada actividad.") {
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            MusicStyles.all.forEach { style ->
                                FilterChip(
                                    selected = style.id in styles,
                                    onClick = { styles = if (style.id in styles) styles - style.id else styles + style.id },
                                    label = { Text(style.label, fontSize = 13.sp, lineHeight = 18.sp) },
                                    colors = FilterChipDefaults.filterChipColors(
                                        selectedContainerColor = Accent.copy(alpha = 0.22f),
                                        selectedLabelColor = Color.White
                                    )
                                )
                            }
                        }
                        Text("${styles.size} estilos seleccionados", color = Muted, fontSize = 11.sp)
                    }
                    SettingsSection("MIS ARTISTAS Y GRUPOS", "Añade cualquier nombre, conocido o local. No comprobamos ni limitamos el catálogo: tú controlas tu directorio.") {
                        OutlinedTextField(
                            value = artistDraft, onValueChange = { artistDraft = it },
                            modifier = Modifier.fillMaxWidth(), singleLine = true,
                            label = { Text(if (editingArtist == null) "Añadir artista o grupo" else "Editar nombre") },
                            placeholder = { Text("Nombre del artista…") }
                        )
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
                            if (editingArtist != null) TextButton(onClick = { editingArtist = null; artistDraft = "" }) { Text("CANCELAR", color = Muted) }
                            Button(onClick = { saveArtist() }, enabled = artistDraft.isNotBlank(), colors = ButtonDefaults.buttonColors(containerColor = Accent)) {
                                Text(if (editingArtist == null) "AÑADIR" else "GUARDAR CAMBIOS")
                            }
                        }
                        OutlinedTextField(
                            value = artistSearch, onValueChange = { artistSearch = it },
                            modifier = Modifier.fillMaxWidth(), singleLine = true,
                            label = { Text("Buscar en mis artistas") }
                        )
                        val shownArtists = artists.filter { it.contains(artistSearch, true) }
                        if (artists.isEmpty()) Text("Tu directorio está vacío. Añade el primer artista o grupo.", color = Muted, fontSize = 12.sp)
                        shownArtists.forEach { artist ->
                            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                                Text("★", color = Accent)
                                Text(artist, modifier = Modifier.weight(1f).padding(start = 10.dp), fontSize = 14.sp)
                                TextButton(onClick = { editingArtist = artist; artistDraft = artist }) { Text("EDITAR", color = Accent, fontSize = 10.sp) }
                                TextButton(onClick = { artists = artists - artist; if (editingArtist == artist) { editingArtist = null; artistDraft = "" } }) {
                                    Text("QUITAR", color = Muted, fontSize = 10.sp)
                                }
                            }
                        }
                        Text("${artists.size} artistas y grupos guardados", color = Muted, fontSize = 11.sp)
                    }
                    Text("Los estilos se detectan a partir del título, descripción y etiquetas que publica la agenda. Si una actividad no incluye información musical suficiente, puede no coincidir. Los favoritos se comparan con los nombres de artistas publicados por la agenda.", color = Muted, fontSize = 11.sp)
                    Text("El radio y el centro geográfico determinan la distancia. No necesitas mantener una segunda lista de ayuntamientos favoritos.", color = Muted, fontSize = 11.sp)
                }
                HorizontalDivider(color = Color(0xFF393939))
                Row(Modifier.fillMaxWidth().padding(top = 8.dp, bottom = 16.dp), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                    TextButton(onClick = { styles = emptySet(); artists = emptyList(); editingArtist = null; artistDraft = "" }) { Text("LIMPIAR TODO", color = Muted) }
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        TextButton(onClick = onDismiss) { Text("CANCELAR", color = Muted) }
                        Button(onClick = { onSave(Interests(followedArtists = artists.toSet(), musicStyles = styles)) }, colors = ButtonDefaults.buttonColors(containerColor = Accent)) { Text("GUARDAR") }
                    }
                }
            }
        }
    }
}

@Composable
private fun CheckRow(label: String, checked: Boolean, onChange: (Boolean) -> Unit) {
    Row(Modifier.fillMaxWidth().clickable { onChange(!checked) }, verticalAlignment = Alignment.CenterVertically) {
        Checkbox(checked = checked, onCheckedChange = onChange)
        Text(label, fontSize = 14.sp)
    }
}


/** Lee copias seleccionadas por el usuario con un límite antes de reservar memoria sin control. */
private fun readSettingsBackup(context: Context, uri: Uri): String {
    val input = context.contentResolver.openInputStream(uri)
        ?: error("No se pudo leer el archivo seleccionado.")
    return input.bufferedReader(Charsets.UTF_8).use { reader ->
        val output = StringBuilder()
        val buffer = CharArray(8192)
        while (true) {
            val count = reader.read(buffer)
            if (count < 0) break
            require(output.length + count <= 1_000_000) {
                "El archivo de ajustes supera el tamaño máximo de 1 MB."
            }
            output.append(buffer, 0, count)
        }
        output.toString()
    }
}
