package app.orbiassistant.orbi.ui

import androidx.compose.animation.animateColorAsState
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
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
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Send
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.ContentCopy
import androidx.compose.material.icons.filled.Mic
import androidx.compose.material.icons.filled.Stop
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import app.orbiassistant.core.Models
import app.orbiassistant.core.Turn
import app.orbiassistant.orbi.OrbState
import app.orbiassistant.orbi.OrbiViewModel

@Composable
fun AssistOverlay(vm: OrbiViewModel, withMic: (() -> Unit) -> Boolean, onClose: () -> Unit) {
    val lang = vm.lang
    val s = vm.settings
    val modelLabel = Models.ALL.firstOrNull { it.id == s.model }?.label ?: s.model

    Box(
        Modifier
            .fillMaxSize()
            .background(Color.Black.copy(alpha = 0.55f))
            .clickable { onClose() }
            .statusBarsPadding()
            .navigationBarsPadding()
            .imePadding(),
        contentAlignment = Alignment.BottomCenter
    ) {
        // Bottom sheet container
        Column(
            Modifier
                .fillMaxWidth()
                .clickable(enabled = false) {} // Prevent click-through to background
                .clip(RoundedCornerShape(topStart = 24.dp, topEnd = 24.dp))
                .background(OrbiColors.Bg)
                .border(1.dp, OrbiColors.Lime.copy(alpha = 0.4f), RoundedCornerShape(topStart = 24.dp, topEnd = 24.dp))
                .padding(16.dp)
        ) {
            // Header bar
            Row(
                Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Orb(vm.orb, 32)
                Text(
                    "ORBI",
                    color = OrbiColors.Text,
                    fontWeight = FontWeight.Bold,
                    fontSize = 18.sp,
                    modifier = Modifier.padding(start = 10.dp)
                )
                Text(
                    modelLabel,
                    color = OrbiColors.Lime,
                    fontSize = 12.sp,
                    modifier = Modifier.padding(start = 10.dp)
                )
                androidx.compose.foundation.layout.Spacer(Modifier.weight(1f))
                IconButton(onClick = onClose, modifier = Modifier.size(36.dp)) {
                    Icon(Icons.Filled.Close, contentDescription = "Close", tint = OrbiColors.Muted)
                }
            }

            // Status message or last turns
            if (vm.status.isNotEmpty()) {
                Text(
                    vm.status,
                    color = if (vm.orb == OrbState.THINKING) OrbiColors.Amber else OrbiColors.Lime,
                    fontSize = 13.sp,
                    modifier = Modifier.padding(vertical = 8.dp)
                )
            }

            val recentTurns = vm.turns.takeLast(4)
            if (recentTurns.isNotEmpty()) {
                LazyColumn(
                    Modifier
                        .fillMaxWidth()
                        .padding(vertical = 8.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    items(recentTurns) { t -> AssistBubble(t) }
                }
            }

            // Input Row
            Row(
                Modifier
                    .fillMaxWidth()
                    .padding(top = 8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                OutlinedTextField(
                    value = vm.draft,
                    onValueChange = { vm.draft = it },
                    modifier = Modifier.weight(1f),
                    maxLines = 3,
                    placeholder = { Text(lang.t("Message Orbi…", "Viesti Orbille…"), color = OrbiColors.Muted) },
                    shape = RoundedCornerShape(20.dp),
                    colors = OutlinedTextFieldDefaults.colors(
                        focusedBorderColor = OrbiColors.Lime, unfocusedBorderColor = OrbiColors.Line,
                        cursorColor = OrbiColors.Lime, focusedTextColor = OrbiColors.Text, unfocusedTextColor = OrbiColors.Text
                    )
                )

                val listening = vm.orb == OrbState.LISTENING
                val micColor by animateColorAsState(if (listening) OrbiColors.Lime else OrbiColors.Raised, label = "mic")
                Box(
                    Modifier
                        .padding(start = 6.dp)
                        .size(48.dp)
                        .clip(CircleShape)
                        .background(micColor)
                        .pointerInput(Unit) {
                            detectTapGestures(onPress = {
                                if (withMic { vm.talkStart() }) {
                                    tryAwaitRelease()
                                    vm.talkEnd()
                                }
                            })
                        },
                    contentAlignment = Alignment.Center
                ) {
                    Icon(
                        Icons.Filled.Mic,
                        lang.t("Hold to talk", "Pidä pohjassa ja puhu"),
                        tint = if (listening) OrbiColors.Bg else OrbiColors.Lime
                    )
                }

                val busy = vm.orb == OrbState.THINKING || vm.orb == OrbState.SPEAKING
                IconButton(
                    onClick = { if (busy) vm.stop() else vm.sendDraft() },
                    modifier = Modifier
                        .padding(start = 4.dp)
                        .size(48.dp)
                        .clip(CircleShape)
                        .background(OrbiColors.Lime)
                ) {
                    Icon(
                        if (busy) Icons.Filled.Stop else Icons.AutoMirrored.Filled.Send,
                        if (busy) lang.t("Stop", "Pysäytä") else lang.t("Send", "Lähetä"),
                        tint = OrbiColors.Bg
                    )
                }
            }
        }
    }
}

@Composable
private fun AssistBubble(t: Turn) {
    val mine = t.role == "user"
    val clip = LocalClipboardManager.current
    Column(Modifier.fillMaxWidth(), horizontalAlignment = if (mine) Alignment.End else Alignment.Start) {
        Box(
            Modifier
                .widthIn(max = 280.dp)
                .clip(RoundedCornerShape(12.dp))
                .background(if (mine) OrbiColors.Raised else OrbiColors.Panel)
                .border(1.dp, if (mine) OrbiColors.Lime.copy(alpha = 0.35f) else OrbiColors.Line, RoundedCornerShape(12.dp))
                .padding(horizontal = 12.dp, vertical = 8.dp)
        ) {
            SelectionContainer { Text(t.text, color = OrbiColors.Text, fontSize = 14.sp, lineHeight = 19.sp) }
        }
        if (!mine) {
            IconButton(onClick = { clip.setText(AnnotatedString(t.text)) }, modifier = Modifier.size(24.dp)) {
                Icon(Icons.Filled.ContentCopy, "Copy", tint = OrbiColors.Muted, modifier = Modifier.size(12.dp))
            }
        }
    }
}

@Composable
fun AssistChipOverlay(
    vm: OrbiViewModel,
    onClose: () -> Unit,
    onOpenApp: () -> Unit
) {
    val s = vm.settings
    val assistAnswer = vm.currentAssistAnswer
    val draftText = vm.draft

    val borderColor = when (vm.orb) {
        OrbState.THINKING -> OrbiColors.Amber
        else -> OrbiColors.Lime
    }

    val isReviewing = s.reviewSpeech && vm.orb == OrbState.READY && draftText.isNotBlank() && assistAnswer.isNullOrEmpty()

    val textToShow = when {
        isReviewing -> draftText
        vm.orb == OrbState.LISTENING -> vm.lang.t("Listening…", "Kuunnellaan…")
        vm.orb == OrbState.THINKING -> vm.lang.t("Thinking…", "Mietitään…")
        !assistAnswer.isNullOrEmpty() -> assistAnswer
        else -> vm.lang.t("Listening…", "Kuunnellaan…")
    }

    Box(
        Modifier
            .padding(horizontal = 16.dp, vertical = 8.dp),
        contentAlignment = Alignment.Center
    ) {
        Row(
            Modifier
                .clip(RoundedCornerShape(24.dp))
                .background(OrbiColors.Bg)
                .border(1.5.dp, borderColor, RoundedCornerShape(24.dp))
                .clickable { onOpenApp() }
                .padding(horizontal = 14.dp, vertical = 10.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Orb(vm.orb, 24)
            androidx.compose.foundation.layout.Spacer(Modifier.width(10.dp))
            Text(
                textToShow,
                color = OrbiColors.Text,
                fontSize = 14.sp,
                fontWeight = FontWeight.Medium,
                maxLines = 4,
                overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis,
                modifier = Modifier.weight(1f, fill = false)
            )
            androidx.compose.foundation.layout.Spacer(Modifier.width(8.dp))
            if (isReviewing) {
                IconButton(
                    onClick = { vm.sendDraft() },
                    modifier = Modifier.size(32.dp)
                ) {
                    Icon(Icons.AutoMirrored.Filled.Send, contentDescription = "Send", tint = OrbiColors.Lime)
                }
            }
            IconButton(onClick = onClose, modifier = Modifier.size(28.dp)) {
                Icon(Icons.Filled.Close, contentDescription = "Close", tint = borderColor)
            }
        }
    }
}
