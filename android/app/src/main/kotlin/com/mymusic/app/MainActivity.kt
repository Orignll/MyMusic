package com.mymusic.app

import android.Manifest
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.mymusic.app.ui.AppTab
import com.mymusic.app.ui.MainUiState
import com.mymusic.app.ui.MainViewModel
import com.mymusic.app.ui.screens.DownloaderScreen
import com.mymusic.app.ui.screens.SettingsScreen
import com.mymusic.app.ui.theme.BgCanvas
import com.mymusic.app.ui.theme.BgCard
import com.mymusic.app.ui.theme.BgHeader
import com.mymusic.app.ui.theme.BorderSubtle
import com.mymusic.app.ui.theme.MyMusicTheme
import com.mymusic.app.ui.theme.StatusAmber
import com.mymusic.app.ui.theme.TextMuted
import com.mymusic.app.ui.theme.TextPrimary

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge(
            statusBarStyle = SystemBarStyle.dark(android.graphics.Color.parseColor("#0E1015")),
            navigationBarStyle = SystemBarStyle.dark(android.graphics.Color.parseColor("#0B0C10")),
        )
        setContent {
            MyMusicTheme {
                MyMusicAppRoot()
            }
        }
    }
}

@Composable
fun MyMusicAppRoot(vm: MainViewModel = viewModel()) {
    val state by vm.uiState.collectAsStateWithLifecycle()
    val context = LocalContext.current

    val permissionLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions(),
    ) { }

    LaunchedEffect(Unit) {
        val needed = mutableListOf<String>()
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
            ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) !=
            PackageManager.PERMISSION_GRANTED
        ) {
            needed += Manifest.permission.POST_NOTIFICATIONS
        }
        if (Build.VERSION.SDK_INT <= Build.VERSION_CODES.P &&
            ContextCompat.checkSelfPermission(context, Manifest.permission.WRITE_EXTERNAL_STORAGE) !=
            PackageManager.PERMISSION_GRANTED
        ) {
            needed += Manifest.permission.WRITE_EXTERNAL_STORAGE
        }
        if (needed.isNotEmpty()) {
            permissionLauncher.launch(needed.toTypedArray())
        }
    }

    MyMusicShell(
        state = state,
        onSelectTab = vm::selectTab,
        onUrlChange = vm::updateUrlInput,
        onPreview = vm::previewFromInput,
        onDownload = vm::enqueueOrDownload,
        onStartPreviewed = vm::startPreviewedDownload,
        onStop = vm::stopDownloads,
        onClearQueue = vm::clearQueue,
        onToggleLogs = vm::toggleLogs,
        onTrackLongPress = vm::enterOrToggleSelectionOnLongPress,
        onToggleTrackSelection = vm::toggleTrackSelection,
        onSelectAllTracks = vm::selectAllTracks,
        onClearTrackSelection = vm::clearTrackSelection,
        onExitSelectionMode = vm::exitSelectionMode,
        onDownloadSingleTrack = vm::downloadSingleTrack,
        onDownloadSelectedTracks = vm::downloadSelectedTracks,
        onSaveSettings = vm::saveSettings,
        onUpdateEngine = vm::updateYtDlpEngine,
    )
}

@Composable
fun MyMusicShell(
    state: MainUiState,
    onSelectTab: (AppTab) -> Unit,
    onUrlChange: (String) -> Unit,
    onPreview: () -> Unit,
    onDownload: () -> Unit,
    onStartPreviewed: () -> Unit,
    onStop: () -> Unit,
    onClearQueue: () -> Unit,
    onToggleLogs: () -> Unit,
    onTrackLongPress: (Int) -> Unit,
    onToggleTrackSelection: (Int) -> Unit,
    onSelectAllTracks: () -> Unit,
    onClearTrackSelection: () -> Unit,
    onExitSelectionMode: () -> Unit,
    onDownloadSingleTrack: (Int) -> Unit,
    onDownloadSelectedTracks: () -> Unit,
    onSaveSettings: (com.mymusic.app.model.AppSettings) -> Unit,
    onUpdateEngine: () -> Unit,
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(BgCanvas)
            .safeDrawingPadding(),
    ) {
        // Header bar matching desktop design + minimalist API dot
        Column(modifier = Modifier.background(BgHeader)) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 16.dp, vertical = 12.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Image(
                    painter = painterResource(R.drawable.ic_launcher_foreground),
                    contentDescription = "MyMusic Logo",
                    modifier = Modifier
                        .size(34.dp)
                        .clip(RoundedCornerShape(9.dp))
                        .background(Color(0xFF171B24)),
                )
                Spacer(Modifier.width(10.dp))
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = "MyMusic",
                        color = TextPrimary,
                        fontSize = 17.sp,
                        fontWeight = FontWeight.Bold,
                    )
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(5.dp),
                    ) {
                        Box(
                            modifier = Modifier
                                .size(7.dp)
                                .clip(CircleShape)
                                .background(
                                    if (state.apiConfigured) Color(0xFF22C55E) else StatusAmber,
                                ),
                        )
                        Text(
                            text = if (state.apiConfigured) "Spotify API" else "Embed Mode",
                            color = TextMuted,
                            fontSize = 11.sp,
                        )
                    }
                }

                // Segmented Navigation Pill
                Surface(
                    color = BgCard,
                    shape = RoundedCornerShape(16.dp),
                    border = BorderStroke(1.dp, BorderSubtle),
                ) {
                    Row(modifier = Modifier.padding(3.dp)) {
                        NavSegmentItem(
                            label = "Downloader",
                            selected = state.activeTab == AppTab.DOWNLOADER,
                            onClick = { onSelectTab(AppTab.DOWNLOADER) },
                        )
                        NavSegmentItem(
                            label = "Settings",
                            selected = state.activeTab == AppTab.SETTINGS,
                            onClick = { onSelectTab(AppTab.SETTINGS) },
                        )
                    }
                }
            }
            HorizontalDivider(color = Color.White.copy(alpha = 0.06f))
        }

        when (state.activeTab) {
            AppTab.DOWNLOADER -> DownloaderScreen(
                state = state,
                onUrlChange = onUrlChange,
                onPreview = onPreview,
                onDownload = onDownload,
                onStartPreviewed = onStartPreviewed,
                onStop = onStop,
                onClearQueue = onClearQueue,
                onToggleLogs = onToggleLogs,
                onTrackLongPress = onTrackLongPress,
                onToggleTrackSelection = onToggleTrackSelection,
                onSelectAllTracks = onSelectAllTracks,
                onClearTrackSelection = onClearTrackSelection,
                onExitSelectionMode = onExitSelectionMode,
                onDownloadSingleTrack = onDownloadSingleTrack,
                onDownloadSelectedTracks = onDownloadSelectedTracks,
                modifier = Modifier.weight(1f),
            )
            AppTab.SETTINGS -> SettingsScreen(
                currentSettings = state.settings,
                savedMessage = state.settingsSavedMessage,
                engineVersion = state.engineVersion,
                isUpdatingEngine = state.isUpdatingEngine,
                engineUpdateMessage = state.engineUpdateMessage,
                onSave = onSaveSettings,
                onUpdateEngine = onUpdateEngine,
                modifier = Modifier.weight(1f),
            )
        }
    }
}

@Composable
private fun NavSegmentItem(
    label: String,
    selected: Boolean,
    onClick: () -> Unit,
) {
    Box(
        modifier = Modifier
            .clip(RoundedCornerShape(13.dp))
            .background(if (selected) Color(0xFF252936) else Color.Transparent)
            .clickable(onClick = onClick)
            .padding(horizontal = 12.dp, vertical = 6.dp),
        contentAlignment = Alignment.Center,
    ) {
        Text(
            text = label,
            color = if (selected) Color.White else TextMuted,
            fontSize = 12.sp,
            fontWeight = FontWeight.SemiBold,
        )
    }
}

@Preview(showBackground = true)
@Composable
fun MyMusicShellPreview() {
    MyMusicTheme {
        MyMusicShell(
            state = MainUiState(),
            onSelectTab = {},
            onUrlChange = {},
            onPreview = {},
            onDownload = {},
            onStartPreviewed = {},
            onStop = {},
            onClearQueue = {},
            onToggleLogs = {},
            onTrackLongPress = {},
            onToggleTrackSelection = {},
            onSelectAllTracks = {},
            onClearTrackSelection = {},
            onExitSelectionMode = {},
            onDownloadSingleTrack = {},
            onDownloadSelectedTracks = {},
            onSaveSettings = {},
            onUpdateEngine = {},
        )
    }
}
