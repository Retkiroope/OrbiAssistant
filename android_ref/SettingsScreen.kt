package app.orbiassistant.orbi.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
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
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import app.orbiassistant.core.Chat
import app.orbiassistant.core.Lang
import app.orbiassistant.core.Provider
import app.orbiassistant.orbi.OrbiViewModel
import java.text.DateFormat
import java.util.Date

@Composable
private fun Header(title: String, onBack: () -> Unit) {
    Row(Modifier.fillMaxWidth().padding(8.dp), verticalAlignment = Alignment.CenterVertically) {
        IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Filled.ArrowBack, "Back", tint = OrbiColors.Text) }
        Text(title, color = OrbiColors.Text, fontSize = 18.sp, fontWeight = FontWeight.Bold)
    }
    HorizontalDivider(color = OrbiColors.Line)
}

@Composable
private fun Section(title: String) {
    Text(title, color = OrbiColors.Lime, fontSize = 12.sp, fontWeight = FontWeight.Bold,
        modifier = Modifier.padding(top = 22.dp, bottom = 6.dp))
}

@Composable
private fun Toggle(label: String, hint: String?, value: Boolean, onChange: (Boolean) -> Unit) {
    Row(Modifier.fillMaxWidth().padding(vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f)) {
            Text(label, color = OrbiColors.Text)
            if (hint != null) Text(hint, color = OrbiColors.Muted, fontSize = 12.sp)
        }
        Switch(checked = value, onCheckedChange = onChange, colors = SwitchDefaults.colors(
            checkedThumbColor = OrbiColors.Bg, checkedTrackColor = OrbiColors.Lime))
    }
}

@Composable
private fun KeyField(vm: OrbiViewModel, p: Provider, label: String, hint: String, index: Int = 1) {
    var text by remember { mutableStateOf("") }
    val has = vm.hasKey(p, index)
    Text(label, color = OrbiColors.Text)
    Text(hint, color = OrbiColors.Muted, fontSize = 12.sp)
    Row(Modifier.fillMaxWidth().padding(top = 6.dp), verticalAlignment = Alignment.CenterVertically) {
        OutlinedTextField(text, { text = it }, Modifier.weight(1f), singleLine = true,
            placeholder = { Text(if (has) vm.lang.t("Saved ✓ (paste to replace)", "Tallennettu ✓ (liitä uusi)") else "API key",
                color = OrbiColors.Muted) },
            visualTransformation = PasswordVisualTransformation(),
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
            shape = RoundedCornerShape(12.dp),
            colors = OutlinedTextFieldDefaults.colors(focusedBorderColor = OrbiColors.Lime, unfocusedBorderColor = OrbiColors.Line,
                focusedTextColor = OrbiColors.Text, unfocusedTextColor = OrbiColors.Text))
        Button(onClick = { vm.saveKey(p, text, index); text = "" }, enabled = text.isNotBlank(),
            modifier = Modifier.padding(start = 8.dp),
            colors = ButtonDefaults.buttonColors(containerColor = OrbiColors.Lime, contentColor = OrbiColors.Bg)) {
            Text(vm.lang.t("Save", "Tallenna"))
        }
        if (has) IconButton(onClick = { vm.saveKey(p, "", index) }) {
            Icon(Icons.Filled.Delete, vm.lang.t("Remove key", "Poista avain"), tint = OrbiColors.Muted)
        }
    }
}

@Composable
fun SettingsScreen(vm: OrbiViewModel, onBack: () -> Unit) {
    val s = vm.settings
    val l = vm.lang
    Column(Modifier.fillMaxSize()) {
        Header(l.t("Settings", "Asetukset"), onBack)
        Column(Modifier.fillMaxSize().padding(horizontal = 16.dp).verticalScroll(rememberScrollState())) {
            Section(l.t("AI KEYS", "AI-AVAIMET"))
            KeyField(vm, Provider.GEMINI, l.t("Gemini API key 1 (primary free)", "Gemini API -avain 1 (ensisijainen ilmainen)"),
                l.t("aistudio.google.com > Get API key (Project 1).",
                    "aistudio.google.com > Get API key (Projektin 1 ilmainen avain)."), index = 1)
            Spacer(Modifier.padding(6.dp))
            KeyField(vm, Provider.GEMINI, l.t("Gemini API key 2 (secondary free backup)", "Gemini API -avain 2 (varalla ilmainen)"),
                l.t("aistudio.google.com > Get API key (Project 2). Used automatically if Key 1 hits daily limit.",
                    "aistudio.google.com > Get API key (Projektin 2 ilmainen avain). Käytetään automaattisesti jos Avain 1 täyttyy."), index = 2)
            Spacer(Modifier.padding(6.dp))
            KeyField(vm, Provider.CLAUDE, l.t("Claude API key (credits)", "Claude API -avain (krediitit)"),
                l.t("platform.claude.com > API keys. Each answer uses API credits.",
                    "platform.claude.com > API keys. Jokainen vastaus käyttää API-krediittejä."), index = 1)
            Text(l.t("Keys stay on this phone, encrypted by Android's keystore.",
                     "Avaimet pysyvät tässä puhelimessa Androidin avainsäilön salaamina."),
                color = OrbiColors.Muted, fontSize = 12.sp, modifier = Modifier.padding(top = 8.dp))

            Section(l.t("AI MODELS", "AI-MALLIT"))
            Toggle(
                l.t("Free models only", "Vain ilmaiset mallit"),
                l.t("Hides paid models (Claude API, Gemini Pro) so you only use free models.",
                    "Piilottaa maksulliset mallit (Claude API, Gemini Pro), jotta käytät vain ilmaisia malleja."),
                s.freeOnly
            ) {
                var updated = s.copy(freeOnly = it)
                if (it) {
                    if (updated.provider == Provider.CLAUDE) updated = updated.copy(provider = Provider.GEMINI)
                    // If switching to free only, and the currently selected Gemini model is NOT free, force change it to default.
                    val isCurrentModelFree = app.orbiassistant.core.Models.GEMINI.find { m -> m.id == updated.geminiModel }?.isFree == true
                    if (updated.provider == Provider.GEMINI && !isCurrentModelFree) {
                        updated = updated.copy(geminiModel = app.orbiassistant.core.Models.default(Provider.GEMINI))
                    }
                }
                vm.update(updated)
            }

            Section(l.t("LANGUAGE", "KIELI"))
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                for (lang in Lang.entries) Button(onClick = { vm.update(s.copy(lang = lang)) },
                    colors = ButtonDefaults.buttonColors(
                        containerColor = if (s.lang == lang) OrbiColors.Lime else OrbiColors.Raised,
                        contentColor = if (s.lang == lang) OrbiColors.Bg else OrbiColors.Text)) {
                    Text(if (lang == Lang.FI) "Suomi" else "English")
                }
            }

            Section(l.t("VOICE", "ÄÄNI"))
            Toggle(l.t("Read answers aloud", "Lue vastaukset ääneen"), null, s.voiceOn) { vm.update(s.copy(voiceOn = it)) }
            Toggle(l.t("Read typed replies too", "Lue myös kirjoitettujen viestien vastaukset"),
                l.t("Off: only answers to spoken messages are read.", "Pois: vain puhuttujen viestien vastaukset luetaan."),
                s.readTypedReplies) { vm.update(s.copy(readTypedReplies = it)) }
            Toggle(l.t("Check speech before sending", "Tarkista puhe ennen lähetystä"),
                l.t("What you said goes into the text box first, so you can fix it.",
                    "Puhuttu teksti menee ensin tekstikenttään, jotta voit korjata sen."),
                s.reviewSpeech) { vm.update(s.copy(reviewSpeech = it)) }
            Text(l.t("Speech speed", "Puhenopeus") + "  ×" + "%.1f".format(s.speechRate), color = OrbiColors.Text,
                modifier = Modifier.padding(top = 6.dp))
            Slider(s.speechRate, { vm.update(s.copy(speechRate = (it * 10).toInt() / 10f)) }, valueRange = 0.6f..1.8f,
                colors = SliderDefaults.colors(thumbColor = OrbiColors.Lime, activeTrackColor = OrbiColors.Lime))

            Section(l.t("ACCESSIBILITY & CONTROL", "ESTEETTÖMYYS & OHJAUS"))
            val ctx = androidx.compose.ui.platform.LocalContext.current
            val enabled = app.orbiassistant.orbi.OrbiAccessibilityService.isEnabled
            Text(l.t("Enable Orbi Accessibility Service to let Orbi read app screen text, tap buttons, scroll, and press Home/Back.",
                     "Ota Orbi Esteettömyyspalvelu käyttöön, jotta Orbi voi lukea näytön tekstiä, painaa painikkeita, vierittää ruutua ja toimia Koti/Takaisin-näppäiminä."),
                color = OrbiColors.Muted, fontSize = 12.sp)
            Row(Modifier.fillMaxWidth().padding(top = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(l.t("Status: ", "Tila: ") + (if (enabled) l.t("Enabled ✓", "Käytössä ✓") else l.t("Disabled ✕", "Pois käytöstä ✕")),
                    color = if (enabled) OrbiColors.Lime else OrbiColors.Amber, fontSize = 13.sp, fontWeight = FontWeight.Bold,
                    modifier = Modifier.weight(1f))
                Button(onClick = {
                    try {
                        ctx.startActivity(android.content.Intent(android.provider.Settings.ACTION_ACCESSIBILITY_SETTINGS).addFlags(android.content.Intent.FLAG_ACTIVITY_NEW_TASK))
                    } catch (e: Exception) {}
                }, colors = ButtonDefaults.buttonColors(containerColor = OrbiColors.Lime, contentColor = OrbiColors.Bg)) {
                    Text(l.t("Open Settings", "Avaa Asetukset"))
                }
            }

            Section(l.t("START", "KÄYNNISTYS"))
            Toggle(l.t("Open my last chat on start", "Avaa viimeisin keskustelu käynnistyessä"), null, s.reopenLastChat) {
                vm.update(s.copy(reopenLastChat = it))
            }

            Section(l.t("SAVED NOTES", "MUISTIINPANOT"))
            var notes by remember { mutableStateOf(vm.notes.all()) }
            if (notes.isEmpty()) Text(l.t("Nothing yet. Say \"remember that …\".", "Ei vielä mitään. Sano \"muista että …\"."),
                color = OrbiColors.Muted, fontSize = 13.sp)
            notes.forEachIndexed { i, n ->
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(n, color = OrbiColors.Text, modifier = Modifier.weight(1f), fontSize = 14.sp)
                    IconButton(onClick = { vm.notes.remove(i); notes = vm.notes.all() }) {
                        Icon(Icons.Filled.Delete, "Delete", tint = OrbiColors.Muted)
                    }
                }
            }
            Text("Orbi for Android 1.3.0", color = OrbiColors.Muted, fontSize = 12.sp, modifier = Modifier.padding(vertical = 24.dp))
        }
    }
}

@Composable
fun ChatsScreen(vm: OrbiViewModel, onBack: () -> Unit) {
    val l = vm.lang
    Column(Modifier.fillMaxSize()) {
        Header(l.t("Chats", "Keskustelut"), onBack)
        if (vm.savedChats.isEmpty()) Text(l.t("No saved chats yet.", "Ei tallennettuja keskusteluja."),
            color = OrbiColors.Muted, modifier = Modifier.padding(16.dp))
        LazyColumn(Modifier.fillMaxSize()) {
            items(vm.savedChats, key = Chat::id) { c ->
                Row(Modifier.fillMaxWidth().clickable { vm.open(c); onBack() }.padding(horizontal = 16.dp, vertical = 10.dp),
                    verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text(c.title, color = OrbiColors.Text, maxLines = 1)
                        Text(DateFormat.getDateTimeInstance(DateFormat.SHORT, DateFormat.SHORT).format(Date(c.updated)),
                            color = OrbiColors.Muted, fontSize = 12.sp)
                    }
                    IconButton(onClick = { vm.deleteChat(c) }) { Icon(Icons.Filled.Delete, "Delete", tint = OrbiColors.Muted) }
                }
                HorizontalDivider(color = OrbiColors.Line)
            }
        }
    }
}
