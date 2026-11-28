package app.orbiassistant.orbi.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

/** Orbi's Modern theme: charcoal + electric lime (theme.py / the website). */
object OrbiColors {
    val Bg = Color(0xFF0E0F12)
    val Panel = Color(0xFF16181D)
    val Raised = Color(0xFF1F2229)
    val Line = Color(0xFF2A2E36)
    val Lime = Color(0xFFB6FF00)
    val Amber = Color(0xFFFFB020)
    val Blue = Color(0xFF4DA3FF)
    val Text = Color(0xFFE8EAED)
    val Muted = Color(0xFF8A9099)
    val Api = Color(0xFFFFB020)
}

@Composable
fun OrbiTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = darkColorScheme(
            primary = OrbiColors.Lime, onPrimary = OrbiColors.Bg,
            secondary = OrbiColors.Lime, background = OrbiColors.Bg, onBackground = OrbiColors.Text,
            surface = OrbiColors.Panel, onSurface = OrbiColors.Text, surfaceVariant = OrbiColors.Raised,
            onSurfaceVariant = OrbiColors.Muted, outline = OrbiColors.Line,
        ),
        content = content,
    )
}
