package fr.mel.budget

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

// Fond graphite ou crème, un seul accent orange.
private val Sombre = darkColorScheme(
    primary = Color(0xFFFF6B1A), onPrimary = Color(0xFF121316),
    background = Color(0xFF15181D), onBackground = Color(0xFFF3EDE4),
    surface = Color(0xFF1C2027), onSurface = Color(0xFFF3EDE4),
    surfaceVariant = Color(0xFF262B33), onSurfaceVariant = Color(0xFFA89F94),
    error = Color(0xFFF26D70),
)
private val Clair = lightColorScheme(
    primary = Color(0xFFFF6B1A), onPrimary = Color(0xFF121316),
    background = Color(0xFFFAF7F2), onBackground = Color(0xFF1C1917),
    surface = Color(0xFFFFFFFF), onSurface = Color(0xFF1C1917),
    surfaceVariant = Color(0xFFF1ECE4), onSurfaceVariant = Color(0xFF736A60),
    error = Color(0xFFC93F43),
)

@Composable
fun Theme(contenu: @Composable () -> Unit) =
    MaterialTheme(colorScheme = if (isSystemInDarkTheme()) Sombre else Clair, content = contenu)
