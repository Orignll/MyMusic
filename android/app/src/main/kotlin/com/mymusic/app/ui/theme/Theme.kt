package com.mymusic.app.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

private val MyMusicDarkScheme = darkColorScheme(
    primary = EmeraldPrimary,
    onPrimary = Color(0xFF06130A),
    primaryContainer = Color(0xFF153320),
    onPrimaryContainer = EmeraldBright,
    secondary = CyanAccent,
    onSecondary = BgCanvas,
    background = BgCanvas,
    onBackground = TextPrimary,
    surface = BgCard,
    onSurface = TextPrimary,
    surfaceVariant = BgElevated,
    onSurfaceVariant = TextMuted,
    outline = BorderSubtle,
    error = StatusRed,
)

@Composable
fun MyMusicTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = MyMusicDarkScheme,
        typography = Typography,
        content = content,
    )
}
