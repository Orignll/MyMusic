package com.mymusic.app.ui.screens

import androidx.activity.compose.BackHandler
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.animation.expandHorizontally
import androidx.compose.animation.expandVertically
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.shrinkHorizontally
import androidx.compose.animation.shrinkVertically
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material.icons.rounded.Download
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.mymusic.app.model.TrackStatus
import com.mymusic.app.model.TrackUiItem
import com.mymusic.app.ui.MainUiState
import com.mymusic.app.ui.TrackSelectionHelper
import com.mymusic.app.ui.components.CollectionPreviewCard
import com.mymusic.app.ui.components.StatusPill
import com.mymusic.app.ui.components.formatTrackDuration
import com.mymusic.app.ui.theme.BgCard
import com.mymusic.app.ui.theme.BgElevated
import com.mymusic.app.ui.theme.BorderSubtle
import com.mymusic.app.ui.theme.EmeraldBright
import com.mymusic.app.ui.theme.EmeraldPrimary
import com.mymusic.app.ui.theme.MintAccent
import com.mymusic.app.ui.theme.StatusRed
import com.mymusic.app.ui.theme.TextMuted
import com.mymusic.app.ui.theme.TextPrimary
import com.mymusic.app.ui.theme.TextSecondary

@Composable
fun DownloaderScreen(
    state: MainUiState,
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
    modifier: Modifier = Modifier,
) {
    BackHandler(enabled = state.isSelectionMode) {
        onExitSelectionMode()
    }
    Column(
        modifier = modifier
            .fillMaxSize()
            .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        // Input Card
        Surface(
            color = BgCard,
            shape = RoundedCornerShape(14.dp),
            border = BorderStroke(1.dp, BorderSubtle),
        ) {
            Column(
                modifier = Modifier.padding(14.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        text = "Spotify Link or URI",
                        color = TextPrimary,
                        fontSize = 13.sp,
                        fontWeight = FontWeight.SemiBold,
                    )
                    Text(
                        text = "Playlist, album, track",
                        color = TextMuted,
                        fontSize = 11.sp,
                    )
                }

                OutlinedTextField(
                    value = state.urlInput,
                    onValueChange = onUrlChange,
                    placeholder = {
                        Text(
                            "https://open.spotify.com/playlist/...",
                            color = TextMuted,
                            fontSize = 13.sp,
                        )
                    },
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
                    keyboardActions = KeyboardActions(onSearch = { onPreview() }),
                    colors = OutlinedTextFieldDefaults.colors(
                        focusedBorderColor = EmeraldPrimary,
                        unfocusedBorderColor = Color.White.copy(alpha = 0.12f),
                        focusedContainerColor = Color(0xFF0E1015),
                        unfocusedContainerColor = Color(0xFF0E1015),
                        focusedTextColor = TextPrimary,
                        unfocusedTextColor = TextPrimary,
                    ),
                    shape = RoundedCornerShape(10.dp),
                    modifier = Modifier.fillMaxWidth(),
                )

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    OutlinedButton(
                        onClick = onPreview,
                        enabled = !state.isPreviewLoading && !state.isDownloading && state.urlInput.isNotBlank(),
                        shape = RoundedCornerShape(10.dp),
                        border = BorderStroke(1.dp, Color.White.copy(alpha = 0.12f)),
                        colors = ButtonDefaults.outlinedButtonColors(
                            containerColor = BgElevated,
                            contentColor = TextPrimary,
                        ),
                        modifier = Modifier.weight(1f),
                    ) {
                        Text("Preview", fontWeight = FontWeight.SemiBold)
                    }

                    Button(
                        onClick = onDownload,
                        shape = RoundedCornerShape(10.dp),
                        colors = ButtonDefaults.buttonColors(
                            containerColor = EmeraldPrimary,
                            contentColor = Color(0xFF06130A),
                        ),
                        modifier = Modifier.weight(1f),
                    ) {
                        Text(
                            text = if (state.isDownloading) "Queue" else "Download",
                            fontWeight = FontWeight.Bold,
                        )
                    }

                    OutlinedButton(
                        onClick = onStop,
                        enabled = state.isDownloading,
                        shape = RoundedCornerShape(10.dp),
                        border = BorderStroke(
                            1.dp,
                            if (state.isDownloading) StatusRed.copy(alpha = 0.35f) else BorderSubtle,
                        ),
                        colors = ButtonDefaults.outlinedButtonColors(
                            containerColor = if (state.isDownloading) StatusRed.copy(alpha = 0.14f) else BgCard,
                            contentColor = StatusRed,
                            disabledContentColor = Color(0xFF52525B),
                        ),
                    ) {
                        Text("Stop", fontWeight = FontWeight.SemiBold)
                    }
                }

                if (state.queue.isNotEmpty()) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(8.dp))
                            .background(BgElevated)
                            .padding(horizontal = 10.dp, vertical = 6.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text(
                            text = "Queued (${state.queue.size}): ${state.queue.first()}",
                            color = TextMuted,
                            fontSize = 11.sp,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                            modifier = Modifier.weight(1f),
                        )
                        TextButton(
                            onClick = onClearQueue,
                            contentPadding = PaddingValues(horizontal = 8.dp, vertical = 2.dp),
                        ) {
                            Text("Clear", color = StatusRed, fontSize = 11.sp)
                        }
                    }
                }
            }
        }

        // Preview Card
        CollectionPreviewCard(
            collection = state.collection,
            coverBytes = state.coverBytes,
            settings = state.settings,
            isLoading = state.isPreviewLoading,
            loadingMessage = state.loadingMessage,
            errorMessage = state.previewError,
            isBusyDownloading = state.isDownloading,
            finishedCount = state.progressFinishedCount,
            totalCount = state.progressTotalCount,
            selectedCount = state.selectedIndices.size,
            isSelectionMode = state.isSelectionMode,
            onDownloadClick = {
                if (state.isSelectionMode) {
                    onDownloadSelectedTracks()
                } else {
                    onStartPreviewed()
                }
            },
        )

        // Tracklist
        Surface(
            color = BgCard,
            shape = RoundedCornerShape(14.dp),
            border = BorderStroke(1.dp, BorderSubtle),
            modifier = Modifier.weight(1f),
        ) {
            if (state.tracks.isEmpty()) {
                Column(
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(24.dp),
                    verticalArrangement = Arrangement.Center,
                    horizontalAlignment = Alignment.CenterHorizontally,
                ) {
                    Text(
                        text = "Daftar lagu akan tampil di sini",
                        color = TextMuted,
                        fontSize = 13.sp,
                    )
                }
            } else {
                Column(modifier = Modifier.fillMaxSize()) {
                    // Animated Multi-Select Bar (revealed on hold)
                    AnimatedVisibility(
                        visible = state.isSelectionMode,
                        enter = expandVertically(
                            animationSpec = tween(durationMillis = 220, easing = FastOutSlowInEasing),
                        ) + fadeIn(tween(durationMillis = 180)),
                        exit = shrinkVertically(
                            animationSpec = tween(durationMillis = 190, easing = FastOutSlowInEasing),
                        ) + fadeOut(tween(durationMillis = 140)),
                    ) {
                        SelectionActionBar(
                            selectedCount = state.selectedIndices.size,
                            totalCount = state.tracks.size,
                            onSelectAll = onSelectAllTracks,
                            onClear = onClearTrackSelection,
                            onCancel = onExitSelectionMode,
                            onDownloadSelected = onDownloadSelectedTracks,
                        )
                    }

                    // Subtle interaction hint header when not selecting
                    AnimatedVisibility(
                        visible = !state.isSelectionMode,
                        enter = expandVertically(tween(200)) + fadeIn(tween(180)),
                        exit = shrinkVertically(tween(160)) + fadeOut(tween(120)),
                    ) {
                        Column {
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .background(BgHeaderHint())
                                    .padding(horizontal = 14.dp, vertical = 7.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.SpaceBetween,
                            ) {
                                Text(
                                    text = "Tracks · ${state.tracks.size}",
                                    color = TextSecondary,
                                    fontSize = 11.sp,
                                    fontWeight = FontWeight.SemiBold,
                                )
                                Text(
                                    text = if (state.tracks.size > 1) {
                                        "Tap Get for 1 track · Hold row to multi-select"
                                    } else {
                                        "Tap Get to download"
                                    },
                                    color = TextMuted,
                                    fontSize = 10.sp,
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis,
                                )
                            }
                            HorizontalDivider(color = BorderSubtle)
                        }
                    }

                    LazyColumn(modifier = Modifier.weight(1f).fillMaxWidth()) {
                        items(state.tracks, key = { it.index }) { item ->
                            TrackRowItem(
                                item = item,
                                isSelectionMode = state.isSelectionMode,
                                isSelected = item.index in state.selectedIndices,
                                onLongPress = { onTrackLongPress(item.index) },
                                onToggleSelect = { onToggleTrackSelection(item.index) },
                                onDownloadSingle = { onDownloadSingleTrack(item.index) },
                            )
                            HorizontalDivider(color = Color.White.copy(alpha = 0.05f))
                        }
                    }
                }
            }
        }

        // Footer + Logs Toggle
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                text = state.footerStatus,
                color = TextMuted,
                fontSize = 11.sp,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.weight(1f),
            )
            Spacer(Modifier.width(8.dp))
            OutlinedButton(
                onClick = onToggleLogs,
                shape = RoundedCornerShape(8.dp),
                border = BorderStroke(1.dp, BorderSubtle),
                contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                modifier = Modifier.height(30.dp),
            ) {
                Text(if (state.showLogs) "Hide Log" else "Show Log", fontSize = 11.sp, color = TextPrimary)
            }
        }

        if (state.showLogs) {
            LazyColumn(
                modifier = Modifier
                    .fillMaxWidth()
                    .heightIn(max = 110.dp)
                    .clip(RoundedCornerShape(10.dp))
                    .background(Color(0xFF0E1015))
                    .border(1.dp, BorderSubtle, RoundedCornerShape(10.dp))
                    .padding(10.dp),
            ) {
                items(state.logs) { logLine ->
                    Text(
                        text = logLine,
                        color = TextMuted,
                        fontSize = 11.sp,
                        fontFamily = FontFamily.Monospace,
                    )
                }
            }
        }
    }
}

private fun BgHeaderHint(): Color = Color(0xFF161922)

@Composable
private fun SelectionActionBar(
    selectedCount: Int,
    totalCount: Int,
    onSelectAll: () -> Unit,
    onClear: () -> Unit,
    onCancel: () -> Unit,
    onDownloadSelected: () -> Unit,
) {
    Column {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .background(Color(0xFF112219))
                .padding(horizontal = 10.dp, vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(4.dp),
        ) {
            Text(
                text = "$selectedCount dipilih",
                color = MintAccent,
                fontSize = 12.sp,
                fontWeight = FontWeight.Bold,
                modifier = Modifier.padding(start = 4.dp, end = 4.dp),
            )

            TextButton(
                onClick = if (selectedCount >= totalCount && totalCount > 0) onClear else onSelectAll,
                contentPadding = PaddingValues(horizontal = 8.dp, vertical = 2.dp),
                modifier = Modifier.height(30.dp),
            ) {
                Text(
                    text = if (selectedCount >= totalCount && totalCount > 0) "None" else "All",
                    color = TextSecondary,
                    fontSize = 11.sp,
                    fontWeight = FontWeight.SemiBold,
                )
            }

            Spacer(Modifier.weight(1f))

            TextButton(
                onClick = onCancel,
                contentPadding = PaddingValues(horizontal = 8.dp, vertical = 2.dp),
                modifier = Modifier.height(30.dp),
            ) {
                Icon(
                    imageVector = Icons.Rounded.Close,
                    contentDescription = "Exit selection",
                    tint = TextMuted,
                    modifier = Modifier.size(14.dp),
                )
                Spacer(Modifier.width(3.dp))
                Text(
                    text = "Cancel",
                    color = TextMuted,
                    fontSize = 11.sp,
                )
            }

            Button(
                onClick = onDownloadSelected,
                enabled = selectedCount > 0,
                shape = RoundedCornerShape(14.dp),
                colors = ButtonDefaults.buttonColors(
                    containerColor = EmeraldPrimary,
                    contentColor = Color(0xFF06130A),
                    disabledContainerColor = Color.White.copy(alpha = 0.10f),
                    disabledContentColor = TextMuted,
                ),
                contentPadding = PaddingValues(horizontal = 12.dp, vertical = 4.dp),
                modifier = Modifier.height(30.dp),
            ) {
                Icon(
                    imageVector = Icons.Rounded.Download,
                    contentDescription = null,
                    modifier = Modifier.size(14.dp),
                )
                Spacer(Modifier.width(4.dp))
                Text(
                    text = if (selectedCount > 0) "Download ($selectedCount)" else "Download",
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Bold,
                )
            }
        }
        HorizontalDivider(color = EmeraldPrimary.copy(alpha = 0.28f))
    }
}

@OptIn(ExperimentalFoundationApi::class)
@Composable
private fun TrackRowItem(
    item: TrackUiItem,
    isSelectionMode: Boolean,
    isSelected: Boolean,
    onLongPress: () -> Unit,
    onToggleSelect: () -> Unit,
    onDownloadSingle: () -> Unit,
) {
    val haptics = LocalHapticFeedback.current
    val rowBg by animateColorAsState(
        targetValue = if (isSelectionMode && isSelected) {
            EmeraldPrimary.copy(alpha = 0.13f)
        } else {
            Color.Transparent
        },
        animationSpec = tween(durationMillis = 200, easing = FastOutSlowInEasing),
        label = "trackRowBg",
    )
    val checkboxFill by animateColorAsState(
        targetValue = if (isSelected) EmeraldPrimary else Color(0xFF1A1E28),
        animationSpec = tween(durationMillis = 180, easing = FastOutSlowInEasing),
        label = "checkboxFill",
    )
    val checkboxBorder by animateColorAsState(
        targetValue = if (isSelected) EmeraldPrimary else Color.White.copy(alpha = 0.28f),
        animationSpec = tween(durationMillis = 180, easing = FastOutSlowInEasing),
        label = "checkboxBorder",
    )
    val checkScale by animateFloatAsState(
        targetValue = if (isSelected) 1f else 0f,
        animationSpec = spring(
            dampingRatio = 0.65f,
            stiffness = Spring.StiffnessMediumLow,
        ),
        label = "checkScale",
    )

    Row(
        modifier = Modifier
            .fillMaxWidth()
            .background(rowBg)
            .combinedClickable(
                onClick = {
                    if (isSelectionMode) {
                        onToggleSelect()
                    }
                },
                onLongClick = {
                    haptics.performHapticFeedback(HapticFeedbackType.LongPress)
                    onLongPress()
                },
            )
            .padding(horizontal = 14.dp, vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        AnimatedVisibility(
            visible = isSelectionMode,
            enter = expandHorizontally(
                animationSpec = tween(durationMillis = 240, easing = FastOutSlowInEasing),
                expandFrom = Alignment.Start,
            ) + fadeIn(tween(durationMillis = 190)),
            exit = shrinkHorizontally(
                animationSpec = tween(durationMillis = 200, easing = FastOutSlowInEasing),
                shrinkTowards = Alignment.Start,
            ) + fadeOut(tween(durationMillis = 140)),
        ) {
            Box(
                modifier = Modifier
                    .padding(end = 10.dp)
                    .size(22.dp)
                    .clip(RoundedCornerShape(6.dp))
                    .background(checkboxFill)
                    .border(1.5.dp, checkboxBorder, RoundedCornerShape(6.dp)),
                contentAlignment = Alignment.Center,
            ) {
                Icon(
                    imageVector = Icons.Rounded.Check,
                    contentDescription = null,
                    tint = Color(0xFF06130A),
                    modifier = Modifier
                        .size(14.dp)
                        .scale(checkScale),
                )
            }
        }

        Text(
            text = item.track.trackNumber.toString(),
            color = TextMuted,
            fontSize = 12.sp,
            modifier = Modifier.width(26.dp),
        )
        Spacer(Modifier.width(6.dp))

        Column(modifier = Modifier.weight(1f)) {
            Text(
                text = item.track.title,
                color = TextPrimary,
                fontSize = 13.sp,
                fontWeight = FontWeight.Medium,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
            Text(
                text = "${item.track.artistsText} · ${formatTrackDuration(item.track.durationMs)}",
                color = TextMuted,
                fontSize = 11.sp,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
            if (item.error.isNotBlank()) {
                Text(
                    text = item.error,
                    color = StatusRed,
                    fontSize = 10.sp,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                )
            }
        }

        Spacer(Modifier.width(8.dp))

        val showSingleButton = !isSelectionMode && TrackSelectionHelper.canDownloadSingle(item.status)
        AnimatedContent(
            targetState = Pair(showSingleButton, item.status),
            transitionSpec = {
                fadeIn(tween(180)) togetherWith fadeOut(tween(140))
            },
            label = "rowTrailingAction",
        ) { (showButton, status) ->
            if (showButton) {
                val isRetry = status == TrackStatus.FAILED || status == TrackStatus.CANCELLED
                val pillColor = if (isRetry) StatusRed else EmeraldBright
                Surface(
                    onClick = onDownloadSingle,
                    color = pillColor.copy(alpha = 0.14f),
                    shape = RoundedCornerShape(14.dp),
                    border = BorderStroke(1.dp, pillColor.copy(alpha = 0.38f)),
                ) {
                    Row(
                        modifier = Modifier.padding(horizontal = 10.dp, vertical = 5.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(4.dp),
                    ) {
                        Icon(
                            imageVector = if (isRetry) Icons.Rounded.Refresh else Icons.Rounded.Download,
                            contentDescription = if (isRetry) "Retry track" else "Download track",
                            tint = pillColor,
                            modifier = Modifier.size(14.dp),
                        )
                        Text(
                            text = if (isRetry) "Retry" else "Get",
                            color = pillColor,
                            fontSize = 11.sp,
                            fontWeight = FontWeight.SemiBold,
                        )
                    }
                }
            } else {
                StatusPill(status = status)
            }
        }
    }
}
