package com.mymusic.app.ui.screens

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.mymusic.app.data.SettingsRepository
import com.mymusic.app.engine.NamingHelper
import com.mymusic.app.model.AppSettings
import com.mymusic.app.model.AudioFormat
import com.mymusic.app.model.FilenamePattern
import com.mymusic.app.model.TrackMetadata
import com.mymusic.app.ui.theme.BgCard
import com.mymusic.app.ui.theme.BgElevated
import com.mymusic.app.ui.theme.BorderSubtle
import com.mymusic.app.ui.theme.EmeraldBright
import com.mymusic.app.ui.theme.EmeraldPrimary
import com.mymusic.app.ui.theme.TextMuted
import com.mymusic.app.ui.theme.TextPrimary

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun SettingsScreen(
    currentSettings: AppSettings,
    savedMessage: String,
    engineVersion: String,
    isUpdatingEngine: Boolean,
    engineUpdateMessage: String,
    onSave: (AppSettings) -> Unit,
    onUpdateEngine: () -> Unit,
    modifier: Modifier = Modifier,
) {
    var draft by remember(currentSettings) { mutableStateOf(currentSettings) }
    var showSecret by remember { mutableStateOf(false) }

    val previewTrack = remember {
        TrackMetadata(
            spotifyId = "preview",
            title = "Midnight City",
            artists = listOf("M83"),
            album = "Hurry Up, We're Dreaming",
            albumArtists = listOf("M83"),
            releaseYear = "2011",
            trackNumber = 1,
            totalTracks = 10,
            discNumber = 1,
            durationMs = 243000L,
        )
    }

    Column(
        modifier = modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        // Spotify API Card
        SettingsCard(title = "Spotify Web API (Optional)") {
            Text(
                text = "Gratis dari developer.spotify.com/dashboard. Halaman publik Spotify Embed tetap dipakai sebagai fallback otomatis.",
                color = TextMuted,
                fontSize = 11.sp,
            )
            Spacer(Modifier.height(6.dp))
            OutlinedTextField(
                value = draft.spotifyClientId,
                onValueChange = { draft = draft.copy(spotifyClientId = it) },
                label = { Text("Client ID", fontSize = 12.sp) },
                singleLine = true,
                colors = fieldColors(),
                shape = RoundedCornerShape(10.dp),
                modifier = Modifier.fillMaxWidth(),
            )
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                OutlinedTextField(
                    value = draft.spotifyClientSecret,
                    onValueChange = { draft = draft.copy(spotifyClientSecret = it) },
                    label = { Text("Client Secret", fontSize = 12.sp) },
                    singleLine = true,
                    visualTransformation = if (showSecret) VisualTransformation.None else PasswordVisualTransformation(),
                    colors = fieldColors(),
                    shape = RoundedCornerShape(10.dp),
                    modifier = Modifier.weight(1f),
                )
                OutlinedButton(
                    onClick = { showSecret = !showSecret },
                    shape = RoundedCornerShape(10.dp),
                    border = BorderStroke(1.dp, BorderSubtle),
                ) {
                    Text(if (showSecret) "Hide" else "Show", color = TextPrimary, fontSize = 12.sp)
                }
            }
        }

        // Audio Output Card
        SettingsCard(title = "Audio Format & Quality") {
            Text("Format", color = TextMuted, fontSize = 12.sp)
            FlowRow(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalArrangement = Arrangement.spacedBy(4.dp),
            ) {
                AudioFormat.entries.forEach { fmt ->
                    FilterChip(
                        selected = draft.audioFormat == fmt,
                        onClick = {
                            val sr = if (fmt == AudioFormat.OPUS) 48000 else draft.sampleRateHz
                            draft = draft.copy(audioFormat = fmt, sampleRateHz = sr)
                        },
                        label = { Text(fmt.displayName, fontSize = 12.sp) },
                        colors = chipColors(),
                    )
                }
            }

            if (!draft.audioFormat.isLossless) {
                Text("Bitrate", color = TextMuted, fontSize = 12.sp)
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    SettingsRepository.SUPPORTED_BITRATES.forEach { br ->
                        FilterChip(
                            selected = draft.bitrateKbps == br,
                            onClick = { draft = draft.copy(bitrateKbps = br) },
                            label = { Text("$br kbps", fontSize = 12.sp) },
                            colors = chipColors(),
                        )
                    }
                }
            } else {
                Text(
                    "Lossless container (pengaturan bitrate tidak berlaku)",
                    color = TextMuted,
                    fontSize = 11.sp,
                )
            }

            Text("Sample Rate", color = TextMuted, fontSize = 12.sp)
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                SettingsRepository.SUPPORTED_SAMPLE_RATES.forEach { sr ->
                    val enabled = draft.audioFormat != AudioFormat.OPUS || sr == 48000
                    FilterChip(
                        selected = draft.sampleRateHz == sr,
                        enabled = enabled,
                        onClick = { draft = draft.copy(sampleRateHz = sr) },
                        label = {
                            Text(if (sr == 44100) "44.1 kHz" else "48 kHz", fontSize = 12.sp)
                        },
                        colors = chipColors(),
                    )
                }
            }
        }

        // Naming & Storage Card
        SettingsCard(title = "Output & File Naming") {
            Text(
                text = "File otomatis tersimpan ke folder Music/MyMusic/ di perangkat.",
                color = TextMuted,
                fontSize = 11.sp,
            )
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                FilenamePattern.entries.forEach { pattern ->
                    FilterChip(
                        selected = draft.filenamePattern == pattern,
                        onClick = { draft = draft.copy(filenamePattern = pattern) },
                        label = { Text(pattern.label, fontSize = 12.sp) },
                        colors = chipColors(),
                    )
                }
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Text("Prefix nomor track (01.)", color = TextPrimary, fontSize = 13.sp)
                Switch(
                    checked = draft.includeTrackNumber,
                    onCheckedChange = { draft = draft.copy(includeTrackNumber = it) },
                    colors = SwitchDefaults.colors(checkedTrackColor = EmeraldPrimary),
                )
            }

            Text(
                text = NamingHelper.buildTrackFilename(previewTrack, draft),
                color = Color(0xFFD4D4D8),
                fontSize = 12.sp,
                fontFamily = FontFamily.Monospace,
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(8.dp))
                    .background(Color(0xFF0E1015))
                    .border(1.dp, BorderSubtle, RoundedCornerShape(8.dp))
                    .padding(horizontal = 12.dp, vertical = 8.dp),
            )
        }

        // Matching Card
        SettingsCard(title = "Matching") {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Column(modifier = Modifier.weight(1f)) {
                    Text("Closest duration fallback", color = TextPrimary, fontSize = 13.sp)
                    Text(
                        "Jika judul/artis ketat gagal, pilih durasi terdekat",
                        color = TextMuted,
                        fontSize = 11.sp,
                    )
                }
                Switch(
                    checked = draft.useClosestMatch,
                    onCheckedChange = { draft = draft.copy(useClosestMatch = it) },
                    colors = SwitchDefaults.colors(checkedTrackColor = EmeraldPrimary),
                )
            }
        }

        // Engine Card
        SettingsCard(title = "Audio Engine (yt-dlp)") {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Column(modifier = Modifier.weight(1f)) {
                    Text("Versi aktif: $engineVersion", color = TextPrimary, fontSize = 13.sp)
                    if (engineUpdateMessage.isNotBlank()) {
                        Text(engineUpdateMessage, color = TextMuted, fontSize = 11.sp)
                    } else {
                        Text(
                            "Perbarui jika YouTube mengubah proteksi streaming",
                            color = TextMuted,
                            fontSize = 11.sp,
                        )
                    }
                }
                OutlinedButton(
                    onClick = onUpdateEngine,
                    enabled = !isUpdatingEngine,
                    shape = RoundedCornerShape(10.dp),
                    border = BorderStroke(1.dp, BorderSubtle),
                ) {
                    Text(
                        text = if (isUpdatingEngine) "Updating..." else "Update Engine",
                        color = TextPrimary,
                        fontSize = 12.sp,
                    )
                }
            }
        }

        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Text(savedMessage, color = EmeraldBright, fontSize = 12.sp)
            Button(
                onClick = { onSave(draft) },
                shape = RoundedCornerShape(10.dp),
                colors = ButtonDefaults.buttonColors(
                    containerColor = EmeraldPrimary,
                    contentColor = Color(0xFF06130A),
                ),
            ) {
                Text("Save Settings", fontWeight = FontWeight.Bold)
            }
        }
    }
}

@Composable
private fun SettingsCard(
    title: String,
    content: @Composable () -> Unit,
) {
    Surface(
        color = BgCard,
        shape = RoundedCornerShape(14.dp),
        border = BorderStroke(1.dp, BorderSubtle),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(
            modifier = Modifier.padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Text(
                text = title,
                color = TextPrimary,
                fontSize = 14.sp,
                fontWeight = FontWeight.SemiBold,
            )
            content()
        }
    }
}

@Composable
private fun fieldColors() = OutlinedTextFieldDefaults.colors(
    focusedBorderColor = EmeraldPrimary,
    unfocusedBorderColor = Color.White.copy(alpha = 0.12f),
    focusedContainerColor = Color(0xFF0E1015),
    unfocusedContainerColor = Color(0xFF0E1015),
    focusedTextColor = TextPrimary,
    unfocusedTextColor = TextPrimary,
)

@Composable
private fun chipColors() = FilterChipDefaults.filterChipColors(
    containerColor = BgElevated,
    labelColor = TextMuted,
    selectedContainerColor = EmeraldPrimary.copy(alpha = 0.22f),
    selectedLabelColor = EmeraldBright,
)
