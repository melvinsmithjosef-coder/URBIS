
package in.atlas.safety

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.google.android.gms.maps.model.CameraPosition
import com.google.android.gms.maps.model.LatLng
import com.google.maps.android.compose.GoogleMap
import com.google.maps.android.compose.MapProperties
import com.google.maps.android.compose.MapType
import com.google.maps.android.compose.Polygon
import com.google.maps.android.compose.rememberCameraPositionState
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

private val Navy = Color(0xFF0B1724)
private val Panel = Color(0xFF14283A)
private val Teal = Color(0xFF36B5B0)
private val GreyFill = Color(0x553B82A0)
private val GreyStroke = Color(0xFF8CA7B8)

private const val API_BASE = BuildConfig.API_BASE_URL

private data class TrafficBoundaryShape(
    val name: String,
    val points: List<LatLng>
)

private data class WardPolygon(
    val outerRing: List<LatLng>,
    val holes: List<List<LatLng>>
)

private data class WardShape(
    val code: String,
    val name: String,
    val corporation: String,
    val polygons: List<WardPolygon>
)

private data class BoundaryResult(
    val wards: List<WardShape>,
    val message: String,
    val metadataAvailable: Boolean
)

private data class TrafficStationObservation(
    val station: String,
    val year: Int,
    val totalCrashes: Int,
    val fatalCrashes: Int
)

private data class CongestionObservation(
    val periodStart: String,
    val periodEnd: String,
    val observedAt: String,
    val lengthKm: Double
)

private data class CatalogueSource(
    val title: String,
    val publisher: String,
    val period: String,
    val geography: String,
    val evidenceStatus: String,
    val dataStatus: String,
    val limitations: String
)

private data class CrimeYear(
    val year: Int,
    val reportedCrimes: Int,
    val ipcCrimes: Int?,
    val bnsCrimes: Int?,
    val crimeRate: Double?,
    val chargesheetingRate: Double?
)

private data class RoadSafetyYear(
    val year: Int,
    val totalCrashes: Int,
    val fatalCrashes: Int,
    val nonFatalCrashes: Int,
    val killed: Int,
    val injured: Int
)

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        setContent {
            MaterialTheme(
                colorScheme = darkColorScheme(
                    primary = Teal,
                    background = Navy,
                    surface = Panel
                )
            ) {
                AtlasHome()
            }
        }
    }
}

@Composable
fun AtlasHome() {
    var satellite by remember { mutableStateOf(true) }
    var layerStatuses by remember {
        mutableStateOf<Map<String, Boolean>>(emptyMap())
    }

    var selectedWard by remember {
        mutableStateOf<WardShape?>(null)
    }

    var expanded by remember { mutableStateOf(false) }
    var refreshKey by remember { mutableIntStateOf(0) }

    var showAnalytics by remember { mutableStateOf(false) }
    var showCrime by remember { mutableStateOf(false) }
    var crimeRows by remember { mutableStateOf<List<CrimeYear>>(emptyList()) }
    var crimeMessage by remember {
        mutableStateOf("Published crime statistics have not been loaded.")
    }

    var showStations by remember { mutableStateOf(false) }
    var showDataAudit by remember { mutableStateOf(false) }
    var showCongestion by remember { mutableStateOf(false) }

    var showTrafficJurisdictions by remember {
        mutableStateOf(false)
    }

    var trafficJurisdictionShapes by remember {
        mutableStateOf<List<TrafficBoundaryShape>>(emptyList())
    }

    var trafficJurisdictionMessage by remember {
        mutableStateOf("2022 traffic-police boundary file has not been retrieved and validated.")
    }

    var congestionRows by remember {
        mutableStateOf<List<CongestionObservation>>(emptyList())
    }

    var congestionMessage by remember {
        mutableStateOf("No verified congestion observations loaded.")
    }

    var catalogueSources by remember {
        mutableStateOf<List<CatalogueSource>>(emptyList())
    }

    var catalogueMessage by remember {
        mutableStateOf("Source catalogue has not been loaded.")
    }

    var stationRows by remember {
        mutableStateOf<List<TrafficStationObservation>>(emptyList())
    }

    var stationMessage by remember {
        mutableStateOf("Station-wise dataset has not been validated or loaded.")
    }

    var roadSafetyYears by remember {
        mutableStateOf<List<RoadSafetyYear>>(emptyList())
    }

    var analyticsMessage by remember {
        mutableStateOf("Open City analytics to load the published annual series.")
    }

    var result by remember {
        mutableStateOf(
            BoundaryResult(
                emptyList(),
                "Connecting to the atlas API…",
                false
            )
        )
    }

    LaunchedEffect(refreshKey) {
        result = loadWardBoundaries()
        layerStatuses = loadLayerStatuses()
    }

    LaunchedEffect(showStations, refreshKey) {
        if (showStations) {
            val loaded = loadTrafficStations()
            stationRows = loaded.first
            stationMessage = loaded.second
        }
    }

    LaunchedEffect(showTrafficJurisdictions, refreshKey) {
        if (showTrafficJurisdictions) {
            val loaded = loadTrafficJurisdictionBoundaries()
            trafficJurisdictionShapes = loaded.first
            trafficJurisdictionMessage = loaded.second
        }
    }

    LaunchedEffect(showCongestion, refreshKey) {
        if (showCongestion) {
            val loaded = loadHourlyCongestion()
            congestionRows = loaded.first
            congestionMessage = loaded.second
        }
    }

    LaunchedEffect(showDataAudit, refreshKey) {
        if (showDataAudit) {
            val loaded = loadDataCatalogue()
            catalogueSources = loaded.first
            catalogueMessage = loaded.second
        }
    }

    LaunchedEffect(showAnalytics, refreshKey) {
        if (showAnalytics) {
            val loaded = loadCitywideRoadSafety()
            roadSafetyYears = loaded.first
            analyticsMessage = loaded.second
        }
    }

    LaunchedEffect(showCrime, refreshKey) {
        if (showCrime) {
            val loaded = loadCitywideCrime()
            crimeRows = loaded.first
            crimeMessage = loaded.second
        }
    }

    val camera = rememberCameraPositionState {
        position = CameraPosition.fromLatLngZoom(
            LatLng(12.9716, 77.5946),
            10.5f
        )
    }

    Box(
        Modifier
            .fillMaxSize()
            .background(Navy)
    ) {
        GoogleMap(
            modifier = Modifier.fillMaxSize(),
            cameraPositionState = camera,
            properties = MapProperties(
                mapType = if (satellite) MapType.HYBRID else MapType.NORMAL
            )
        ) {
            if (showTrafficJurisdictions) {
                trafficJurisdictionShapes.forEach { boundary ->
                    Polygon(
                        points = boundary.points,
                        fillColor = Color.Transparent,
                        strokeColor = Color(0xFFFFC16B),
                        strokeWidth = 2.2f,
                        clickable = false
                    )
                }
            }

            result.wards.forEach { ward ->
                val isSelected = selectedWard?.code == ward.code

                ward.polygons.forEach { polygon ->
                    Polygon(
                        points = polygon.outerRing,
                        holes = polygon.holes,
                        fillColor = GreyFill,
                        strokeColor = if (isSelected) Teal else GreyStroke,
                        strokeWidth = if (isSelected) 3.5f else 1.2f,
                        clickable = true,
                        onClick = {
                            selectedWard = ward
                        }
                    )
                }
            }
        }

        Column(
            Modifier
                .align(Alignment.TopStart)
                .padding(14.dp)
                .fillMaxWidth()
        ) {
            Card(
                colors = CardDefaults.cardColors(
                    containerColor = Panel.copy(alpha = .97f)
                ),
                shape = RoundedCornerShape(18.dp)
            ) {
                Column(Modifier.padding(15.dp)) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        Image(
                            painter = painterResource(id = R.drawable.urbis_logo),
                            contentDescription = "URBIS logo",
                            modifier = Modifier.size(68.dp),
                            contentScale = ContentScale.Fit
                        )

                        Column {
                            Text(
                                "BENGALURU · PUBLIC DATA ATLAS",
                                color = Teal,
                                fontSize = 9.sp
                            )
                        }
                    }

                    Spacer(Modifier.height(10.dp))

                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        FilterChip(
                            selected = satellite,
                            onClick = { satellite = true },
                            label = { Text("Satellite") }
                        )

                        FilterChip(
                            selected = !satellite,
                            onClick = { satellite = false },
                            label = { Text("Street") }
                        )

                        Spacer(Modifier.weight(1f))

                        TextButton(onClick = { refreshKey++ }) {
                            Text("Refresh", color = Teal)
                        }
                    }

                    Row(verticalAlignment = Alignment.CenterVertically) {
                        OutlinedButton(onClick = { expanded = true }) {
                            Text("Data layers")
                        }

                        DropdownMenu(
                            expanded = expanded,
                            onDismissRequest = { expanded = false }
                        ) {
                            val items = listOf(
                                "womens_safety" to "Women's safety",
                                "general_crime" to "General crime",
                                "road_safety" to "Road safety",
                                "infrastructure" to "Infrastructure"
                            )

                            items.forEach { (id, label) ->
                                val hasObservations = layerStatuses[id] == true

                                DropdownMenuItem(
                                    text = {
                                        Text(
                                            "$label · ${
                                                if (hasObservations) {
                                                    "aggregate data only"
                                                } else {
                                                    "no verified data"
                                                }
                                            }"
                                        )
                                    },
                                    enabled = false,
                                    onClick = {}
                                )
                            }
                        }
                    }

                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        TextButton(onClick = { showAnalytics = true }) {
                            Text("Road safety", color = Teal)
                        }

                        TextButton(onClick = { showCrime = true }) {
                            Text("Crime statistics", color = Teal)
                        }

                        TextButton(onClick = { showStations = true }) {
                            Text("Traffic stations", color = Teal)
                        }
                    }

                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        TextButton(
                            onClick = {
                                showTrafficJurisdictions = !showTrafficJurisdictions
                            }
                        ) {
                            Text(
                                if (showTrafficJurisdictions) {
                                    "Hide police boundaries"
                                } else {
                                    "Police boundaries"
                                },
                                color = Teal
                            )
                        }

                        TextButton(onClick = { showCongestion = true }) {
                            Text("Congestion", color = Teal)
                        }

                        TextButton(onClick = { showDataAudit = true }) {
                            Text("Data audit", color = Teal)
                        }
                    }

                    Spacer(Modifier.height(8.dp))

                    Text(
                        if (layerStatuses.isEmpty()) {
                            "Checking analytical data coverage…"
                        } else {
                            "Analytical map overlays are not published until scoring and geography are validated."
                        },
                        color = Color.LightGray,
                        fontSize = 10.sp
                    )

                    if (showTrafficJurisdictions) {
                        Text(
                            if (trafficJurisdictionShapes.isNotEmpty()) {
                                "${trafficJurisdictionShapes.size} jurisdiction polygon parts · source vintage 2022"
                            } else {
                                trafficJurisdictionMessage
                            },
                            color = Color(0xFFFFD18A),
                            fontSize = 10.sp
                        )
                    }

                    Text(
                        if (result.wards.isNotEmpty()) {
                            "${result.wards.size} ward boundaries loaded · safety indicators unavailable"
                        } else {
                            result.message
                        },
                        color = if (result.wards.isNotEmpty()) {
                            Color(0xFFB8D5DF)
                        } else {
                            Color(0xFFFFD18A)
                        },
                        fontSize = 11.sp
                    )
                }
            }
        }

        Card(
            Modifier
                .align(Alignment.BottomCenter)
                .fillMaxWidth()
                .padding(14.dp),
            colors = CardDefaults.cardColors(
                containerColor = Panel.copy(alpha = .98f)
            ),
            shape = RoundedCornerShape(18.dp)
        ) {
            Column(Modifier.padding(15.dp)) {
                val ward = selectedWard

                if (ward != null) {
                    Text(
                        ward.name,
                        color = Color.White,
                        fontWeight = FontWeight.SemiBold,
                        fontSize = 16.sp
                    )

                    Text(
                        "Ward code: ${ward.code}",
                        color = Color.LightGray,
                        fontSize = 11.sp
                    )

                    Text(
                        "Corporation: ${ward.corporation}",
                        color = Color.LightGray,
                        fontSize = 11.sp
                    )

                    Text(
                        "Classification: GREY · Insufficient verified area-level safety data",
                        color = Teal,
                        fontSize = 12.sp
                    )

                    TextButton(onClick = { selectedWard = null }) {
                        Text("Clear selection", color = Teal)
                    }
                } else {
                    Text(
                        "DATA COVERAGE",
                        color = Teal,
                        style = MaterialTheme.typography.labelLarge
                    )

                    Text(
                        "GREY  •  Insufficient verified ward-level safety data",
                        color = Color.White,
                        fontSize = 13.sp
                    )

                    Text(
                        "Tap a ward polygon to inspect its boundary. Grey does not mean safe or unsafe.",
                        color = Color.LightGray,
                        fontSize = 11.sp
                    )
                }
            }
        }

        if (showStations) {
            TrafficStationsPanel(
                modifier = Modifier.align(Alignment.Center),
                rows = stationRows,
                message = stationMessage,
                onClose = { showStations = false }
            )
        }

        if (showCongestion) {
            CongestionPanel(
                modifier = Modifier.align(Alignment.Center),
                rows = congestionRows,
                message = congestionMessage,
                onClose = { showCongestion = false }
            )
        }

        if (showDataAudit) {
            DataAuditPanel(
                modifier = Modifier.align(Alignment.Center),
                sources = catalogueSources,
                message = catalogueMessage,
                onClose = { showDataAudit = false }
            )
        }

        if (showAnalytics) {
            CityAnalyticsPanel(
                modifier = Modifier.align(Alignment.Center),
                years = roadSafetyYears,
                message = analyticsMessage,
                onClose = { showAnalytics = false }
            )
        }

        if (showCrime) {
            CrimeStatisticsPanel(
                modifier = Modifier.align(Alignment.Center),
                rows = crimeRows,
                message = crimeMessage,
                onClose = { showCrime = false }
            )
        }
    }
}

@Composable
private fun CongestionPanel(
    modifier: Modifier,
    rows: List<CongestionObservation>,
    message: String,
    onClose: () -> Unit
) {
    Card(
        modifier = modifier.fillMaxWidth().padding(horizontal = 18.dp),
        colors = CardDefaults.cardColors(
            containerColor = Panel.copy(alpha = .99f)
        ),
        shape = RoundedCornerShape(20.dp)
    ) {
        Column(
            Modifier.padding(18.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    "CITYWIDE CONGESTION",
                    color = Teal,
                    fontWeight = FontWeight.Bold,
                    fontSize = 14.sp
                )

                Spacer(Modifier.weight(1f))

                TextButton(onClick = onClose) {
                    Text("Close", color = Teal)
                }
            }

            Text(
                "Bengaluru Traffic Police · congestion length (km)",
                color = Color.LightGray,
                fontSize = 10.sp
            )

            if (rows.isEmpty()) {
                Text(message, color = Color.White, fontSize = 12.sp)
            } else {
                rows.forEach { item ->
                    HorizontalDivider(color = GreyStroke.copy(alpha = .45f))

                    Text(
                        "${item.lengthKm} km",
                        color = Color.White,
                        fontWeight = FontWeight.SemiBold,
                        fontSize = 16.sp
                    )

                    Text(
                        "Period: ${item.periodStart} – ${item.periodEnd}",
                        color = Color.LightGray,
                        fontSize = 10.sp
                    )

                    Text(
                        "Observed: ${item.observedAt}",
                        color = Color.LightGray,
                        fontSize = 10.sp
                    )
                }
            }

            Text(
                "CITYWIDE ONLY · Not a live feed, route recommendation, ward estimate, road-segment map or safety score. No unverified values are displayed.",
                color = Color(0xFFFFD18A),
                fontSize = 10.sp
            )
        }
    }
}

@Composable
private fun DataAuditPanel(
    modifier: Modifier,
    sources: List<CatalogueSource>,
    message: String,
    onClose: () -> Unit
) {
    Card(
        modifier = modifier.fillMaxWidth().padding(horizontal = 18.dp),
        colors = CardDefaults.cardColors(
            containerColor = Panel.copy(alpha = .99f)
        ),
        shape = RoundedCornerShape(20.dp)
    ) {
        Column(
            Modifier.padding(18.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    "DATA PROVENANCE AUDIT",
                    color = Teal,
                    fontWeight = FontWeight.Bold,
                    fontSize = 14.sp
                )

                Spacer(Modifier.weight(1f))

                TextButton(onClick = onClose) {
                    Text("Close", color = Teal)
                }
            }

            if (sources.isEmpty()) {
                Text(message, color = Color.White, fontSize = 12.sp)
            } else {
                sources.forEach { item ->
                    HorizontalDivider(color = GreyStroke.copy(alpha = .45f))

                    Text(
                        item.title,
                        color = Color.White,
                        fontWeight = FontWeight.SemiBold,
                        fontSize = 12.sp
                    )

                    Text(
                        "${item.publisher} · ${item.period}",
                        color = Color.LightGray,
                        fontSize = 10.sp
                    )

                    Text(
                        "${item.dataStatus} / ${item.evidenceStatus}",
                        color = Teal,
                        fontSize = 10.sp
                    )

                    Text(
                        "Geography: ${item.geography}",
                        color = Color.LightGray,
                        fontSize = 10.sp
                    )

                    if (item.limitations.isNotBlank()) {
                        Text(
                            item.limitations,
                            color = Color(0xFFFFD18A),
                            fontSize = 9.sp
                        )
                    }
                }
            }

            Text(
                "SOURCE STATUS IS NOT A PLACE-SAFETY RATING. No ward safety classifications are published.",
                color = Color(0xFFFFD18A),
                fontSize = 10.sp
            )
        }
    }
}

@Composable
private fun TrafficStationsPanel(
    modifier: Modifier,
    rows: List<TrafficStationObservation>,
    message: String,
    onClose: () -> Unit
) {
    Card(
        modifier = modifier.fillMaxWidth().padding(horizontal = 18.dp),
        colors = CardDefaults.cardColors(
            containerColor = Panel.copy(alpha = .99f)
        ),
        shape = RoundedCornerShape(20.dp)
    ) {
        Column(
            Modifier.padding(18.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    "TRAFFIC-STATION DATA",
                    color = Teal,
                    fontWeight = FontWeight.Bold,
                    fontSize = 14.sp
                )

                Spacer(Modifier.weight(1f))

                TextButton(onClick = onClose) {
                    Text("Close", color = Teal)
                }
            }

            if (rows.isEmpty()) {
                Text(message, color = Color.White, fontSize = 12.sp)
            } else {
                rows.forEach { item ->
                    HorizontalDivider(color = GreyStroke.copy(alpha = .45f))

                    Text(
                        item.station,
                        color = Color.White,
                        fontWeight = FontWeight.SemiBold,
                        fontSize = 13.sp
                    )

                    Text(
                        "${item.year} · Total ${item.totalCrashes} · Fatal ${item.fatalCrashes}",
                        color = Color.LightGray,
                        fontSize = 11.sp
                    )
                }
            }

            Text(
                "STATION LABELS ONLY · No ward/neighbourhood assignment, jurisdiction boundary, fatalities, or safety score is inferred.",
                color = Color(0xFFFFD18A),
                fontSize = 10.sp
            )
        }
    }
}

@Composable
private fun CityAnalyticsPanel(
    modifier: Modifier,
    years: List<RoadSafetyYear>,
    message: String,
    onClose: () -> Unit
) {
    Card(
        modifier = modifier.fillMaxWidth().padding(horizontal = 18.dp),
        colors = CardDefaults.cardColors(
            containerColor = Panel.copy(alpha = .99f)
        ),
        shape = RoundedCornerShape(20.dp)
    ) {
        Column(
            Modifier.padding(18.dp),
            verticalArrangement = Arrangement.spacedBy(9.dp)
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    "CITYWIDE ROAD SAFETY",
                    color = Teal,
                    fontWeight = FontWeight.Bold,
                    fontSize = 14.sp
                )

                Spacer(Modifier.weight(1f))

                TextButton(onClick = onClose) {
                    Text("Close", color = Teal)
                }
            }

            Text(
                "Bengaluru Traffic Police · annual press-note series",
                color = Color.LightGray,
                fontSize = 10.sp
            )

            if (years.isEmpty()) {
                Text(message, color = Color.White, fontSize = 12.sp)
            } else {
                years.forEach { item ->
                    HorizontalDivider(color = GreyStroke.copy(alpha = .45f))

                    Text(
                        item.year.toString(),
                        color = Color.White,
                        fontWeight = FontWeight.SemiBold,
                        fontSize = 16.sp
                    )

                    Text(
                        "Total crashes  ${item.totalCrashes}    Fatal  ${item.fatalCrashes}",
                        color = Color.White,
                        fontSize = 12.sp
                    )

                    Text(
                        "Non-fatal  ${item.nonFatalCrashes}    Killed  ${item.killed}    Injured  ${item.injured}",
                        color = Color.LightGray,
                        fontSize = 11.sp
                    )
                }

                Text(
                    "CITYWIDE ONLY · Not ward-level or neighbourhood estimates. Figures are reported counts, not exposure-adjusted risk rates.",
                    color = Color(0xFFFFD18A),
                    fontSize = 10.sp
                )
            }

            Text(message, color = Color.LightGray, fontSize = 9.sp)
        }
    }
}

@Composable
private fun CrimeStatisticsPanel(
    modifier: Modifier,
    rows: List<CrimeYear>,
    message: String,
    onClose: () -> Unit
) {
    Card(
        modifier = modifier.fillMaxWidth().padding(horizontal = 18.dp),
        colors = CardDefaults.cardColors(
            containerColor = Panel.copy(alpha = .99f)
        ),
        shape = RoundedCornerShape(20.dp)
    ) {
        Column(
            Modifier.padding(18.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    "CITYWIDE CRIME STATISTICS",
                    color = Teal,
                    fontWeight = FontWeight.Bold,
                    fontSize = 14.sp
                )

                Spacer(Modifier.weight(1f))

                TextButton(onClick = onClose) {
                    Text("Close", color = Teal)
                }
            }

            if (rows.isEmpty()) {
                Text(message, color = Color.White, fontSize = 12.sp)
            } else {
                rows.forEach { item ->
                    HorizontalDivider(color = GreyStroke.copy(alpha = .45f))

                    Text(
                        item.year.toString(),
                        color = Color.White,
                        fontWeight = FontWeight.SemiBold,
                        fontSize = 16.sp
                    )

                    Text(
                        "Reported crimes: ${item.reportedCrimes}",
                        color = Color.White,
                        fontSize = 12.sp
                    )

                    item.ipcCrimes?.let {
                        Text("IPC: $it", color = Color.LightGray, fontSize = 11.sp)
                    }

                    item.bnsCrimes?.let {
                        Text("BNS: $it", color = Color.LightGray, fontSize = 11.sp)
                    }

                    item.crimeRate?.let {
                        Text("Reported crime rate: $it", color = Color.LightGray, fontSize = 11.sp)
                    }

                    item.chargesheetingRate?.let {
                        Text("Chargesheeting rate: $it", color = Color.LightGray, fontSize = 11.sp)
                    }
                }
            }

            Text(
                "CITYWIDE REPORTED STATISTICS ONLY · These figures are not ward-level crime estimates or personal risk predictions.",
                color = Color(0xFFFFD18A),
                fontSize = 10.sp
            )
        }
    }
}

private suspend fun loadHourlyCongestion(): Pair<List<CongestionObservation>, String> =
    withContext(Dispatchers.IO) {
        var connection: HttpURLConnection? = null

        try {
            connection = (URL("$API_BASE/v1/traffic/congestion/hourly")
                .openConnection() as HttpURLConnection).apply {
                connectTimeout = 6000
                readTimeout = 9000
                requestMethod = "GET"
            }

            if (connection.responseCode !in 200..299) {
                return@withContext Pair(
                    emptyList(),
                    "Congestion API returned HTTP ${connection.responseCode}."
                )
            }

            val root = JSONObject(
                connection.inputStream.bufferedReader().use { it.readText() }
            )

            val observations = root.optJSONArray("observations")
                ?: return@withContext Pair(
                    emptyList(),
                    root.optString("message", "No observations returned.")
                )

            val parsed = mutableListOf<CongestionObservation>()

            for (i in 0 until observations.length()) {
                val item = observations.optJSONObject(i) ?: continue

                parsed.add(
                    CongestionObservation(
                        item.optString("period_start_utc"),
                        item.optString("period_end_utc"),
                        item.optString("observed_at_utc"),
                        item.optDouble("congestion_length_km")
                    )
                )
            }

            Pair(
                parsed,
                root.optString("message", "Verified citywide observations.")
            )
        } catch (_: Exception) {
            Pair(emptyList(), "Cannot reach the congestion analytics API.")
        } finally {
            connection?.disconnect()
        }
    }

private suspend fun loadDataCatalogue(): Pair<List<CatalogueSource>, String> =
    withContext(Dispatchers.IO) {
        var connection: HttpURLConnection? = null

        try {
            connection = (URL("$API_BASE/v1/data-catalogue")
                .openConnection() as HttpURLConnection).apply {
                connectTimeout = 6000
                readTimeout = 9000
                requestMethod = "GET"
            }

            if (connection.responseCode !in 200..299) {
                return@withContext Pair(
                    emptyList(),
                    "Data catalogue API returned HTTP ${connection.responseCode}."
                )
            }

            val root = JSONObject(
                connection.inputStream.bufferedReader().use { it.readText() }
            )

            val rows = root.optJSONArray("sources")
                ?: return@withContext Pair(
                    emptyList(),
                    root.optString("notice", "No catalogue records returned.")
                )

            val parsed = mutableListOf<CatalogueSource>()

            for (i in 0 until rows.length()) {
                val item = rows.optJSONObject(i) ?: continue
                val limits = item.optJSONArray("limitations")

                val limitationText = if (limits == null) {
                    ""
                } else {
                    (0 until limits.length()).joinToString("; ") {
                        limits.optString(it)
                    }
                }

                parsed.add(
                    CatalogueSource(
                        item.optString("title"),
                        item.optString("publisher"),
                        item.optString("period"),
                        item.optString("geography_resolution"),
                        item.optString("evidence_status"),
                        item.optString("data_status"),
                        limitationText
                    )
                )
            }

            Pair(
                parsed,
                root.optString("notice", "Source evidence and ingestion status.")
            )
        } catch (_: Exception) {
            Pair(emptyList(), "Cannot reach the data catalogue API.")
        } finally {
            connection?.disconnect()
        }
    }

private suspend fun loadTrafficStations(): Pair<List<TrafficStationObservation>, String> =
    withContext(Dispatchers.IO) {
        var connection: HttpURLConnection? = null

        try {
            connection = (URL("$API_BASE/v1/analytics/traffic-stations?year=2025")
                .openConnection() as HttpURLConnection).apply {
                connectTimeout = 6000
                readTimeout = 9000
                requestMethod = "GET"
            }

            if (connection.responseCode !in 200..299) {
                return@withContext Pair(
                    emptyList(),
                    "Traffic-station API returned HTTP ${connection.responseCode}."
                )
            }

            val root = JSONObject(
                connection.inputStream.bufferedReader().use { it.readText() }
            )

            val observations = root.optJSONArray("observations")
                ?: return@withContext Pair(
                    emptyList(),
                    root.optString("message", "No station observations returned.")
                )

            val parsed = mutableListOf<TrafficStationObservation>()

            for (i in 0 until observations.length()) {
                val item = observations.optJSONObject(i) ?: continue

                parsed.add(
                    TrafficStationObservation(
                        item.optString("station"),
                        item.optInt("year"),
                        item.optInt("total_crashes"),
                        item.optInt("fatal_crashes")
                    )
                )
            }

            Pair(parsed, root.optString("message", "Station-level reported counts."))
        } catch (_: Exception) {
            Pair(emptyList(), "Cannot reach the traffic-station analytics API.")
        } finally {
            connection?.disconnect()
        }
    }

private suspend fun loadLayerStatuses(): Map<String, Boolean> =
    withContext(Dispatchers.IO) {
        var connection: HttpURLConnection? = null

        try {
            connection = (URL("$API_BASE/v1/layers")
                .openConnection() as HttpURLConnection).apply {
                connectTimeout = 5000
                readTimeout = 8000
                requestMethod = "GET"
            }

            if (connection.responseCode !in 200..299) {
                return@withContext emptyMap()
            }

            val root = JSONObject(
                connection.inputStream.bufferedReader().use { it.readText() }
            )

            val items = root.optJSONArray("layers")
                ?: return@withContext emptyMap()

            buildMap {
                for (i in 0 until items.length()) {
                    val item = items.optJSONObject(i) ?: continue
                    put(
                        item.optString("id"),
                        item.optBoolean("available", false)
                    )
                }
            }
        } catch (_: Exception) {
            emptyMap()
        } finally {
            connection?.disconnect()
        }
    }

private suspend fun loadCitywideRoadSafety(): Pair<List<RoadSafetyYear>, String> =
    withContext(Dispatchers.IO) {
        var connection: HttpURLConnection? = null

        try {
            connection = (URL("$API_BASE/v1/analytics/citywide/road-safety")
                .openConnection() as HttpURLConnection).apply {
                connectTimeout = 6000
                readTimeout = 9000
                requestMethod = "GET"
            }

            if (connection.responseCode !in 200..299) {
                return@withContext Pair(
                    emptyList(),
                    "Analytics API returned HTTP ${connection.responseCode}."
                )
            }

            val root = JSONObject(
                connection.inputStream.bufferedReader().use { it.readText() }
            )

            if (!root.optBoolean("available", false)) {
                return@withContext Pair(
                    emptyList(),
                    root.optString("notice", "Citywide series is not loaded.")
                )
            }

            val years = root.optJSONArray("years")
                ?: return@withContext Pair(
                    emptyList(),
                    "No annual values were returned."
                )

            val parsed = mutableListOf<RoadSafetyYear>()

            for (i in 0 until years.length()) {
                val item = years.optJSONObject(i) ?: continue
                val metrics = item.optJSONObject("metrics") ?: continue

                fun metric(code: String): Int {
                    return metrics.optJSONObject(code)
                        ?.optDouble("value", 0.0)
                        ?.toInt() ?: 0
                }

                parsed.add(
                    RoadSafetyYear(
                        item.optInt("year"),
                        metric("total_crashes"),
                        metric("fatal_crashes"),
                        metric("non_fatal_crashes"),
                        metric("killed"),
                        metric("injured")
                    )
                )
            }

            Pair(
                parsed,
                root.optString("notice", "Citywide reported figures only.")
            )
        } catch (_: Exception) {
            Pair(
                emptyList(),
                "Cannot reach the analytics API. Check backend address and network."
            )
        } finally {
            connection?.disconnect()
        }
    }

private suspend fun loadCitywideCrime(): Pair<List<CrimeYear>, String> =
    withContext(Dispatchers.IO) {
        var connection: HttpURLConnection? = null

        try {
            connection = (URL("$API_BASE/v1/analytics/citywide/crime")
                .openConnection() as HttpURLConnection).apply {
                connectTimeout = 6000
                readTimeout = 9000
                requestMethod = "GET"
            }

            if (connection.responseCode !in 200..299) {
                return@withContext Pair(
                    emptyList(),
                    "Crime statistics API returned HTTP ${connection.responseCode}."
                )
            }

            val root = JSONObject(
                connection.inputStream.bufferedReader().use { it.readText() }
            )

            if (!root.optBoolean("available", false)) {
                return@withContext Pair(
                    emptyList(),
                    root.optString("notice", "Published crime statistics are unavailable.")
                )
            }

            val years = root.optJSONArray("years")
                ?: return@withContext Pair(
                    emptyList(),
                    root.optString("notice", "No annual crime statistics returned.")
                )

            val parsed = mutableListOf<CrimeYear>()

            for (i in 0 until years.length()) {
                val item = years.optJSONObject(i) ?: continue
                val metrics = item.optJSONObject("metrics")

                fun metricValue(key: String): Double? {
                    return metrics
                        ?.optJSONObject(key)
                        ?.optDouble("value")
                        ?.takeIf { it.isFinite() }
                }

                parsed.add(
                    CrimeYear(
                        year = item.optInt("year"),
                        reportedCrimes = (
                            metricValue("reported_crimes")
                                ?: metricValue("total_crimes")
                                ?: 0.0
                            ).toInt(),
                        ipcCrimes = metricValue("ipc_crimes")?.toInt(),
                        bnsCrimes = metricValue("bns_crimes")?.toInt(),
                        crimeRate = metricValue("crime_rate"),
                        chargesheetingRate = metricValue("chargesheeting_rate")
                    )
                )
            }

            Pair(
                parsed,
                root.optString("notice", "Citywide reported statistics only.")
            )
        } catch (_: Exception) {
            Pair(
                emptyList(),
                "Cannot reach the citywide crime statistics API."
            )
        } finally {
            connection?.disconnect()
        }
    }

private suspend fun loadTrafficJurisdictionBoundaries(): Pair<List<TrafficBoundaryShape>, String> =
    withContext(Dispatchers.IO) {
        var connection: HttpURLConnection? = null

        try {
            connection = (URL("$API_BASE/v1/boundaries/traffic-jurisdictions")
                .openConnection() as HttpURLConnection).apply {
                connectTimeout = 7000
                readTimeout = 12000
                requestMethod = "GET"
            }

            if (connection.responseCode !in 200..299) {
                return@withContext Pair(
                    emptyList(),
                    "Traffic jurisdiction API returned HTTP ${connection.responseCode}."
                )
            }

            val root = JSONObject(
                connection.inputStream.bufferedReader().use { it.readText() }
            )

            val metadata = root.optJSONObject("metadata") ?: JSONObject()

            if (!metadata.optBoolean("available", false)) {
                return@withContext Pair(
                    emptyList(),
                    metadata.optString(
                        "message",
                        "No validated traffic jurisdiction geometry is installed."
                    )
                )
            }

            val features = root.optJSONArray("features")
                ?: return@withContext Pair(
                    emptyList(),
                    "No jurisdiction features returned."
                )

            val parsed = mutableListOf<TrafficBoundaryShape>()

            for (i in 0 until features.length()) {
                val feature = features.optJSONObject(i) ?: continue
                val props = feature.optJSONObject("properties") ?: JSONObject()

                val name = firstProperty(
                    props,
                    listOf("name", "Name", "station", "jurisdiction")
                ) ?: "Jurisdiction ${i + 1}"

                val geometry = feature.optJSONObject("geometry") ?: continue
                val coordinates = geometry.optJSONArray("coordinates") ?: continue

                val polygonRings = when (geometry.optString("type")) {
                    "Polygon" -> listOf(coordinates)
                    "MultiPolygon" -> (0 until coordinates.length())
                        .mapNotNull { coordinates.optJSONArray(it) }
                    else -> emptyList()
                }

                polygonRings.forEach { polygon ->
                    val ring = polygon.optJSONArray(0) ?: return@forEach
                    val points = parseCoordinateRing(ring)

                    if (points.size >= 3) {
                        parsed.add(TrafficBoundaryShape(name, points))
                    }
                }
            }

            Pair(
                parsed,
                if (parsed.isEmpty()) {
                    "Validated source contains no renderable polygon rings."
                } else {
                    "2022 source-vintage administrative boundaries. Not safety ratings or currentness assurance."
                }
            )
        } catch (_: Exception) {
            Pair(
                emptyList(),
                "Cannot load traffic jurisdiction geometry. Check API connection."
            )
        } finally {
            connection?.disconnect()
        }
    }

private suspend fun loadWardBoundaries(): BoundaryResult =
    withContext(Dispatchers.IO) {
        var connection: HttpURLConnection? = null

        try {
            connection = (URL("$API_BASE/v1/boundaries/wards")
                .openConnection() as HttpURLConnection).apply {
                connectTimeout = 7000
                readTimeout = 12000
                requestMethod = "GET"
            }

            if (connection.responseCode !in 200..299) {
                return@withContext BoundaryResult(
                    emptyList(),
                    "API returned HTTP ${connection.responseCode}",
                    false
                )
            }

            val body = connection.inputStream.bufferedReader().use {
                it.readText()
            }

            val root = JSONObject(body)

            val features = root.optJSONArray("features")
                ?: return@withContext BoundaryResult(
                    emptyList(),
                    "No boundary features returned by API",
                    false
                )

            val parsed = mutableListOf<WardShape>()

            for (i in 0 until features.length()) {
                val feature = features.optJSONObject(i) ?: continue
                val properties = feature.optJSONObject("properties") ?: JSONObject()
                val geometry = feature.optJSONObject("geometry") ?: continue
                val coordinates = geometry.optJSONArray("coordinates") ?: continue

                val polygonArrays = when (geometry.optString("type")) {
                    "Polygon" -> listOf(coordinates)

                    "MultiPolygon" -> (0 until coordinates.length())
                        .mapNotNull { coordinates.optJSONArray(it) }

                    else -> emptyList()
                }

                val polygons = mutableListOf<WardPolygon>()

                for (polygon in polygonArrays) {
                    if (polygon.length() == 0) continue

                    val outerArray = polygon.optJSONArray(0) ?: continue
                    val outerRing = parseCoordinateRing(outerArray)

                    if (outerRing.size < 3) continue

                    val holes = mutableListOf<List<LatLng>>()

                    for (ringIndex in 1 until polygon.length()) {
                        val holeArray = polygon.optJSONArray(ringIndex) ?: continue
                        val hole = parseCoordinateRing(holeArray)

                        if (hole.size >= 3) {
                            holes.add(hole)
                        }
                    }

                    polygons.add(
                        WardPolygon(
                            outerRing = outerRing,
                            holes = holes
                        )
                    )
                }

                if (polygons.isNotEmpty()) {
                    val code = firstProperty(
                        properties,
                        listOf("ward_code")
                    ) ?: "feature-$i"

                    val name = firstProperty(
                        properties,
                        listOf("ward_name")
                    ) ?: "Ward $code"

                    val corporation = firstProperty(
                        properties,
                        listOf("corporation")
                    ) ?: "Unknown"

                    parsed.add(
                        WardShape(
                            code = code,
                            name = name,
                            corporation = corporation,
                            polygons = polygons
                        )
                    )
                }
            }

            val metadata = root.optJSONObject("metadata")

            BoundaryResult(
                parsed,
                if (parsed.isEmpty()) {
                    "Boundary file is installed but contains no renderable ward polygons"
                } else {
                    "Ward polygons loaded · ${metadata?.optInt("feature_count", parsed.size) ?: parsed.size} features"
                },
                parsed.isNotEmpty()
            )
        } catch (_: Exception) {
            BoundaryResult(
                emptyList(),
                "Cannot reach atlas API. Check backend address and network.",
                false
            )
        } finally {
            connection?.disconnect()
        }
    }

private fun parseCoordinateRing(ring: JSONArray): List<LatLng> {
    val points = mutableListOf<LatLng>()

    for (j in 0 until ring.length()) {
        val pair = ring.optJSONArray(j) ?: continue

        if (pair.length() >= 2) {
            points.add(
                LatLng(
                    pair.getDouble(1),
                    pair.getDouble(0)
                )
            )
        }
    }

    return points
}

private fun firstProperty(
    properties: JSONObject,
    keys: List<String>
): String? {
    for (key in keys) {
        val value = properties.opt(key)

        if (
            value != null &&
            value != JSONObject.NULL &&
            value.toString().isNotBlank()
        ) {
            return value.toString()
        }
    }

    return null
}
