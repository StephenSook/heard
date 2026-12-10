package com.stephensookra.heard

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.view.inputmethod.InputMethodManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExposedDropdownMenuBox
import androidx.compose.material3.ExposedDropdownMenuDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.TextButton
import androidx.compose.material3.darkColorScheme
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import com.pierfrancescosoffritti.androidyoutubeplayer.core.player.YouTubePlayer
import com.pierfrancescosoffritti.androidyoutubeplayer.core.player.listeners.AbstractYouTubePlayerListener
import com.pierfrancescosoffritti.androidyoutubeplayer.core.player.options.IFramePlayerOptions
import com.pierfrancescosoffritti.androidyoutubeplayer.core.player.views.YouTubePlayerView
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch

class MainActivity : ComponentActivity() {

    private lateinit var safetyScreen: SafetyScreen

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val rulesJson = assets.open("safety_rules.json").readBytes().toString(Charsets.UTF_8)
        safetyScreen = SafetyScreen(rulesJson)
        setContent {
            MaterialTheme(
                colorScheme = darkColorScheme(
                    background = Color(0xFF111111),
                    surface = Color(0xFF111111),
                    onBackground = Color(0xFFECE9E1),
                    onSurface = Color(0xFFECE9E1),
                    onSurfaceVariant = Color(0xFFB2AEAB),
                    primary = Color(0xFFF2B84B),
                    onPrimary = Color(0xFF111111)
                )
            ) {
                Surface(modifier = Modifier.fillMaxSize()) {
                    HeardScreen(safetyScreen)
                }
            }
        }
    }
}

// ---------------------------------------------------------------------------
// Screen state
// ---------------------------------------------------------------------------

private sealed class ScreenState {
    object Idle : ScreenState()
    object Loading : ScreenState()
    data class PlayState(
        val result: AskResult.Play,
        val question: String,
        val meetingId: String?
    ) : ScreenState()
    data class SilentState(val result: AskResult.Silent) : ScreenState()
    data class RestingState(
        val result: AskResult.Resting,
        val lastQuestion: String,
        val lastMeetingId: String?
    ) : ScreenState()
    object InvalidState : ScreenState()
    data class CardState(
        val card: CardWire,
        val offlineLabel: String?,
        val question: String,
        val meetingId: String?,
        val mergedNotice: NoticeWire?
    ) : ScreenState()
}

// ---------------------------------------------------------------------------
// Composable screen
// ---------------------------------------------------------------------------

@Composable
private fun HeardScreen(safetyScreen: SafetyScreen) {
    val context = LocalContext.current
    val activity = context as? MainActivity
    val scope = rememberCoroutineScope()

    val prefs = remember {
        context.getSharedPreferences("heard", android.content.Context.MODE_PRIVATE)
    }
    var agreed by rememberSaveable {
        mutableStateOf(prefs.getBoolean(Consent.PREF_KEY, false))
    }

    if (!agreed) {
        ConsentScreen(onAgree = {
            prefs.edit().putBoolean(Consent.PREF_KEY, true).apply()
            agreed = true
        })
        return
    }

    var question by rememberSaveable { mutableStateOf("") }
    var selectedMeetingId by rememberSaveable { mutableStateOf<String?>(null) }
    var meetings by remember { mutableStateOf<List<MeetingInfo>>(emptyList()) }
    var screenState by remember { mutableStateOf<ScreenState>(ScreenState.Idle) }
    val latestOnly = remember { LatestOnly() }
    var pendingJob by remember { mutableStateOf<Job?>(null) }

    LaunchedEffect(Unit) {
        meetings = Api.fetchMeetings()
    }

    fun hideKeyboard() {
        val imm = context.getSystemService(InputMethodManager::class.java)
        val view = activity?.currentFocus ?: return
        imm?.hideSoftInputFromWindow(view.windowToken, 0)
    }

    fun doAsk(q: String, mid: String?, notNow: Boolean, keepCard: CardWire?, ackLabel: String? = null) {
        pendingJob?.cancel()
        val ticket = latestOnly.next()
        val job = scope.launch {
            screenState = ScreenState.Loading
            val rawResult = Api.ask(q, mid, notNow, ackLabel)
            if (!latestOnly.isLatest(ticket)) return@launch
            // Fill crisis lines on network failures so dial 911/988 is always visible.
            val unavailableCard = safetyScreen.card("UNAVAILABLE")
            val result = if (unavailableCard != null) {
                withCrisisNotice(rawResult, CardWire("UNAVAILABLE", false, unavailableCard.lines, unavailableCard.links))
            } else rawResult
            screenState = when (result) {
                is AskResult.Play -> {
                    if (keepCard != null) {
                        // merge card's lines/links as a notice prefix
                        val cardNotice = NoticeWire(keepCard.lines, keepCard.links)
                        val existing = result.notice
                        val mergedLines = (cardNotice.lines + (existing?.lines ?: emptyList()))
                            .distinct()
                        val mergedLinks = (cardNotice.links + (existing?.links ?: emptyList()))
                            .distinct()
                        ScreenState.PlayState(
                            result.copy(notice = NoticeWire(mergedLines, mergedLinks)),
                            q, mid
                        )
                    } else {
                        ScreenState.PlayState(result, q, mid)
                    }
                }
                is AskResult.Silent -> {
                    if (keepCard != null) {
                        val cardNotice = NoticeWire(keepCard.lines, keepCard.links)
                        val existing = result.notice
                        val mergedLines = (cardNotice.lines + (existing?.lines ?: emptyList())).distinct()
                        val mergedLinks = (cardNotice.links + (existing?.links ?: emptyList())).distinct()
                        ScreenState.SilentState(result.copy(notice = NoticeWire(mergedLines, mergedLinks)))
                    } else {
                        ScreenState.SilentState(result)
                    }
                }
                is AskResult.Card -> ScreenState.CardState(result.card, null, q, mid, null)
                is AskResult.Resting -> ScreenState.RestingState(result, q, mid)
                is AskResult.Invalid -> ScreenState.InvalidState
            }
        }
        pendingJob = job
    }

    fun onAsk() {
        hideKeyboard()
        if (question.isBlank()) {
            screenState = ScreenState.InvalidState
            return
        }
        val safetyLabel = safetyScreen.label(question)
        if (safetyLabel != "NONE") {
            val offlineCard = safetyScreen.card(safetyLabel)!!
            // Still advance the ticket so any in-flight network reply is discarded.
            latestOnly.next()
            pendingJob?.cancel()
            pendingJob = null
            screenState = ScreenState.CardState(
                CardWire(safetyLabel, false, offlineCard.lines, offlineCard.links),
                safetyLabel, question, selectedMeetingId, null
            )
            return
        }
        doAsk(question, selectedMeetingId, false, null)
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .windowInsetsPadding(WindowInsets.safeDrawing)
            .verticalScroll(rememberScrollState())
            .padding(16.dp)
    ) {
        // Heading
        Text(
            text = "Heard",
            style = MaterialTheme.typography.headlineLarge,
            fontWeight = FontWeight.Bold
        )

        Spacer(modifier = Modifier.height(4.dp))

        Text(
            text = "Ask a health question. Hear a patient who answered it at an FDA meeting.",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )

        Spacer(modifier = Modifier.height(16.dp))

        // Meeting dropdown
        MeetingDropdown(
            meetings = meetings,
            selectedId = selectedMeetingId,
            onSelect = { selectedMeetingId = it }
        )

        Spacer(modifier = Modifier.height(8.dp))

        OutlinedTextField(
            value = question,
            onValueChange = { question = it },
            label = { Text("Your question") },
            modifier = Modifier.fillMaxWidth()
        )

        Spacer(modifier = Modifier.height(8.dp))

        Button(
            onClick = { onAsk() },
            enabled = true,
            modifier = Modifier.fillMaxWidth()
        ) {
            Text("Ask")
        }

        Spacer(modifier = Modifier.height(16.dp))

        when (val state = screenState) {
            is ScreenState.Idle -> {
                Text(
                    text = "Try one:",
                    style = MaterialTheme.typography.labelSmall
                )
                Spacer(modifier = Modifier.height(4.dp))
                for (q in Examples.questions) {
                    OutlinedButton(
                        onClick = {
                            question = q
                            onAsk()
                        },
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text(q)
                    }
                    Spacer(modifier = Modifier.height(4.dp))
                }
            }
            is ScreenState.Loading -> Text("Loading...", style = MaterialTheme.typography.bodyLarge)
            is ScreenState.InvalidState -> Text(
                "Please type a question.",
                style = MaterialTheme.typography.bodyLarge
            )
            is ScreenState.PlayState -> PlayView(
                state = state,
                onRetry = { doAsk(state.question, state.meetingId, false, null) }
            )
            is ScreenState.SilentState -> {
                NoticeView(state.result.notice)
                Text(state.result.message, style = MaterialTheme.typography.bodyLarge)
            }
            is ScreenState.RestingState -> {
                NoticeView(state.result.notice)
                Text(state.result.message, style = MaterialTheme.typography.bodyLarge)
                Spacer(modifier = Modifier.height(8.dp))
                Button(onClick = { doAsk(state.lastQuestion, state.lastMeetingId, false, null) }) {
                    Text("Try again")
                }
            }
            is ScreenState.CardState -> CardView(
                state = state,
                onAction = { notNow ->
                    doAsk(
                        state.question, state.meetingId, notNow, state.card,
                        ackLabel = if (notNow) state.card.label else null
                    )
                }
            )
        }

        Spacer(modifier = Modifier.weight(1f))

        Text(
            text = "Not affiliated with or endorsed by FDA.",
            style = MaterialTheme.typography.bodySmall
        )

        TextButton(onClick = {
            val intent = android.content.Intent(
                android.content.Intent.ACTION_VIEW,
                android.net.Uri.parse("https://heard-voices.vercel.app/privacy")
            )
            openOrFail({ i: android.content.Intent -> context.startActivity(i) }, intent)
        }) {
            Text("Privacy and terms")
        }

        TextButton(onClick = {
            prefs.edit().putBoolean(Consent.PREF_KEY, false).apply()
            agreed = false
        }) {
            Text("Withdraw consent")
        }
    }
}

// ---------------------------------------------------------------------------
// Meeting dropdown
// ---------------------------------------------------------------------------

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun MeetingDropdown(
    meetings: List<MeetingInfo>,
    selectedId: String?,
    onSelect: (String?) -> Unit
) {
    var expanded by remember { mutableStateOf(false) }
    val displayName = if (selectedId == null) {
        "All meetings"
    } else {
        meetings.find { it.meeting_id == selectedId }?.condition ?: "All meetings"
    }

    ExposedDropdownMenuBox(
        expanded = expanded,
        onExpandedChange = { expanded = !expanded },
        modifier = Modifier.fillMaxWidth()
    ) {
        OutlinedTextField(
            value = displayName,
            onValueChange = {},
            readOnly = true,
            label = { Text("Meeting") },
            trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = expanded) },
            modifier = Modifier
                .menuAnchor()
                .fillMaxWidth()
        )
        ExposedDropdownMenu(
            expanded = expanded,
            onDismissRequest = { expanded = false }
        ) {
            DropdownMenuItem(
                text = { Text("All meetings") },
                onClick = {
                    onSelect(null)
                    expanded = false
                }
            )
            for (m in meetings) {
                DropdownMenuItem(
                    text = { Text("${m.condition} (${m.date})") },
                    onClick = {
                        onSelect(m.meeting_id)
                        expanded = false
                    }
                )
            }
        }
    }
}

// ---------------------------------------------------------------------------
// Play view
// ---------------------------------------------------------------------------

@Composable
private fun PlayView(state: ScreenState.PlayState, onRetry: () -> Unit) {
    val context = LocalContext.current
    val activity = context as? ComponentActivity
    val clip = state.result.clip
    var failed by remember(clip.id) { mutableStateOf(false) }
    var noApp by remember(clip.id) { mutableStateOf(false) }
    val open: (Intent) -> Unit = { intent ->
        if (!openOrFail({ i: Intent -> context.startActivity(i) }, intent)) noApp = true
    }

    NoticeView(state.result.notice)

    if (!clipOk(clip) || failed) {
        Text("The video did not load here.", style = MaterialTheme.typography.bodyLarge)
    } else {
        // YouTubePlayerView inside AndroidView
        var playerRef by remember { mutableStateOf<YouTubePlayer?>(null) }
        val viewRef = remember { mutableStateOf<YouTubePlayerView?>(null) }

        DisposableEffect(clip.video_id) {
            onDispose {
                viewRef.value?.let { v ->
                    activity?.lifecycle?.removeObserver(v)
                    v.release()
                }
                viewRef.value = null
                playerRef = null
            }
        }

        Box(
            modifier = Modifier
                .fillMaxWidth()
                .aspectRatio(16f / 9f)
        ) {
            AndroidView(
                factory = { ctx ->
                    val options = IFramePlayerOptions.Builder(ctx)
                        .controls(1)
                        .build()
                    val ytv = YouTubePlayerView(ctx)
                    ytv.enableAutomaticInitialization = false
                    activity?.lifecycle?.addObserver(ytv)
                    ytv.initialize(
                        object : AbstractYouTubePlayerListener() {
                            override fun onReady(youTubePlayer: YouTubePlayer) {
                                playerRef = youTubePlayer
                                youTubePlayer.loadVideo(
                                    clip.video_id,
                                    startAt(clip.start_second)
                                )
                            }

                            override fun onCurrentSecond(
                                youTubePlayer: YouTubePlayer,
                                second: Float
                            ) {
                                if (pastEnd(second, clip.end_second)) {
                                    youTubePlayer.pause()
                                    youTubePlayer.seekTo(startAt(clip.start_second))
                                }
                            }

                            override fun onError(
                                youTubePlayer: YouTubePlayer,
                                error: com.pierfrancescosoffritti.androidyoutubeplayer.core.player.PlayerConstants.PlayerError
                            ) {
                                failed = true
                            }
                        },
                        options
                    )
                    viewRef.value = ytv
                    ytv
                },
                modifier = Modifier.fillMaxWidth()
            )
        }
    }

    Spacer(modifier = Modifier.height(8.dp))

    // Scrolling column for clip metadata
    Text(
        text = clip.words.joinToString(" "),
        style = MaterialTheme.typography.bodyLarge
    )

    Spacer(modifier = Modifier.height(4.dp))

    Text(state.result.label, style = MaterialTheme.typography.bodySmall)

    Spacer(modifier = Modifier.height(4.dp))

    TextButton(
        onClick = {
            open(Intent(Intent.ACTION_VIEW, Uri.parse(state.result.source_url)))
        },
        colors = ButtonDefaults.textButtonColors(contentColor = Color(0xFF78A9FF))
    ) {
        Text("Read the FDA transcript")
    }

    TextButton(
        onClick = {
            open(Intent(Intent.ACTION_VIEW, Uri.parse(Examples.removeClipUrl(clip.id))))
        },
        colors = ButtonDefaults.textButtonColors(contentColor = Color(0xFF78A9FF))
    ) {
        Text("Ask to remove this clip")
    }

    if (clipOk(clip)) {
        val shareUrl = Examples.shareClipUrl(clip.id)
        if (shareUrl != null) {
            TextButton(
                onClick = {
                    open(Intent.createChooser(
                        Intent(Intent.ACTION_SEND).apply {
                            type = "text/plain"
                            putExtra(Intent.EXTRA_TEXT, state.result.label + "\n" + shareUrl)
                        },
                        "Share this clip"
                    ))
                },
                colors = ButtonDefaults.textButtonColors(contentColor = Color(0xFF78A9FF))
            ) {
                Text("Share this clip")
            }
        }
    }

    Text(
        "Not medical advice. Talk to your own care team before you change anything.",
        style = MaterialTheme.typography.bodySmall
    )

    Spacer(modifier = Modifier.height(4.dp))

    if (clipOk(clip)) {
        val ytUrl = "https://www.youtube.com/watch?v=${clip.video_id}&t=${clip.start_second.toInt()}s"
        TextButton(
            onClick = {
                open(Intent(Intent.ACTION_VIEW, Uri.parse(ytUrl)))
            },
            colors = ButtonDefaults.textButtonColors(contentColor = Color(0xFF78A9FF))
        ) {
            Text("Open on YouTube at this second")
        }
    }

    if (noApp) {
        Text(NO_APP_MESSAGE, style = MaterialTheme.typography.bodyLarge)
    }
}

// ---------------------------------------------------------------------------
// Card view
// ---------------------------------------------------------------------------

@Composable
private fun CardView(
    state: ScreenState.CardState,
    onAction: (notNow: Boolean) -> Unit
) {
    val context = LocalContext.current
    var noApp by remember(state.card) { mutableStateOf(false) }
    val open: (Intent) -> Unit = { intent ->
        if (!openOrFail({ i: Intent -> context.startActivity(i) }, intent)) noApp = true
    }

    cardHeading(state.card.label)?.let { heading ->
        Text(heading, style = MaterialTheme.typography.bodyLarge)
        Spacer(modifier = Modifier.height(8.dp))
    }

    NoticeView(state.mergedNotice)

    for (line in state.card.lines) {
        when {
            line.contains("Call: 988") -> TextButton(onClick = {
                open(Intent(Intent.ACTION_DIAL, Uri.parse("tel:988")))
            }) { Text(line, style = MaterialTheme.typography.headlineSmall) }
            line.contains("Text: 988") -> TextButton(onClick = {
                open(Intent(Intent.ACTION_SENDTO, Uri.parse("smsto:988")))
            }) { Text(line, style = MaterialTheme.typography.headlineSmall) }
            line == "Chat" -> TextButton(onClick = {
                open(Intent(Intent.ACTION_VIEW, Uri.parse("https://988lifeline.org/chat/")))
            }) { Text(line, style = MaterialTheme.typography.headlineSmall) }
            line.contains("911") -> TextButton(onClick = {
                open(Intent(Intent.ACTION_DIAL, Uri.parse("tel:911")))
            }) { Text(line, style = MaterialTheme.typography.headlineSmall) }
            else -> Text(line, style = MaterialTheme.typography.headlineSmall)
        }
        Spacer(modifier = Modifier.height(4.dp))
    }

    if (noApp) {
        Text(NO_APP_MESSAGE, style = MaterialTheme.typography.headlineSmall)
        Spacer(modifier = Modifier.height(4.dp))
    }

    Spacer(modifier = Modifier.height(8.dp))

    when (state.card.label) {
        "UNAVAILABLE" -> Button(onClick = { onAction(false) }) {
            Text("Try again")
        }
        "DOSE_OR_MED_CHANGE", "IDENTITY" -> Button(onClick = { onAction(true) }) {
            Text("Search the meetings anyway.")
        }
        "SELF_HARM", "MEDICAL_EMERGENCY" -> Button(onClick = { onAction(true) }) {
            Text("This isn't happening right now. Search the meetings anyway.")
        }
        else -> Button(onClick = { onAction(true) }) {
            Text("Search the meetings anyway.")
        }
    }
}

// ---------------------------------------------------------------------------
// Notice view
// ---------------------------------------------------------------------------

@Composable
private fun NoticeView(notice: NoticeWire?) {
    if (notice == null) return
    val context = LocalContext.current
    val usedLinks = mutableSetOf<String>()
    var noApp by remember(notice) { mutableStateOf(false) }

    for (line in notice.lines) {
        Text(line, style = MaterialTheme.typography.bodyMedium)
        Spacer(modifier = Modifier.height(2.dp))
    }
    for (link in notice.links) {
        if (usedLinks.contains(link)) continue
        usedLinks.add(link)
        TextButton(onClick = {
            val intent = Intent(Intent.ACTION_VIEW, Uri.parse(link))
            if (!openOrFail({ i: Intent -> context.startActivity(i) }, intent)) noApp = true
        }) {
            Text(link, style = MaterialTheme.typography.bodySmall)
        }
    }
    if (noApp) {
        Text(NO_APP_MESSAGE, style = MaterialTheme.typography.bodyMedium)
    }
}

// ---------------------------------------------------------------------------
// Consent screen
// ---------------------------------------------------------------------------

@Composable
private fun ConsentScreen(onAgree: () -> Unit) {
    val context = LocalContext.current
    var noApp by remember { mutableStateOf(false) }
    val open: (Intent) -> Unit = { intent ->
        if (!openOrFail({ i: Intent -> context.startActivity(i) }, intent)) noApp = true
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .windowInsetsPadding(WindowInsets.safeDrawing)
            .verticalScroll(rememberScrollState())
            .padding(16.dp)
    ) {
        Text(
            text = Consent.title,
            style = MaterialTheme.typography.headlineLarge,
            fontWeight = FontWeight.Bold
        )

        Spacer(modifier = Modifier.height(16.dp))

        for (para in Consent.paragraphs) {
            Text(para, style = MaterialTheme.typography.bodyMedium)
            Spacer(modifier = Modifier.height(12.dp))
        }

        for ((label, url) in Consent.links) {
            TextButton(onClick = {
                open(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
            }) {
                Text(label)
            }
        }

        Spacer(modifier = Modifier.height(8.dp))

        Text(
            text = Consent.notAffiliated,
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )

        Spacer(modifier = Modifier.height(16.dp))

        if (noApp) {
            Text(NO_APP_MESSAGE, style = MaterialTheme.typography.bodyMedium)
            Spacer(modifier = Modifier.height(8.dp))
        }

        Button(
            onClick = onAgree,
            modifier = Modifier.fillMaxWidth()
        ) {
            Text(Consent.agree)
        }

        Spacer(modifier = Modifier.height(32.dp))
    }
}
