package app.orbiassistant.orbi.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import app.orbiassistant.core.Models
import app.orbiassistant.core.Provider
import app.orbiassistant.orbi.OrbiViewModel

@Composable
fun UsageScreen(vm: OrbiViewModel, onBack: () -> Unit) {
    val l = vm.lang
    val s = vm.settings
    val uriHandler = LocalUriHandler.current

    val userMsgs = vm.turns.count { it.role == "user" }
    val totalMsgs = vm.turns.count { it.role == "user" || it.role == "assistant" }
    val totalChars = vm.turns.sumOf { it.text.length }
    val estimatedTokens = totalChars / 4
    val activeModelLabel = Models.ALL.firstOrNull { it.id == s.model }?.label ?: s.model

    Column(Modifier.fillMaxSize()) {
        Row(Modifier.fillMaxWidth().padding(8.dp), verticalAlignment = Alignment.CenterVertically) {
            IconButton(onClick = onBack) {
                Icon(Icons.AutoMirrored.Filled.ArrowBack, "Back", tint = OrbiColors.Text)
            }
            Text(l.t("Usage & Limits", "Käyttö & Rajat"), color = OrbiColors.Text, fontSize = 18.sp, fontWeight = FontWeight.Bold)
        }
        HorizontalDivider(color = OrbiColors.Line)

        Column(Modifier.fillMaxSize().padding(horizontal = 16.dp).verticalScroll(rememberScrollState())) {
            Text(l.t("CURRENT CHAT USAGE", "NYKYISEN KESKUSTELUN KÄYTTÖ"),
                color = OrbiColors.Lime, fontSize = 12.sp, fontWeight = FontWeight.Bold,
                modifier = Modifier.padding(top = 20.dp, bottom = 8.dp))

            UsageStatRow(l.t("Estimated tokens:", "Arvioidut tokenit:"), "$estimatedTokens tok (~$totalChars chars)")
            UsageStatRow(l.t("User messages:", "Käyttäjän viestit:"), "$userMsgs ${l.t("messages", "viestiä")}")
            UsageStatRow(l.t("Total turns in chat:", "Viestit yhteensä:"), "$totalMsgs ${l.t("turns", "vuoroa")}")

            Text(l.t("ACTIVE AI MODEL", "AKTIIVINEN AI-MALLI"),
                color = OrbiColors.Lime, fontSize = 12.sp, fontWeight = FontWeight.Bold,
                modifier = Modifier.padding(top = 22.dp, bottom = 8.dp))

            UsageStatRow(l.t("Active model:", "Aktiivinen malli:"), activeModelLabel)
            UsageStatRow(l.t("Provider:", "Tarjoaja:"), if (s.provider == Provider.GEMINI) "Google (AI Studio)" else "Anthropic (Claude API)")

            Text(l.t("TOTAL APP USAGE (SESSION)", "SOVELLUKSEN KOKONAISKÄYTTÖ (SESSIO)"),
                color = OrbiColors.Lime, fontSize = 12.sp, fontWeight = FontWeight.Bold,
                modifier = Modifier.padding(top = 22.dp, bottom = 8.dp))

            UsageStatRow(l.t("API Requests made:", "Tehdyt API-pyynnöt:"), "${vm.sessionRequests}")
            UsageStatRow(l.t("Estimated tokens used:", "Arvioidut käytetyt tokenit:"), "${vm.sessionTokens} tok")

            Text(l.t("FREE RATE LIMITS (GOOGLE AI STUDIO)", "ILMAISRAJOITUKSET (GOOGLE AI STUDIO)"),
                color = OrbiColors.Lime, fontSize = 12.sp, fontWeight = FontWeight.Bold,
                modifier = Modifier.padding(top = 22.dp, bottom = 8.dp))

            Text(
                l.t("• Flash Lite models (3.5 Lite, 3.1 Lite):\n  15 Requests / min  |  500 Requests / day\n\n• Standard models (3.8 Flash, 3.6 Flash, 3 Flash, Hydrogen):\n  5 Requests / min  |  20 Requests / day\n\n• Pro models (3.1 Pro Preview):\n  2 Requests / min  |  50 Requests / day",
                    "• Flash Lite -mallit (3.5 Lite, 3.1 Lite):\n  15 pyyntöä / min  |  500 pyyntöä / vrk\n\n• Perusmallit (3.8 Flash, 3.6 Flash, 3 Flash, Hydrogen):\n  5 pyyntöä / min  |  20 pyyntöä / vrk\n\n• Pro-mallit (3.1 Pro Preview):\n  2 pyyntöä / min  |  50 pyyntöä / vrk"),
                color = OrbiColors.Text, fontSize = 13.sp, lineHeight = 20.sp
            )

            Spacer(Modifier.padding(12.dp))

            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                Button(
                    onClick = {
                        val url = if (s.provider == Provider.GEMINI) "https://aistudio.google.com" else "https://platform.claude.com"
                        uriHandler.openUri(url)
                    },
                    colors = ButtonDefaults.buttonColors(containerColor = OrbiColors.Lime, contentColor = OrbiColors.Bg)
                ) {
                    Text(if (s.provider == Provider.GEMINI) "Google AI Studio ↗" else "Claude Platform ↗")
                }
                Button(
                    onClick = { vm.newChat(); onBack() },
                    colors = ButtonDefaults.buttonColors(containerColor = OrbiColors.Raised, contentColor = OrbiColors.Text)
                ) {
                    Text(l.t("New Chat (Reset)", "Uusi keskustelu"))
                }
            }
        }
    }
}

@Composable
private fun UsageStatRow(label: String, value: String) {
    Row(
        Modifier.fillMaxWidth().padding(vertical = 4.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
    ) {
        Text(label, color = OrbiColors.Muted, fontSize = 14.sp)
        Text(value, color = OrbiColors.Text, fontSize = 14.sp, fontWeight = FontWeight.Medium)
    }
}
