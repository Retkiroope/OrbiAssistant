package app.orbiassistant.orbi.ui

import androidx.activity.compose.BackHandler
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Send
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.ContentCopy
import androidx.compose.material.icons.filled.History
import androidx.compose.material.icons.filled.Mic
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.Stop
import androidx.compose.material.icons.automirrored.filled.VolumeOff
import androidx.compose.material.icons.automirrored.filled.VolumeUp
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import app.orbiassistant.core.Models
import app.orbiassistant.core.Provider
import app.orbiassistant.core.Turn
import app.orbiassistant.orbi.OrbState
import app.orbiassistant.orbi.OrbiViewModel

private enum class Screen { CHAT, SETTINGS, CHATS, USAGE }

@Composable
fun OrbiApp(vm: OrbiViewModel, withMic: (() -> Unit) -> Boolean) {
    var screen by remember { mutableStateOf(Screen.CHAT) }
    BackHandler(enabled = screen != Screen.CHAT) { screen = Screen.CHAT }
    Box(Modifier.fillMaxSize().background(OrbiColors.Bg).statusBarsPadding().navigationBarsPadding().imePadding()) {
        when (screen) {
            Screen.CHAT -> ChatScreen(vm, withMic,
                onSettings = { screen = Screen.SETTINGS },
                onChats = { vm.refreshChats(); screen = Screen.CHATS },
                onUsage = { screen = Screen.USAGE })
            Screen.SETTINGS -> SettingsScreen(vm, onBack = { screen = Screen.CHAT })
            Screen.CHATS -> ChatsScreen(vm, onBack = { screen = Screen.CHAT })
            Screen.USAGE -> UsageScreen(vm, onBack = { screen = Screen.CHAT })
        }
    }
}

@Composable
private fun ChatScreen(
    vm: OrbiViewModel,
    withMic: (() -> Unit) -> Boolean,
    onSettings: () -> Unit,
    onChats: () -> Unit,
    onUsage: () -> Unit
) {
    val lang = vm.lang

    Column(Modifier.fillMaxSize()) {
        // header line 1: orb, name, spacer, FI/EN, voice, chats, settings
        Row(Modifier.fillMaxWidth().padding(start = 12.dp, end = 4.dp, top = 6.dp, bottom = 2.dp), verticalAlignment = Alignment.CenterVertically) {
            Orb(vm.orb, 28)
            Text("ORBI", color = OrbiColors.Text, fontWeight = FontWeight.Bold, fontSize = 18.sp,
                modifier = Modifier.padding(start = 10.dp))
            Spacer(Modifier.weight(1f))
            TextButton(onClick = vm::toggleLang, modifier = Modifier.widthIn(min = 40.dp),
                contentPadding = androidx.compose.foundation.layout.PaddingValues(horizontal = 6.dp)) {
                Text(lang.code.uppercase(), color = OrbiColors.Lime)
            }
            IconButton(onClick = vm::toggleVoice, modifier = Modifier.size(40.dp)) {
                Icon(if (vm.settings.voiceOn) Icons.AutoMirrored.Filled.VolumeUp else Icons.AutoMirrored.Filled.VolumeOff,
                    contentDescription = lang.t("Voice on/off", "Ääni päälle/pois"), tint = OrbiColors.Muted)
            }
            IconButton(onClick = onChats, modifier = Modifier.size(40.dp)) { Icon(Icons.Filled.History, lang.t("Chats", "Keskustelut"), tint = OrbiColors.Muted) }
            IconButton(onClick = onSettings, modifier = Modifier.size(40.dp)) { Icon(Icons.Filled.Settings, lang.t("Settings", "Asetukset"), tint = OrbiColors.Lime) }
        }
        // header line 2: AI model menu & Usage button
        Row(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 4.dp),
            horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
            ModelMenu(vm)
            Spacer(Modifier.width(8.dp))
            Text(
                lang.t("Usage", "Käyttö"),
                color = OrbiColors.Muted,
                fontSize = 13.sp,
                modifier = Modifier
                    .clip(RoundedCornerShape(12.dp))
                    .border(1.dp, OrbiColors.Line, RoundedCornerShape(12.dp))
                    .clickable { onUsage() }
                    .padding(horizontal = 10.dp, vertical = 5.dp)
            )
        }
        HorizontalDivider(color = OrbiColors.Line)

        val list = rememberLazyListState()
        LaunchedEffect(vm.turns.size) { if (vm.turns.isNotEmpty()) list.animateScrollToItem(vm.turns.lastIndex) }
        if (vm.turns.isEmpty()) {
            Column(Modifier.weight(1f).fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.Center) {
                Orb(vm.orb, 96)
                Text(lang.t("Type, or hold the mic and talk.", "Kirjoita, tai pidä mikrofonia pohjassa ja puhu."),
                    color = OrbiColors.Muted, modifier = Modifier.padding(top = 18.dp))
                Text(lang.t("Try: \"open Spotify\", \"timer 10 minutes\", \"volume 40\"",
                            "Kokeile: \"avaa Spotify\", \"ajastin 10 minuuttia\", \"äänenvoimakkuus 40\""),
                    color = OrbiColors.Muted, fontSize = 13.sp, modifier = Modifier.padding(top = 6.dp, start = 24.dp, end = 24.dp))
            }
        } else {
            LazyColumn(Modifier.weight(1f).fillMaxWidth(), state = list,
                verticalArrangement = Arrangement.spacedBy(10.dp),
                contentPadding = androidx.compose.foundation.layout.PaddingValues(12.dp)) {
                items(vm.turns) { Bubble(it) }
            }
        }

        if (vm.status.isNotEmpty()) {
            Text(vm.status, color = if (vm.orb == OrbState.THINKING) OrbiColors.Amber else OrbiColors.Lime,
                fontSize = 13.sp, modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp))
        }
        InputRow(vm, withMic)
    }
}

@Composable
private fun ModelMenu(vm: OrbiViewModel) {
    var open by remember { mutableStateOf(false) }
    val s = vm.settings
    val chip = Models.ALL.firstOrNull { it.id == s.model }?.label ?: s.model
    val providers = if (s.freeOnly) listOf(Provider.GEMINI) else Provider.entries
    Box {
        Text(chip + if (s.provider == Provider.CLAUDE) " · API" else "",
            color = if (s.provider == Provider.CLAUDE) OrbiColors.Api else OrbiColors.Lime, fontSize = 13.sp,
            maxLines = 1, overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis,
            modifier = Modifier.clip(RoundedCornerShape(12.dp)).border(1.dp, OrbiColors.Line, RoundedCornerShape(12.dp))
                .clickable { open = true }.padding(horizontal = 10.dp, vertical = 5.dp))
        DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
            for (p in providers) {
                Text(if (p == Provider.GEMINI) vm.lang.t("GEMINI (free key)", "GEMINI (ilmainen avain)")
                     else vm.lang.t("CLAUDE API (credits)", "CLAUDE API (krediitit)"),
                    color = OrbiColors.Muted, fontSize = 11.sp, modifier = Modifier.padding(horizontal = 14.dp, vertical = 6.dp))
                for (m in Models.forProvider(p, s.freeOnly)) DropdownMenuItem(
                    text = {
                        Column {
                            Text(m.label + if (s.provider == p && s.model == m.id) "  ✓" else "", color = OrbiColors.Text)
                            Text(m.hint, color = OrbiColors.Muted, fontSize = 11.sp)
                        }
                    },
                    onClick = { vm.pickModel(p, m.id); open = false })
            }
        }
    }
}

@Composable
private fun Bubble(t: Turn) {
    if (t.role == "note") {
        Text(t.text, color = OrbiColors.Muted, fontSize = 12.sp, fontStyle = FontStyle.Italic,
            modifier = Modifier.fillMaxWidth().padding(horizontal = 8.dp))
        return
    }
    val mine = t.role == "user"
    val clip = LocalClipboardManager.current
    Column(Modifier.fillMaxWidth(), horizontalAlignment = if (mine) Alignment.End else Alignment.Start) {
        Box(Modifier.widthIn(max = 320.dp).clip(RoundedCornerShape(16.dp))
            .background(if (mine) OrbiColors.Raised else OrbiColors.Panel)
            .border(1.dp, if (mine) OrbiColors.Lime.copy(alpha = 0.35f) else OrbiColors.Line, RoundedCornerShape(16.dp))
            .padding(horizontal = 14.dp, vertical = 10.dp)) {
            SelectionContainer { Text(t.text, color = OrbiColors.Text, fontSize = 15.sp, lineHeight = 21.sp) }
        }
        if (!mine) Row(verticalAlignment = Alignment.CenterVertically) {
            val model = t.model.orEmpty()
            Text(model, fontSize = 11.sp, modifier = Modifier.padding(start = 6.dp),
                color = when {
                    model.contains("Claude API") -> OrbiColors.Api
                    model.contains("instant") -> OrbiColors.Muted
                    else -> OrbiColors.Lime
                })
            IconButton(onClick = { clip.setText(AnnotatedString(t.text)) }, modifier = Modifier.size(28.dp)) {
                Icon(Icons.Filled.ContentCopy, "Copy", tint = OrbiColors.Muted, modifier = Modifier.size(14.dp))
            }
        }
    }
}

@Composable
private fun InputRow(vm: OrbiViewModel, withMic: (() -> Unit) -> Boolean) {
    val lang = vm.lang
    Row(Modifier.fillMaxWidth().padding(8.dp), verticalAlignment = Alignment.Bottom) {
        IconButton(onClick = vm::newChat) { Icon(Icons.Filled.Add, lang.t("New chat", "Uusi keskustelu"), tint = OrbiColors.Muted) }
        OutlinedTextField(
            value = vm.draft, onValueChange = { vm.draft = it },
            modifier = Modifier.weight(1f), maxLines = 5,
            placeholder = { Text(lang.t("Message Orbi", "Viesti Orbille"), color = OrbiColors.Muted) },
            shape = RoundedCornerShape(20.dp),
            colors = OutlinedTextFieldDefaults.colors(
                focusedBorderColor = OrbiColors.Lime, unfocusedBorderColor = OrbiColors.Line,
                cursorColor = OrbiColors.Lime, focusedTextColor = OrbiColors.Text, unfocusedTextColor = OrbiColors.Text),
        )
        // hold to talk, let go to stop (the talk key on the PC)
        val listening = vm.orb == OrbState.LISTENING
        val micColor by animateColorAsState(if (listening) OrbiColors.Lime else OrbiColors.Raised, label = "mic")
        Box(Modifier.padding(start = 6.dp).size(48.dp).clip(CircleShape).background(micColor)
            .pointerInput(Unit) {
                detectTapGestures(onPress = {
                    if (withMic { vm.talkStart() }) {
                        tryAwaitRelease()
                        vm.talkEnd()
                    }
                })
            }, contentAlignment = Alignment.Center) {
            Icon(Icons.Filled.Mic, lang.t("Hold to talk", "Pidä pohjassa ja puhu"),
                tint = if (listening) OrbiColors.Bg else OrbiColors.Lime)
        }
        val busy = vm.orb == OrbState.THINKING || vm.orb == OrbState.SPEAKING
        IconButton(onClick = { if (busy) vm.stop() else vm.sendDraft() },
            modifier = Modifier.padding(start = 4.dp).size(48.dp).clip(CircleShape).background(OrbiColors.Lime)) {
            Icon(if (busy) Icons.Filled.Stop else Icons.AutoMirrored.Filled.Send,
                if (busy) lang.t("Stop", "Pysäytä") else lang.t("Send", "Lähetä"), tint = OrbiColors.Bg)
        }
    }
}

/** The orb: lime = ready / listening, amber = thinking, blue = speaking. Pulses while busy. */
@Composable
fun Orb(state: OrbState, sizeDp: Int) {
    val color by animateColorAsState(when (state) {
        OrbState.READY, OrbState.LISTENING -> OrbiColors.Lime
        OrbState.THINKING -> OrbiColors.Amber
        OrbState.SPEAKING -> OrbiColors.Blue
    }, label = "orb")
    val pulse by rememberInfiniteTransition(label = "pulse").animateFloat(
        initialValue = 0.82f, targetValue = 1f,
        animationSpec = infiniteRepeatable(tween(700), RepeatMode.Reverse), label = "p")
    val scale = if (state == OrbState.READY) 1f else pulse
    Canvas(Modifier.size(sizeDp.dp)) {
        val r = size.minDimension / 2
        drawCircle(Brush.radialGradient(listOf(color.copy(alpha = 0.35f), Color.Transparent), radius = r), r)
        drawCircle(color, r * 0.86f, style = Stroke(width = r * 0.1f))
        drawCircle(Brush.radialGradient(listOf(Color.White.copy(alpha = 0.85f), color), radius = r * 0.5f * scale),
            r * 0.48f * scale)
    }
}
