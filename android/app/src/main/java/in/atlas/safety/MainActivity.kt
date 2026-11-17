
package `in`.atlas.safety

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.google.android.gms.maps.CameraUpdateFactory
import com.google.android.gms.maps.model.CameraPosition
import com.google.android.gms.maps.model.LatLng
import com.google.android.gms.maps.model.LatLngBounds
import com.google.maps.android.compose.GoogleMap
import com.google.maps.android.compose.MapProperties
import com.google.maps.android.compose.MapType
import com.google.maps.android.compose.MapUiSettings
import com.google.maps.android.compose.Polygon
import com.google.maps.android.compose.rememberCameraPositionState
import kotlinx.coroutines.CancellationException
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

private val GreenFill = Color(0x6634B56A)
private val GreenStroke = Color(0xFF38D27A)

private val YellowFill = Color(0x66E6B93F)
private val YellowStroke = Color(0xFFFFD45C)

private val RedFill = Color(0x66E05252)
private val RedStroke = Color(0xFFFF7777)

private const val API_BASE = BuildConfig.API_BASE_URL

private val CLASSIFICATION_LAYERS = listOf(
    "overall" to "Overall",
    "general_crime" to "General crime",
    "road_safety" to "Road safety",
    "womens_safety" to "Women's safety",
    "infrastructure" to "Infrastructure"
)

private fun layerLabel(layer: String): String =
    CLASSIFICATION_LAYERS.firstOrNull { it.first == layer }?.second
        ?: layer

private data class TrafficBoundaryShape(
    val name: String,
    val points: List<LatLng>
)

private data class WardPolygon(
    val outer: List<LatLng>,
    val holes: List<List<LatLng>>
)

private data class WardShape(
    val code: String,
    val name: String,
    val corporation: String,
    val polygons: List<WardPolygon>,
    val classification: String = "GREY",
    val confidence: String = "INSUFFICIENT_DATA",
    val score: Double? = null,
    val layer: String = "overall",
    val methodologyVersion: String = "",
    val classificationReason: String = "INSUFFICIENT_DATA",
    val observationCount: Int = 0,
    val comparisonAreaCount: Int = 0,
    val coverageRatio: Double? = null,
    val sourceCount: Int = 0
)

private data class BoundaryResult(
    val wards: List<WardShape>,
    val message: String,
    val metadataAvailable: Boolean
)

private data class CoverageSummary(
    val citywideObservations: Int,
    val citywideSources: Int,
    val yearRange: String,
    val areaObservations: Int,
    val administrativeAreas: Int,
    val wardSafetyPublished: Boolean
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
    val reportedCrimes: Int?,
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

    var selectedLayer by remember {
        mutableStateOf("overall")
    }

    var layerStatuses by remember {
        mutableStateOf<Map<String, Boolean>>(emptyMap())
    }

    var selectedWard by remember {
        mutableStateOf<WardShape?>(null)
    }

    var wardProfileExpanded by remember {
        mutableStateOf(false)
    }

    var coverageSummary by remember {
        mutableStateOf<CoverageSummary?>(null)
    }

    var coverageMessage by remember {
        mutableStateOf("Loading verified data coverage…")
    }

    var expanded by remember { mutableStateOf(false) }
    var refreshKey by remember { mutableIntStateOf(0) }

    var showAnalytics by remember { mutableStateOf(false) }
    var showCrime by remember { mutableStateOf(false) }

    var crimeRows by remember {
        mutableStateOf<List<CrimeYear>>(emptyList())
    }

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
        mutableStateOf(
            "2022 traffic-police boundary file has not been retrieved and validated."
        )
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

    // Load the actual selected classification layer.
    LaunchedEffect(refreshKey, selectedLayer) {
        result = BoundaryResult(
            emptyList(),
            "Loading ${layerLabel(selectedLayer)} layer…",
            false
        )

        val loaded = loadWardBoundaries(selectedLayer)
        result = loaded

        // Preserve the selected ward when switching layers.
        selectedWard = selectedWard?.let { previous ->
            loaded.wards.firstOrNull { it.code == previous.code }
        }

        layerStatuses = loadLayerStatuses()
    }

    LaunchedEffect(activeWardCode(selectedWard)) {
        if (selectedWard != null) {
            coverageMessage = "Loading verified data coverage…"
            val loaded = loadCoverageSummary()
            coverageSummary = loaded.first
            coverageMessage = loaded.second
        } else {
            coverageSummary = null
        }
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

    var detailsOpen by remember { mutableStateOf(false) }
    var mapLoaded by remember { mutableStateOf(false) }
    var cameraFitted by remember { mutableStateOf(false) }

    val camera = rememberCameraPositionState {
        position = CameraPosition.fromLatLngZoom(
            LatLng(12.9716, 77.5946),
            10.5f
        )
    }

    val density = LocalDensity.current
    val statusTop = WindowInsets.statusBars.asPaddingValues().calculateTopPadding()
    val navBottom = WindowInsets.navigationBars.asPaddingValues().calculateBottomPadding()
    val activeWard = selectedWard

    val topBand = statusTop + 104.dp

    val bottomBand = navBottom + when {
        activeWard == null -> 64.dp
        wardProfileExpanded -> 310.dp
        else -> 124.dp
    }

    LaunchedEffect(result.wards, mapLoaded) {
        if (!mapLoaded || cameraFitted || result.wards.isEmpty()) {
            return@LaunchedEffect
        }

        val bounds = withContext(Dispatchers.Default) {
            computeWardBounds(result.wards)
        }

        if (bounds != null) {
            try {
                camera.animate(
                    CameraUpdateFactory.newLatLngBounds(
                        bounds,
                        with(density) { 24.dp.roundToPx() }
                    ),
                    700
                )
                cameraFitted = true
            } catch (e: CancellationException) {
                throw e
            } catch (_: Exception) {
            }
        }
    }

    Box(
        Modifier
            .fillMaxSize()
            .background(Navy)
    ) {

        GoogleMap(
            modifier = Modifier.fillMaxSize(),
            cameraPositionState = camera,
            contentPadding = PaddingValues(
                top = topBand,
                bottom = bottomBand
            ),
            properties = MapProperties(
                mapType = if (satellite) MapType.HYBRID else MapType.NORMAL
            ),
            uiSettings = MapUiSettings(
                zoomControlsEnabled = true,
                zoomGesturesEnabled = true,
                scrollGesturesEnabled = true,
                rotationGesturesEnabled = true,
                tiltGesturesEnabled = true,
                compassEnabled = true,
                mapToolbarEnabled = false
            ),
            onMapLoaded = { mapLoaded = true }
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

                val fill = classificationFill(ward.classification)
                val stroke = classificationStroke(ward.classification)

                ward.polygons.forEach { polygon ->
                    Polygon(
                        points = polygon.outer,
                        holes = polygon.holes,
                        fillColor = fill,
                        strokeColor = if (selectedWard?.code == ward.code) {
                            Teal
                        } else {
                            stroke
                        },
                        strokeWidth = if (selectedWard?.code == ward.code) {
                            3.5f
                        } else {
                            1.2f
                        },
                        clickable = true,
                        onClick = {
                            selectedWard = ward
                            wardProfileExpanded = false
                        }
                    )
                }
            }
        }

        // TOP OVERLAY

        Card(
            modifier = Modifier
                .align(Alignment.TopCenter)
                .padding(
                    top = statusTop + 8.dp,
                    start = 10.dp,
                    end = 10.dp
                )
                .widthIn(max = 640.dp)
                .fillMaxWidth()
                .pointerInput(Unit) { detectTapGestures { } },
            colors = CardDefaults.cardColors(
                containerColor = Panel.copy(alpha = .94f)
            ),
            shape = RoundedCornerShape(16.dp)
        ) {

            Column(
                Modifier.padding(horizontal = 10.dp, vertical = 8.dp)
            ) {

                Row(verticalAlignment = Alignment.CenterVertically) {

                    Image(
                        painter = painterResource(id = R.drawable.urbis_logo),
                        contentDescription = "URBIS logo",
                        modifier = Modifier.size(36.dp),
                        contentScale = ContentScale.Fit
                    )

                    Spacer(Modifier.width(10.dp))

                    Column(Modifier.weight(1f)) {

                        Text(
                            "BENGALURU · PUBLIC DATA ATLAS",
                            color = Teal,
                            fontSize = 10.sp,
                            maxLines = 1
                        )

                        Text(
                            if (result.wards.isNotEmpty()) {
                                "${result.wards.size} wards · ${layerLabel(selectedLayer)} · ${result.wards.count { it.classification != "GREY" }} classified"
                            } else {
                                result.message
                            },
                            color = if (result.wards.isNotEmpty()) {
                                Color(0xFFB8D5DF)
                            } else {
                                Color(0xFFFFD18A)
                            },
                            fontSize = 11.sp,
                            maxLines = 2,
                            overflow = TextOverflow.Ellipsis
                        )
                    }

                    TextButton(
                        onClick = { detailsOpen = !detailsOpen },
                        contentPadding = PaddingValues(horizontal = 8.dp)
                    ) {
                        Text(
                            if (detailsOpen) "Less" else "Details",
                            color = Teal,
                            fontSize = 12.sp
                        )
                    }
                }

                Spacer(Modifier.height(3.dp))

                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .horizontalScroll(rememberScrollState()),
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {

                    ToolChip("Satellite", satellite) { satellite = true }
                    ToolChip("Street", !satellite) { satellite = false }

                    Box {
                        ToolChip(
                            "Layers: ${layerLabel(selectedLayer)}",
                            selected = true
                        ) {
                            expanded = true
                        }

                        DropdownMenu(
                            expanded = expanded,
                            onDismissRequest = { expanded = false }
                        ) {

                            CLASSIFICATION_LAYERS.forEach { (id, label) ->

                                val selected = selectedLayer == id

                                DropdownMenuItem(
                                    text = {
                                        Column {
                                            Text(
                                                if (selected) "✓ $label" else label,
                                                color = if (selected) Teal else Color.White
                                            )

                                            Text(
                                                if (layerStatuses[id] == true) {
                                                    "Classification results available"
                                                } else {
                                                    "Evidence currently insufficient"
                                                },
                                                color = Color.LightGray,
                                                fontSize = 10.sp
                                            )
                                        }
                                    },
                                    onClick = {
                                        expanded = false

                                        if (selectedLayer != id) {
                                            selectedLayer = id
                                            wardProfileExpanded = false
                                        }
                                    }
                                )
                            }
                        }
                    }

                    ToolChip("Road safety", showAnalytics) {
                        showAnalytics = true
                    }

                    ToolChip("Crime statistics", showCrime) {
                        showCrime = true
                    }

                    ToolChip("Traffic stations", showStations) {
                        showStations = true
                    }

                    ToolChip("Police boundaries", showTrafficJurisdictions) {
                        showTrafficJurisdictions = !showTrafficJurisdictions
                    }

                    ToolChip("Congestion", showCongestion) {
                        showCongestion = true
                    }

                    ToolChip("Data audit", showDataAudit) {
                        showDataAudit = true
                    }

                    ToolChip("Refresh") {
                        refreshKey++
                    }
                }

                if (showTrafficJurisdictions) {
                    Spacer(Modifier.height(4.dp))
                    Text(
                        if (trafficJurisdictionShapes.isNotEmpty()) {
                            "${trafficJurisdictionShapes.size} jurisdiction polygon parts · source vintage 2022"
                        } else {
                            trafficJurisdictionMessage
                        },
                        color = Color(0xFFFFD18A),
                        fontSize = 10.sp,
                        maxLines = 2
                    )
                }

                if (detailsOpen) {
                    Spacer(Modifier.height(4.dp))

                    Text(
                        "Active layer: ${layerLabel(selectedLayer)}",
                        color = Teal,
                        fontSize = 10.sp
                    )

                    Text(
                        "GREY means insufficient verified evidence. Classifications are not individual risk predictions.",
                        color = Color.LightGray,
                        fontSize = 10.sp
                    )

                    Text(
                        result.message,
                        color = Color.LightGray,
                        fontSize = 10.sp
                    )
                }
            }
        }

        // MAP LEGEND

        if (activeWard != null) {

            WardProfilePanel(
                modifier = Modifier.align(Alignment.BottomCenter),
                ward = activeWard,
                expanded = wardProfileExpanded,
                coverage = coverageSummary,
                coverageMessage = coverageMessage,
                onToggle = {
                    wardProfileExpanded = !wardProfileExpanded
                },
                onClear = {
                    selectedWard = null
                    wardProfileExpanded = false
                }
            )

        } else {

            ClassificationLegend(
                modifier = Modifier.align(Alignment.BottomCenter),
                layer = selectedLayer
            )
        }

        // EXISTING DATA PANELS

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

// ----------------------------------------------------
// CLASSIFICATION COLOURS AND LEGEND
// ----------------------------------------------------

private fun classificationFill(classification: String): Color =
    when (classification.uppercase()) {
        "GREEN" -> GreenFill
        "YELLOW" -> YellowFill
        "RED" -> RedFill
        else -> GreyFill
    }

private fun classificationStroke(classification: String): Color =
    when (classification.uppercase()) {
        "GREEN" -> GreenStroke
        "YELLOW" -> YellowStroke
        "RED" -> RedStroke
        else -> GreyStroke
    }

@Composable
private fun ClassificationLegend(
    modifier: Modifier,
    layer: String
) {

    Card(
        modifier = modifier
            .padding(
                start = 10.dp,
                end = 10.dp,
                bottom = 8.dp
            )
            .widthIn(max = 420.dp),
        colors = CardDefaults.cardColors(
            containerColor = Panel.copy(alpha = .96f)
        ),
        shape = RoundedCornerShape(14.dp)
    ) {

        Column(
            Modifier.padding(horizontal = 14.dp, vertical = 10.dp),
            verticalArrangement = Arrangement.spacedBy(7.dp)
        ) {

            Text(
                "${layerLabel(layer).uppercase()} · CLASSIFICATION",
                color = Teal,
                fontSize = 10.sp,
                fontWeight = FontWeight.Bold
            )

            Row(
                horizontalArrangement = Arrangement.spacedBy(12.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                LegendItem("GREEN", GreenStroke)
                LegendItem("YELLOW", YellowStroke)
                LegendItem("RED", RedStroke)
                LegendItem("GREY", GreyStroke)
            }

            Text(
                "GREY = insufficient verified evidence. It does not mean safe or unsafe.",
                color = Color.LightGray,
                fontSize = 10.sp
            )
        }
    }
}

@Composable
private fun LegendItem(
    label: String,
    color: Color
) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(4.dp)
    ) {
        Box(
            Modifier
                .size(9.dp)
                .background(color, CircleShape)
        )

        Text(
            label,
            color = Color.White,
            fontSize = 9.sp
        )
    }
}

// ----------------------------------------------------
// WARD PROFILE PANEL
// ----------------------------------------------------

@Composable
private fun WardProfilePanel(
    modifier: Modifier,
    ward: WardShape,
    expanded: Boolean,
    coverage: CoverageSummary?,
    coverageMessage: String,
    onToggle: () -> Unit,
    onClear: () -> Unit
) {

    val classificationColor = classificationStroke(ward.classification)

    Card(
        modifier = modifier
            .padding(
                start = 10.dp,
                end = 10.dp,
                bottom = 8.dp
            )
            .widthIn(max = 480.dp)
            .fillMaxWidth()
            .pointerInput(Unit) { detectTapGestures { } },
        colors = CardDefaults.cardColors(
            containerColor = Panel.copy(alpha = .98f)
        ),
        shape = RoundedCornerShape(20.dp)
    ) {

        Column(
            Modifier
                .fillMaxWidth()
                .heightIn(max = if (expanded) 290.dp else 100.dp)
                .verticalScroll(rememberScrollState())
                .padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp)
        ) {

            Row(verticalAlignment = Alignment.CenterVertically) {

                Column(Modifier.weight(1f)) {

                    Text(
                        "WARD PROFILE",
                        color = Teal,
                        fontSize = 10.sp,
                        fontWeight = FontWeight.Bold
                    )

                    Text(
                        ward.name,
                        color = Color.White,
                        fontSize = 19.sp,
                        fontWeight = FontWeight.Bold,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )

                    Text(
                        "${ward.corporation} Corporation · ${ward.code}",
                        color = Color.LightGray,
                        fontSize = 11.sp
                    )
                }

                Column(horizontalAlignment = Alignment.End) {

                    Surface(
                        color = classificationColor.copy(alpha = .20f),
                        shape = RoundedCornerShape(8.dp)
                    ) {
                        Text(
                            ward.classification,
                            color = classificationColor,
                            fontSize = 12.sp,
                            fontWeight = FontWeight.Bold,
                            modifier = Modifier.padding(
                                horizontal = 12.dp,
                                vertical = 6.dp
                            )
                        )
                    }

                    Text(
                        if (ward.classification == "GREY") {
                            "Insufficient evidence"
                        } else {
                            ward.confidence
                        },
                        color = Color.LightGray,
                        fontSize = 9.sp
                    )
                }
            }

            HorizontalDivider(color = GreyStroke.copy(alpha = .4f))

            if (expanded) {

                Text(
                    "CLASSIFICATION ASSESSMENT",
                    color = Teal,
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Bold
                )

                ProfileMetric("Selected layer", layerLabel(ward.layer))

                ProfileMetric(
                    "Classification",
                    ward.classification
                )

                ProfileMetric(
                    "Score",
                    ward.score?.let {
                        String.format("%.2f", it)
                    } ?: "Not published"
                )

                ProfileMetric(
                    "Confidence",
                    ward.confidence
                )

                ProfileMetric(
                    "Methodology",
                    ward.methodologyVersion.ifBlank {
                        "Not specified"
                    }
                )

                ProfileMetric(
                    "Classification reason",
                    ward.classificationReason
                )

                Text(
                    "EVIDENCE",
                    color = Teal,
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Bold
                )

                ProfileMetric(
                    "Observations",
                    ward.observationCount.toString()
                )

                ProfileMetric(
                    "Comparable wards",
                    ward.comparisonAreaCount.toString()
                )

                ProfileMetric(
                    "Evidence coverage",
                    ward.coverageRatio?.let {
                        String.format("%.1f%%", it * 100.0)
                    } ?: "Not reported"
                )

                ProfileMetric(
                    "Source records",
                    ward.sourceCount.toString()
                )

                if (ward.classification == "GREY") {
                    Text(
                        "This ward does not currently have enough validated evidence for a published classification.",
                        color = Color(0xFFFFD18A),
                        fontSize = 11.sp
                    )
                }

                HorizontalDivider(color = GreyStroke.copy(alpha = .4f))

                Text(
                    "DATA COVERAGE",
                    color = Teal,
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Bold
                )

                if (coverage != null) {

                    ProfileMetric(
                        "Administrative areas registered",
                        coverage.administrativeAreas.toString()
                    )

                    ProfileMetric(
                        "Ward-level observations",
                        coverage.areaObservations.toString()
                    )

                    ProfileMetric(
                        "Citywide observations",
                        coverage.citywideObservations.toString()
                    )

                    ProfileMetric(
                        "Citywide data sources",
                        coverage.citywideSources.toString()
                    )

                    ProfileMetric(
                        "Citywide reporting period",
                        coverage.yearRange
                    )

                    ProfileMetric(
                        "Ward safety classifications",
                        if (coverage.wardSafetyPublished) {
                            "Published"
                        } else {
                            "Not published"
                        }
                    )

                } else {

                    Text(
                        coverageMessage,
                        color = Color.LightGray,
                        fontSize = 11.sp
                    )
                }

                HorizontalDivider(color = GreyStroke.copy(alpha = .4f))

                Text(
                    "BOUNDARY INFORMATION",
                    color = Teal,
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Bold
                )

                ProfileMetric("Boundary source", "GBA 2025")
                ProfileMetric("Geometry", "MultiPolygon")

                HorizontalDivider(color = GreyStroke.copy(alpha = .4f))

                Text(
                    "IMPORTANT LIMITATION",
                    color = Color(0xFFFFD18A),
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Bold
                )

                Text(
                    "Classification colours describe aggregate indicator evidence, not an individual's probability of experiencing harm. GREY means insufficient evidence, not safe or unsafe. Citywide statistics cannot be used as ward-level estimates.",
                    color = Color.LightGray,
                    fontSize = 11.sp
                )
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.End,
                verticalAlignment = Alignment.CenterVertically
            ) {

                TextButton(onClick = onToggle) {
                    Text(
                        if (expanded) "Collapse" else "View full profile",
                        color = Teal
                    )
                }

                TextButton(onClick = onClear) {
                    Text("Clear", color = Color.LightGray)
                }
            }
        }
    }
}

@Composable
private fun ProfileMetric(
    label: String,
    value: String
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
    ) {
        Text(
            label,
            color = Color.LightGray,
            fontSize = 11.sp,
            modifier = Modifier.weight(1f)
        )

        Spacer(Modifier.width(12.dp))

        Text(
            value,
            color = Color.White,
            fontSize = 11.sp,
            fontWeight = FontWeight.SemiBold
        )
    }
}

// ----------------------------------------------------
// COMPACT TOOL CHIP
// ----------------------------------------------------

@Composable
private fun ToolChip(
    label: String,
    selected: Boolean = false,
    onClick: () -> Unit
) {
    FilterChip(
        selected = selected,
        onClick = onClick,
        label = {
            Text(
                label,
                fontSize = 11.sp,
                maxLines = 1,
                softWrap = false
            )
        },
        colors = FilterChipDefaults.filterChipColors(
            containerColor = Color.Transparent,
            labelColor = Color.White,
            selectedContainerColor = Teal.copy(alpha = .30f),
            selectedLabelColor = Color.White
        )
    )
}

// ----------------------------------------------------
// CAMERA FIT
// ----------------------------------------------------

private fun computeWardBounds(wards: List<WardShape>): LatLngBounds? {

    var minLat = Double.MAX_VALUE
    var maxLat = -Double.MAX_VALUE
    var minLng = Double.MAX_VALUE
    var maxLng = -Double.MAX_VALUE
    var any = false

    for (ward in wards) {
        for (polygon in ward.polygons) {
            for (p in polygon.outer) {
                any = true
                minLat = minOf(minLat, p.latitude)
                maxLat = maxOf(maxLat, p.latitude)
                minLng = minOf(minLng, p.longitude)
                maxLng = maxOf(maxLng, p.longitude)
            }
        }
    }

    if (!any) return null

    if (minLat < 12.5 || maxLat > 13.5 || minLng < 77.0 || maxLng > 78.0) {
        return null
    }

    return LatLngBounds(
        LatLng(minLat, minLng),
        LatLng(maxLat, maxLng)
    )
}

// ----------------------------------------------------
// CONGESTION PANEL
// ----------------------------------------------------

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
            Modifier.padding(18.dp).heightIn(max = 500.dp).verticalScroll(rememberScrollState()),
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

            Text("Bengaluru Traffic Police · congestion length (km)", color = Color.LightGray, fontSize = 10.sp)

            if (rows.isEmpty()) {
                Text(message, color = Color.White, fontSize = 12.sp)
            } else {
                rows.forEach { item ->
                    HorizontalDivider(color = GreyStroke.copy(alpha = .45f))
                    Text("${item.lengthKm} km", color = Color.White, fontWeight = FontWeight.SemiBold, fontSize = 16.sp)
                    Text("Period: ${item.periodStart} – ${item.periodEnd}", color = Color.LightGray, fontSize = 10.sp)
                    Text("Observed: ${item.observedAt}", color = Color.LightGray, fontSize = 10.sp)
                }
            }

            Text(
                "CITYWIDE ONLY · Not a live feed, route recommendation, ward estimate, road-segment map or safety score.",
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
            connection = (URL("$API_BASE/v1/traffic/congestion/hourly").openConnection() as HttpURLConnection).apply {
                connectTimeout = 6000
                readTimeout = 9000
                requestMethod = "GET"
            }

            if (connection.responseCode !in 200..299) {
                return@withContext Pair(emptyList(), "Congestion API returned HTTP ${connection.responseCode}.")
            }

            val root = JSONObject(connection.inputStream.bufferedReader().use { it.readText() })
            val observations = root.optJSONArray("observations")
                ?: return@withContext Pair(emptyList(), root.optString("message", "No observations returned."))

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

            Pair(parsed, root.optString("message", "Verified citywide observations."))
        } catch (_: Exception) {
            Pair(emptyList(), "Cannot reach the congestion analytics API.")
        } finally {
            connection?.disconnect()
        }
    }

// ----------------------------------------------------
// DATA AUDIT PANEL
// ----------------------------------------------------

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
            Modifier.padding(18.dp).heightIn(max = 500.dp).verticalScroll(rememberScrollState()),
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
                    Text(item.title, color = Color.White, fontWeight = FontWeight.SemiBold, fontSize = 12.sp)
                    Text("${item.publisher} · ${item.period}", color = Color.LightGray, fontSize = 10.sp)
                    Text("${item.dataStatus} / ${item.evidenceStatus}", color = Teal, fontSize = 10.sp)
                    Text("Geography: ${item.geography}", color = Color.LightGray, fontSize = 10.sp)

                    if (item.limitations.isNotBlank()) {
                        Text(item.limitations, color = Color(0xFFFFD18A), fontSize = 9.sp)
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

private suspend fun loadDataCatalogue(): Pair<List<CatalogueSource>, String> =
    withContext(Dispatchers.IO) {
        var connection: HttpURLConnection? = null
        try {
            connection = (URL("$API_BASE/v1/data-catalogue").openConnection() as HttpURLConnection).apply {
                connectTimeout = 6000
                readTimeout = 9000
                requestMethod = "GET"
            }

            if (connection.responseCode !in 200..299) {
                return@withContext Pair(emptyList(), "Data catalogue API returned HTTP ${connection.responseCode}.")
            }

            val root = JSONObject(connection.inputStream.bufferedReader().use { it.readText() })
            val rows = root.optJSONArray("sources")
                ?: return@withContext Pair(emptyList(), root.optString("notice", "No catalogue records returned."))

            val parsed = mutableListOf<CatalogueSource>()

            for (i in 0 until rows.length()) {
                val item = rows.optJSONObject(i) ?: continue
                val limits = item.optJSONArray("limitations")

                val limitationText = if (limits == null) {
                    ""
                } else {
                    (0 until limits.length()).joinToString("; ") { limits.optString(it) }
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

            Pair(parsed, root.optString("notice", "Source evidence and ingestion status."))
        } catch (_: Exception) {
            Pair(emptyList(), "Cannot reach the data catalogue API.")
        } finally {
            connection?.disconnect()
        }
    }

// ----------------------------------------------------
// TRAFFIC STATIONS PANEL
// ----------------------------------------------------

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
            Modifier.padding(18.dp).heightIn(max = 500.dp).verticalScroll(rememberScrollState()),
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
                    Text(item.station, color = Color.White, fontWeight = FontWeight.SemiBold, fontSize = 13.sp)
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

private suspend fun loadTrafficStations(): Pair<List<TrafficStationObservation>, String> =
    withContext(Dispatchers.IO) {
        var connection: HttpURLConnection? = null
        try {
            connection = (URL("$API_BASE/v1/analytics/traffic-stations?year=2025").openConnection() as HttpURLConnection).apply {
                connectTimeout = 6000
                readTimeout = 9000
                requestMethod = "GET"
            }

            if (connection.responseCode !in 200..299) {
                return@withContext Pair(emptyList(), "Traffic-station API returned HTTP ${connection.responseCode}.")
            }

            val root = JSONObject(connection.inputStream.bufferedReader().use { it.readText() })
            val observations = root.optJSONArray("observations")
                ?: return@withContext Pair(emptyList(), root.optString("message", "No station observations returned."))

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

// ----------------------------------------------------
// ROAD SAFETY PANEL
// ----------------------------------------------------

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
            Modifier.padding(18.dp).heightIn(max = 500.dp).verticalScroll(rememberScrollState()),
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

            Text("Bengaluru Traffic Police · annual press-note series", color = Color.LightGray, fontSize = 10.sp)

            if (years.isEmpty()) {
                Text(message, color = Color.White, fontSize = 12.sp)
            } else {
                years.forEach { item ->
                    HorizontalDivider(color = GreyStroke.copy(alpha = .45f))
                    Text(item.year.toString(), color = Color.White, fontWeight = FontWeight.SemiBold, fontSize = 16.sp)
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

// ----------------------------------------------------
// CRIME STATISTICS PANEL
// ----------------------------------------------------

@Composable
private fun CrimeStatisticsPanel(
    modifier: Modifier,
    rows: List<CrimeYear>,
    message: String,
    onClose: () -> Unit
) {

    Card(
        modifier = modifier.fillMaxWidth().padding(horizontal = 18.dp),
        colors = CardDefaults.cardColors(containerColor = Panel.copy(alpha = .99f)),
        shape = RoundedCornerShape(20.dp)
    ) {
        Column(
            Modifier.padding(18.dp).heightIn(max = 500.dp).verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(9.dp)
        ) {

            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("CITYWIDE CRIME STATISTICS", color = Teal, fontWeight = FontWeight.Bold, fontSize = 14.sp)
                Spacer(Modifier.weight(1f))
                TextButton(onClick = onClose) { Text("Close", color = Teal) }
            }

            Text("Published aggregate statistics · Bengaluru", color = Color.LightGray, fontSize = 10.sp)

            if (rows.isEmpty()) {
                Text(message, color = Color.White, fontSize = 12.sp)
            } else {
                rows.forEach { item ->
                    HorizontalDivider(color = GreyStroke.copy(alpha = .45f))
                    Text(item.year.toString(), color = Color.White, fontWeight = FontWeight.SemiBold, fontSize = 16.sp)

                    Text("Reported crimes: ${item.reportedCrimes?.toString() ?: "Not published"}", color = Color.White, fontSize = 12.sp)
                    Text("IPC crimes: ${item.ipcCrimes?.toString() ?: "Not published"}", color = Color.LightGray, fontSize = 11.sp)
                    Text("BNS crimes: ${item.bnsCrimes?.toString() ?: "Not published"}", color = Color.LightGray, fontSize = 11.sp)
                    Text("Crime rate: ${item.crimeRate?.toString() ?: "Not published"}", color = Color.LightGray, fontSize = 11.sp)
                    Text("Chargesheeting rate: ${item.chargesheetingRate?.toString() ?: "Not published"}", color = Color.LightGray, fontSize = 11.sp)
                }
            }

            Text(
                "CITYWIDE AGGREGATES ONLY · These figures are not ward-level estimates and must not be interpreted as individual risk.",
                color = Color(0xFFFFD18A),
                fontSize = 10.sp
            )
        }
    }
}

// ----------------------------------------------------
// LAYER STATUS
// ----------------------------------------------------

private suspend fun loadLayerStatuses(): Map<String, Boolean> =
    withContext(Dispatchers.IO) {
        var connection: HttpURLConnection? = null
        try {
            connection = (URL("$API_BASE/v1/layers").openConnection() as HttpURLConnection).apply {
                connectTimeout = 5000
                readTimeout = 8000
                requestMethod = "GET"
            }

            if (connection.responseCode !in 200..299) {
                return@withContext emptyMap()
            }

            val root = JSONObject(connection.inputStream.bufferedReader().use { it.readText() })
            val items = root.optJSONArray("layers")
                ?: return@withContext emptyMap()

            buildMap {
                for (i in 0 until items.length()) {
                    val item = items.optJSONObject(i) ?: continue

                    // This reports whether the API has classification records,
                    // not whether the records contain non-GREY scores.
                    put(
                        item.optString("id"),
                        item.optBoolean("classification_results_available", false)
                    )
                }
            }
        } catch (_: Exception) {
            emptyMap()
        } finally {
            connection?.disconnect()
        }
    }

// ----------------------------------------------------
// ROAD SAFETY API
// ----------------------------------------------------

private suspend fun loadCitywideRoadSafety(): Pair<List<RoadSafetyYear>, String> =
    withContext(Dispatchers.IO) {
        var connection: HttpURLConnection? = null
        try {
            connection = (URL("$API_BASE/v1/analytics/citywide/road-safety").openConnection() as HttpURLConnection).apply {
                connectTimeout = 6000
                readTimeout = 9000
                requestMethod = "GET"
            }

            if (connection.responseCode !in 200..299) {
                return@withContext Pair(emptyList(), "Analytics API returned HTTP ${connection.responseCode}.")
            }

            val root = JSONObject(connection.inputStream.bufferedReader().use { it.readText() })

            if (!root.optBoolean("available", false)) {
                return@withContext Pair(emptyList(), root.optString("notice", "Citywide series is not loaded."))
            }

            val years = root.optJSONArray("years")
                ?: return@withContext Pair(emptyList(), "No annual values were returned.")

            val parsed = mutableListOf<RoadSafetyYear>()

            for (i in 0 until years.length()) {
                val item = years.optJSONObject(i) ?: continue
                val metrics = item.optJSONObject("metrics") ?: continue

                fun metric(code: String): Int {
                    return metrics.optJSONObject(code)?.optDouble("value", 0.0)?.toInt() ?: 0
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

            Pair(parsed, root.optString("notice", "Citywide reported figures only."))
        } catch (_: Exception) {
            Pair(emptyList(), "Cannot reach the analytics API. Check backend address and network.")
        } finally {
            connection?.disconnect()
        }
    }

// ----------------------------------------------------
// CRIME API
// ----------------------------------------------------

private suspend fun loadCitywideCrime(): Pair<List<CrimeYear>, String> =
    withContext(Dispatchers.IO) {
        var connection: HttpURLConnection? = null
        try {
            connection = (URL("$API_BASE/v1/analytics/citywide/crime").openConnection() as HttpURLConnection).apply {
                connectTimeout = 6000
                readTimeout = 9000
                requestMethod = "GET"
            }

            if (connection.responseCode !in 200..299) {
                return@withContext Pair(emptyList(), "Crime analytics API returned HTTP ${connection.responseCode}.")
            }

            val root = JSONObject(connection.inputStream.bufferedReader().use { it.readText() })

            if (!root.optBoolean("available", false)) {
                return@withContext Pair(
                    emptyList(),
                    root.optString("notice", "Published citywide crime statistics are not available.")
                )
            }

            val years = root.optJSONArray("years")
                ?: return@withContext Pair(emptyList(), root.optString("notice", "No crime statistics were returned."))

            val parsed = mutableListOf<CrimeYear>()

            for (i in 0 until years.length()) {
                val item = years.optJSONObject(i) ?: continue
                val metrics = item.optJSONObject("metrics") ?: JSONObject()

                fun metricValue(code: String): Double? {
                    val metric = metrics.optJSONObject(code)

                    if (metric != null && metric.has("value")) {
                        return if (metric.isNull("value")) null else metric.optDouble("value")
                    }

                    if (item.has(code) && !item.isNull(code)) {
                        return item.optDouble(code)
                    }

                    return null
                }

                fun integerMetric(code: String): Int? = metricValue(code)?.toInt()

                parsed.add(
                    CrimeYear(
                        year = item.optInt("year"),
                        reportedCrimes = integerMetric("reported_crimes"),
                        ipcCrimes = integerMetric("ipc_crimes"),
                        bnsCrimes = integerMetric("bns_crimes"),
                        crimeRate = metricValue("crime_rate"),
                        chargesheetingRate = metricValue("chargesheeting_rate")
                    )
                )
            }

            Pair(parsed, root.optString("notice", "Published citywide crime figures only."))
        } catch (_: Exception) {
            Pair(emptyList(), "Cannot reach the crime analytics API. Check backend address and network.")
        } finally {
            connection?.disconnect()
        }
    }

// ----------------------------------------------------
// TRAFFIC JURISDICTION BOUNDARIES
// ----------------------------------------------------

private suspend fun loadTrafficJurisdictionBoundaries(): Pair<List<TrafficBoundaryShape>, String> =
    withContext(Dispatchers.IO) {
        var connection: HttpURLConnection? = null
        try {
            connection = (URL("$API_BASE/v1/boundaries/traffic-jurisdictions").openConnection() as HttpURLConnection).apply {
                connectTimeout = 7000
                readTimeout = 12000
                requestMethod = "GET"
            }

            if (connection.responseCode !in 200..299) {
                return@withContext Pair(emptyList(), "Traffic jurisdiction API returned HTTP ${connection.responseCode}.")
            }

            val root = JSONObject(connection.inputStream.bufferedReader().use { it.readText() })
            val metadata = root.optJSONObject("metadata") ?: JSONObject()

            if (!metadata.optBoolean("available", false)) {
                return@withContext Pair(
                    emptyList(),
                    metadata.optString("message", "No validated traffic jurisdiction geometry is installed.")
                )
            }

            val features = root.optJSONArray("features")
                ?: return@withContext Pair(emptyList(), "No jurisdiction features returned.")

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
                    "MultiPolygon" -> (0 until coordinates.length()).mapNotNull {
                        coordinates.optJSONArray(it)
                    }
                    else -> emptyList()
                }

                polygonRings.forEach { polygon ->
                    val ring = polygon.optJSONArray(0) ?: return@forEach
                    val points = parseRing(ring)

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
            Pair(emptyList(), "Cannot load traffic jurisdiction geometry. Check API connection.")
        } finally {
            connection?.disconnect()
        }
    }

// ----------------------------------------------------
// WARD CLASSIFICATION BOUNDARIES
// ----------------------------------------------------

private suspend fun loadWardBoundaries(
    layer: String = "overall"
): BoundaryResult =
    withContext(Dispatchers.IO) {

        var connection: HttpURLConnection? = null

        try {
            val allowedLayers = CLASSIFICATION_LAYERS.map { it.first }.toSet()
            val selectedLayer = layer.takeIf { it in allowedLayers } ?: "overall"

            connection = (
                URL("$API_BASE/v1/layers/$selectedLayer/areas")
                    .openConnection() as HttpURLConnection
            ).apply {
                connectTimeout = 7000
                readTimeout = 15000
                requestMethod = "GET"
            }

            if (connection.responseCode !in 200..299) {
                return@withContext BoundaryResult(
                    emptyList(),
                    "Classification API returned HTTP ${connection.responseCode}",
                    false
                )
            }

            val body = connection.inputStream.bufferedReader().use { it.readText() }
            val root = JSONObject(body)

            val features = root.optJSONArray("features")
                ?: return@withContext BoundaryResult(
                    emptyList(),
                    "No classification features returned by API",
                    false
                )

            val parsed = mutableListOf<WardShape>()

            for (i in 0 until features.length()) {

                val feature = features.optJSONObject(i) ?: continue
                val properties = feature.optJSONObject("properties") ?: JSONObject()
                val geometry = feature.optJSONObject("geometry") ?: continue

                val coordinates = geometry.optJSONArray("coordinates") ?: continue

                val polygons = when (geometry.optString("type")) {

                    "Polygon" -> listOfNotNull(parsePolygon(coordinates))

                    "MultiPolygon" -> {
                        val parts = mutableListOf<WardPolygon>()

                        for (j in 0 until coordinates.length()) {
                            val polygonCoordinates = coordinates.optJSONArray(j) ?: continue
                            val polygon = parsePolygon(polygonCoordinates)

                            if (polygon != null) {
                                parts.add(polygon)
                            }
                        }

                        parts
                    }

                    else -> emptyList()
                }

                if (polygons.isEmpty()) continue

                val code = firstProperty(
                    properties,
                    listOf(
                        "ward_code",
                        "ward_id",
                        "ward_no",
                        "ward_number",
                        "Ward_No",
                        "WARD_NO",
                        "ward",
                        "id"
                    )
                ) ?: "feature-$i"

                val name = firstProperty(
                    properties,
                    listOf(
                        "ward_name",
                        "Ward_Name",
                        "WARD_NAME",
                        "name",
                        "Name"
                    )
                ) ?: "Ward $code"

                val corporation = firstProperty(
                    properties,
                    listOf("corporation", "corporation_name")
                ) ?: "Not specified"

                val classification = properties
                    .optString("classification", "GREY")
                    .uppercase()
                    .takeIf {
                        it in setOf("GREEN", "YELLOW", "RED", "GREY")
                    } ?: "GREY"

                val confidence = properties
                    .optString("confidence", "INSUFFICIENT_DATA")

                val score = if (
                    properties.has("score") && !properties.isNull("score")
                ) {
                    properties.optDouble("score").takeIf { it.isFinite() }
                } else {
                    null
                }

                val methodologyVersion = properties
                    .optString("methodology_version", "")

                val rationale = properties.optJSONObject("rationale") ?: JSONObject()

                val classificationReason = rationale
                    .optString("reason", "INSUFFICIENT_DATA")

                val observationCount = properties.optInt("observation_count", 0)
                val comparisonAreaCount = properties.optInt("comparison_area_count", 0)
                val coverageRatio = if (
                    properties.has("coverage_ratio") && !properties.isNull("coverage_ratio")
                ) {
                    properties.optDouble("coverage_ratio").takeIf { it.isFinite() }
                } else {
                    null
                }
                val sourceCount = properties.optJSONArray("source_ids")?.length() ?: 0

                parsed.add(
                    WardShape(
                        code = code,
                        name = name,
                        corporation = corporation,
                        polygons = polygons,
                        classification = classification,
                        confidence = confidence,
                        score = score,
                        layer = selectedLayer,
                        methodologyVersion = methodologyVersion,
                        classificationReason = classificationReason,
                        observationCount = observationCount,
                        comparisonAreaCount = comparisonAreaCount,
                        coverageRatio = coverageRatio,
                        sourceCount = sourceCount
                    )
                )
            }

            BoundaryResult(
                wards = parsed,
                message = if (parsed.isEmpty()) {
                    "Classification API returned no renderable ward polygons."
                } else {
                    "${parsed.size} wards loaded for ${layerLabel(selectedLayer)}."
                },
                metadataAvailable = parsed.isNotEmpty()
            )

        } catch (e: CancellationException) {
            throw e
        } catch (_: Exception) {
            BoundaryResult(
                emptyList(),
                "Cannot reach classification API. Check backend address and network.",
                false
            )
        } finally {
            connection?.disconnect()
        }
    }

// ----------------------------------------------------
// LIVE COVERAGE API
// ----------------------------------------------------

private suspend fun loadCoverageSummary(): Pair<CoverageSummary?, String> =
    withContext(Dispatchers.IO) {
        var connection: HttpURLConnection? = null
        try {
            connection = (URL("$API_BASE/v1/analytics/coverage").openConnection() as HttpURLConnection).apply {
                connectTimeout = 6000
                readTimeout = 9000
                requestMethod = "GET"
            }

            if (connection.responseCode !in 200..299) {
                return@withContext Pair(
                    null,
                    "Coverage API returned HTTP ${connection.responseCode}."
                )
            }

            val root = JSONObject(connection.inputStream.bufferedReader().use { it.readText() })

            if (!root.optBoolean("available", false)) {
                return@withContext Pair(null, "Verified coverage information is unavailable.")
            }

            val years = root.optJSONArray("citywide_year_range")

            val yearRange = if (years != null && years.length() >= 2) {
                "${years.optInt(0)}–${years.optInt(1)}"
            } else {
                "Not specified"
            }

            val summary = CoverageSummary(
                citywideObservations = root.optInt("citywide_observations"),
                citywideSources = root.optInt("citywide_sources"),
                yearRange = yearRange,
                areaObservations = root.optInt("area_observations"),
                administrativeAreas = root.optInt("administrative_areas"),
                wardSafetyPublished = root.optBoolean(
                    "ward_safety_classifications_published",
                    false
                )
            )

            Pair(summary, "Live API coverage information.")
        } catch (_: Exception) {
            Pair(null, "Could not retrieve live coverage information.")
        } finally {
            connection?.disconnect()
        }
    }

// ----------------------------------------------------
// GEOJSON POLYGON PARSING
// ----------------------------------------------------

private fun parsePolygon(coordinates: JSONArray): WardPolygon? {
    if (coordinates.length() == 0) return null

    val outerArray = coordinates.optJSONArray(0) ?: return null
    val outer = parseRing(outerArray)

    if (outer.size < 3) return null

    val holes = mutableListOf<List<LatLng>>()

    for (i in 1 until coordinates.length()) {
        val holeArray = coordinates.optJSONArray(i) ?: continue
        val hole = parseRing(holeArray)
        if (hole.size >= 3) holes.add(hole)
    }

    return WardPolygon(outer, holes)
}

private fun parseRing(ring: JSONArray): List<LatLng> {
    val points = mutableListOf<LatLng>()

    for (i in 0 until ring.length()) {
        val pair = ring.optJSONArray(i) ?: continue

        if (pair.length() >= 2) {
            val longitude = pair.optDouble(0)
            val latitude = pair.optDouble(1)

            if (
                longitude.isFinite() &&
                latitude.isFinite() &&
                longitude in -180.0..180.0 &&
                latitude in -90.0..90.0
            ) {
                points.add(LatLng(latitude, longitude))
            }
        }
    }

    return points
}

// ----------------------------------------------------
// JSON PROPERTY HELPER
// ----------------------------------------------------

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

private fun activeWardCode(ward: WardShape?): String? = ward?.code
