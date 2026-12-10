package com.mymusic.app.ui.components

import android.graphics.BitmapFactory
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Download
import androidx.compose.material.icons.rounded.GraphicEq
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.palette.graphics.Palette
import coil.compose.AsyncImage
import com.mymusic.app.model.AppSettings
import com.mymusic.app.model.CollectionMetadata
import com.mymusic.app.model.ResourceKind
import com.mymusic.app.model.TrackStatus
import com.mymusic.app.ui.theme.BgCard
import com.mymusic.app.ui.theme.BgElevated
import com.mymusic.app.ui.theme.BorderSubtle
import com.mymusic.app.ui.theme.EmeraldBright
import com.mymusic.app.ui.theme.EmeraldPrimary
import com.mymusic.app.ui.theme.MintAccent
import com.mymusic.app.ui.theme.StatusAmber
import com.mymusic.app.ui.theme.StatusBlue
import com.mymusic.app.ui.theme.StatusPurple
import com.mymusic.app.ui.theme.StatusRed
import com.mymusic.app.ui.theme.StatusTeal
import com.mymusic.app.ui.theme.TextMuted
import com.mymusic.app.ui.theme.TextPrimary
import com.mymusic.app.ui.theme.TextSecondary

fun extractDominantAccent(coverBytes: ByteArray?): Color {
    if (coverBytes == null || coverBytes.isEmpty()) return EmeraldPrimary
    return runCatching {
        val bmp = BitmapFactory.decodeByteArray(coverBytes, 0, coverBytes.size) ?: return EmeraldPrimary
        val palette = Palette.from(bmp).generate()
        val rgb = palette.getVibrantColor(
            palette.getDominantColor(0xFF1DB954.toInt()),
        )
        bmp.recycle()
        Color(rgb)
    }.getOrDefault(EmeraldPrimary)
}

fun formatTotalDuration(totalMs: Long): String {
    val totalSec = (totalMs / 1000L).coerceAtLeast(0L)
    val hours = totalSec / 3600L
    val minutes = (totalSec % 3600L) / 60L
    val seconds = totalSec % 60L
    return when {
        hours > 0 -> "${hours}h ${minutes}m"
        minutes > 0 -> "${minutes}m ${seconds.toString().padStart(2, '0')}s"
        else -> "${seconds}s"
    }
}

fun formatTrackDuration(durationMs: Long): String {
    val totalSec = (durationMs / 1000L).coerceAtLeast(0L)
    val min = totalSec / 60L
    val sec = totalSec % 60L
    return "$min:${sec.toString().padStart(2, '0')}"
}

@Composable
fun CollectionPreviewCard(
    collection: CollectionMetadata?,
    coverBytes: ByteArray?,
    settings: AppSettings,
    isLoading: Boolean,
    loadingMessage: String,
    errorMessage: String?,
    isBusyDownloading: Boolean,
    finishedCount: Int,
    totalCount: Int,
    onDownloadClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val accent = remember(coverBytes, errorMessage) {
        if (errorMessage != null) StatusRed else extractDominantAccent(coverBytes)
    }

    val shape = RoundedCornerShape(16.dp)
    Box(
        modifier = modifier
            .fillMaxWidth()
            .clip(shape)
            .background(
                brush = Brush.linearGradient(
                    colors = listOf(Color(0xFF181B22), Color(0xFF12141A)),
                ),
            )
            .background(
                brush = Brush.radialGradient(
                    colors = listOf(accent.copy(alpha = 0.24f), Color.Transparent),
                    center = Offset(140f, 120f),
                    radius = 520f,
                ),
            )
            .border(1.dp, BorderSubtle, shape)
            .padding(14.dp),
    ) {
        Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(14.dp),
            ) {
                Box(
                    modifier = Modifier
                        .size(84.dp)
                        .clip(RoundedCornerShape(12.dp))
                        .background(BgElevated)
                        .border(1.dp, Color.White.copy(alpha = 0.09f), RoundedCornerShape(12.dp)),
                    contentAlignment = Alignment.Center,
                ) {
                    if (collection?.coverUrl != null || coverBytes != null) {
                        AsyncImage(
                            model = coverBytes ?: collection?.coverUrl,
                            contentDescription = collection?.name ?: "Cover",
                            contentScale = ContentScale.Crop,
                            modifier = Modifier.fillMaxSize(),
                        )
                    } else {
                        Icon(
                            imageVector = Icons.Rounded.GraphicEq,
                            contentDescription = null,
                            tint = MintAccent,
                            modifier = Modifier.size(34.dp),
                        )
                    }
                }

                Column(
                    modifier = Modifier.weight(1f),
                    verticalArrangement = Arrangement.spacedBy(4.dp),
                ) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        val badgeLabel = when {
                            isLoading -> "LOADING"
                            errorMessage != null -> "ERROR"
                            collection != null -> collection.kind.name
                            else -> "SPOTIFY"
                        }
                        Surface(
                            color = Color.White.copy(alpha = 0.10f),
                            shape = RoundedCornerShape(8.dp),
                            border = BorderStroke(1.dp, Color.White.copy(alpha = 0.12f)),
                        ) {
                            Text(
                                text = badgeLabel,
                                color = TextPrimary,
                                fontSize = 10.sp,
                                fontWeight = FontWeight.Bold,
                                modifier = Modifier.padding(horizontal = 7.dp, vertical = 2.dp),
                            )
                        }

                        val stateText = when {
                            isLoading -> "Connecting..."
                            errorMessage != null -> "Could not load"
                            isBusyDownloading -> "Downloading..."
                            collection != null -> "Preview · Ready"
                            else -> "Idle"
                        }
                        Text(text = stateText, color = TextMuted, fontSize = 11.sp)
                    }

                    val titleText = when {
                        isLoading -> loadingMessage
                        errorMessage != null -> "Unable to load Spotify item"
                        collection != null -> collection.name
                        else -> "No link loaded yet"
                    }
                    Text(
                        text = titleText,
                        color = Color.White,
                        fontSize = 17.sp,
                        fontWeight = FontWeight.Bold,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )

                    val subtitleText = when {
                        errorMessage != null -> errorMessage
                        collection != null -> {
                            val kindWord = when (collection.kind) {
                                ResourceKind.PLAYLIST -> "Playlist"
                                ResourceKind.ALBUM -> "Album"
                                ResourceKind.TRACK -> "Track"
                            }
                            val totalMs = collection.tracks.sumOf { it.durationMs }
                            "$kindWord by ${collection.ownerOrArtist} · ${collection.tracks.size} tracks · ${formatTotalDuration(totalMs)}"
                        }
                        else -> "Tempel link Spotify lalu tekan Preview atau Download."
                    }
                    Text(
                        text = subtitleText,
                        color = TextSecondary,
                        fontSize = 12.sp,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                    )

                    if (collection != null) {
                        val fmtText = if (settings.audioFormat.isLossless) {
                            settings.audioFormat.extension.uppercase()
                        } else {
                            "${settings.audioFormat.extension.uppercase()} · ${settings.bitrateKbps} kbps"
                        }
                        Text(
                            text = "Output: $fmtText · Music/MyMusic",
                            color = TextMuted,
                            fontSize = 11.sp,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                    }
                }
            }

            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                val fraction = if (totalCount > 0) finishedCount.toFloat() / totalCount.toFloat() else 0f
                LinearProgressIndicator(
                    progress = { fraction },
                    modifier = Modifier
                        .weight(1f)
                        .height(6.dp)
                        .clip(CircleShape),
                    color = EmeraldBright,
                    trackColor = Color.White.copy(alpha = 0.10f),
                )

                Text(
                    text = "$finishedCount / $totalCount",
                    color = TextMuted,
                    fontSize = 11.sp,
                )

                if (collection != null && !isBusyDownloading && !isLoading && collection.tracks.isNotEmpty()) {
                    Button(
                        onClick = onDownloadClick,
                        shape = RoundedCornerShape(18.dp),
                        colors = ButtonDefaults.buttonColors(
                            containerColor = Color.White,
                            contentColor = Color(0xFF0B0C10),
                        ),
                        contentPadding = PaddingValues(horizontal = 14.dp, vertical = 6.dp),
                        modifier = Modifier.height(34.dp),
                    ) {
                        Icon(
                            imageVector = Icons.Rounded.Download,
                            contentDescription = null,
                            modifier = Modifier.size(16.dp),
                        )
                        Spacer(Modifier.width(4.dp))
                        Text("Download", fontSize = 12.sp, fontWeight = FontWeight.Bold)
                    }
                }
            }
        }
    }
}

@Composable
fun StatusPill(status: TrackStatus, modifier: Modifier = Modifier) {
    val color = when (status) {
        TrackStatus.READY, TrackStatus.QUEUED -> TextMuted
        TrackStatus.DOWNLOADING -> StatusBlue
        TrackStatus.CONVERTING -> StatusAmber
        TrackStatus.TAGGING -> StatusPurple
        TrackStatus.DONE -> EmeraldBright
        TrackStatus.SKIPPED -> StatusTeal
        TrackStatus.FAILED -> StatusRed
        TrackStatus.CANCELLED -> Color(0xFF71717A)
    }

    Surface(
        modifier = modifier,
        color = color.copy(alpha = 0.14f),
        shape = RoundedCornerShape(12.dp),
        border = BorderStroke(1.dp, color.copy(alpha = 0.34f)),
    ) {
        Text(
            text = status.label,
            color = color,
            fontSize = 11.sp,
            fontWeight = FontWeight.SemiBold,
            modifier = Modifier.padding(horizontal = 10.dp, vertical = 4.dp),
        )
    }
}
