package app.orbiassistant.orbi

import android.app.Application
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import app.orbiassistant.core.Ask
import app.orbiassistant.core.Brain
import app.orbiassistant.core.Chat
import app.orbiassistant.core.ChatStore
import app.orbiassistant.core.ClaudeBrain
import app.orbiassistant.core.Fast
import app.orbiassistant.core.FastCommands
import app.orbiassistant.core.GeminiBrain
import app.orbiassistant.core.Lang
import app.orbiassistant.core.Models
import app.orbiassistant.core.NoteStore
import app.orbiassistant.core.PhoneTools
import app.orbiassistant.core.Provider
import app.orbiassistant.core.Turn
import app.orbiassistant.core.VoiceText
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.io.File
import java.util.UUID

/** Orb colours: lime = ready / listening, amber = thinking, blue = speaking (same as the PC). */
enum class OrbState { READY, LISTENING, THINKING, SPEAKING }

class OrbiViewModel(app: Application) : AndroidViewModel(app), Listener.Callback {
    private val appScope = kotlinx.coroutines.CoroutineScope(Dispatchers.Main + kotlinx.coroutines.SupervisorJob())
    private val prefs = Prefs(app)
    private val keys = SecureKeys(app)
    private val chats = ChatStore(File(app.filesDir, "chats.json"))
    val notes = NoteStore(File(app.filesDir, "memory.json"))
    private val actions = PhoneActions(app, notes)
    private val listener = Listener(app, this)
    private val speaker = Speaker(app) { speaking ->
        viewModelScope.launch(Dispatchers.Main) {
            if (speaking) {
                updateOrb(OrbState.SPEAKING)
            } else if (orb == OrbState.SPEAKING) {
                updateOrb(OrbState.READY)
                onAnswerFinished?.invoke()
            }
        }
    }

    var settings by mutableStateOf(prefs.load()); private set
    var turns by mutableStateOf(listOf<Turn>()); private set
    var draft by mutableStateOf("")
    var status by mutableStateOf(""); private set
    var orb by mutableStateOf(OrbState.READY); private set

    private fun updateOrb(state: OrbState) {
        orb = state
        if (!isAssistMode) {
            val app = getApplication<Application>()
            when (state) {
                OrbState.LISTENING -> {
                    OrbiNotification.show(app, lang.t("Listening…", "Kuunnellaan…"))
                    runCatching { OrbiForegroundService.start(app, lang.t("Listening…", "Kuunnellaan…")) }
                }
                OrbState.THINKING -> {
                    OrbiNotification.show(app, lang.t("Thinking…", "Mietitään…"))
                    runCatching { OrbiForegroundService.start(app, lang.t("Thinking…", "Mietitään…")) }
                }
                OrbState.SPEAKING -> {
                    OrbiNotification.show(app, lang.t("Speaking…", "Puhutaan…"))
                    runCatching { OrbiForegroundService.start(app, lang.t("Speaking…", "Puhutaan…")) }
                }
                OrbState.READY -> {
                    OrbiNotification.clear(app)
                    runCatching { OrbiForegroundService.stop(app) }
                }
            }
        }
    }

    var savedChats by mutableStateOf(listOf<Chat>()); private set

    var onAppSwitched: (() -> Unit)?
        get() = actions.onAppSwitched
        set(value) {
            actions.onAppSwitched = {
                OrbiFloatingOverlay.dismiss(getApplication())
                value?.invoke()
            }
        }

    var onAnswerFinished: (() -> Unit)? = null
    var onSpeechDone: (() -> Unit)? = null
    var isAssistMode = false
    var currentAssistAnswer by mutableStateOf<String?>(null)

    private var chatId = UUID.randomUUID().toString()
    private var chatUpdated = System.currentTimeMillis()
    private var draftSpoken = false          // the text in the box came from the voice
    private var draftBase = ""               // what was in the box before this recording
    private var job: Job? = null

    val lang: Lang get() = settings.lang
    val busy get() = orb == OrbState.THINKING
    
    // Usage stats session state
    var sessionRequests by mutableStateOf(0); private set
    var sessionTokens by mutableStateOf(0); private set

    init {
        if (settings.reopenLastChat) prefs.lastChatId?.let { id -> chats.load().firstOrNull { it.id == id } }?.let { open(it) }
        if (!keys.has(settings.provider)) note(setupHint(settings.provider))
    }

    // ---- settings ----
    fun update(s: Settings) { settings = s; prefs.save(s) }
    fun hasKey(p: Provider, index: Int = 1) = keys.has(p, index)
    fun saveKey(p: Provider, value: String, index: Int = 1) {
        keys.set(p, value, index)
        note(lang.t(
            if (value.isBlank()) "Key $index removed." else "Key $index saved on this phone (encrypted).",
            if (value.isBlank()) "Avain $index poistettu." else "Avain $index tallennettu tähän puhelimeen (salattuna)."
        ))
    }

    fun pickModel(provider: Provider, model: String) {
        update(if (provider == Provider.GEMINI) settings.copy(provider = provider, geminiModel = model)
               else settings.copy(provider = provider, claudeModel = model))
        if (!keys.has(provider)) note(setupHint(provider))
    }

    fun toggleLang() = update(settings.copy(lang = if (lang == Lang.FI) Lang.EN else Lang.FI))
    fun toggleVoice() { update(settings.copy(voiceOn = !settings.voiceOn)); if (!settings.voiceOn) speaker.stop() }

    private fun setupHint(p: Provider) = if (p == Provider.GEMINI)
        lang.t("Gemini needs a free API key: get one at aistudio.google.com > Get API key, then paste it in Settings.",
               "Gemini tarvitsee ilmaisen API-avaimen: hae se osoitteesta aistudio.google.com > Get API key ja liitä asetuksiin.")
    else lang.t("Claude API needs your own API key (uses credits): platform.claude.com > API keys, then paste it in Settings.",
                "Claude API tarvitsee oman API-avaimen (käyttää krediittejä): platform.claude.com > API keys, liitä asetuksiin.")

    // ---- chats ----
    fun newChat() {
        job?.cancel(); speaker.stop()
        chatId = UUID.randomUUID().toString(); turns = emptyList(); status = lang.t("New chat", "Uusi keskustelu"); updateOrb(OrbState.READY)
        draft = ""; draftSpoken = false; draftBase = ""
        prefs.lastChatId = null
    }

    fun refreshChats() { savedChats = chats.load() }

    fun open(c: Chat) {
        chatId = c.id; turns = c.turns; chatUpdated = c.updated; prefs.lastChatId = c.id
        status = ""
    }

    fun deleteChat(c: Chat) { chats.delete(c.id); refreshChats(); if (c.id == chatId) newChat() }

    private fun persist() {
        val first = turns.firstOrNull { it.role == "user" } ?: return
        chatUpdated = System.currentTimeMillis()
        chats.save(Chat(chatId, ChatStore.title(first.text), chatUpdated, turns))
        prefs.lastChatId = chatId
    }

    private fun note(text: String) { turns = turns + Turn("note", text) }

    // ---- sending ----
    fun sendDraft() { val t = draft; val spoken = draftSpoken; draft = ""; draftSpoken = false; send(t, spoken) }

    fun send(raw: String, spoken: Boolean) {
        val text = raw.trim()
        if (text.isEmpty() || busy) return
        speaker.stop()
        if (turns.isNotEmpty() && ChatStore.isStale(Chat(chatId, "", chatUpdated, turns), System.currentTimeMillis())) newChat()
        val fast = FastCommands.parse(text)
        if (fast == Fast.NewChat) { newChat(); return }
        val history = turns
        turns = turns + Turn("user", text, spoken = spoken)
        updateOrb(OrbState.THINKING)
        status = lang.t("Thinking…", "Mietitään…")
        job = appScope.launch {
            try {
                if (fast is Fast.Tool) {
                    val result = withContext(Dispatchers.IO) { actions.run(fast.name, toJson(fast.args)) }
                    answer(result, "Orbi (instant)", spoken)
                } else {
                    val brain = brain()
                    val reply = withContext(Dispatchers.IO) {
                        brain.respond(Ask(history, text, spoken, lang, notes.all(), onStep = { s ->
                            appScope.launch(Dispatchers.Main) { status = s }
                        }))
                    }
                    val totalChars = history.sumOf { it.text.length } + text.length + reply.text.length
                    sessionTokens += totalChars / 4
                    sessionRequests++
                    answer(reply.text, Models.label(reply.model), spoken)
                }
            } catch (e: kotlinx.coroutines.CancellationException) {
                throw e
            } catch (e: Exception) {
                note(e.message ?: e.toString())
                updateOrb(OrbState.READY)
            } finally {
                status = ""
                if (orb == OrbState.THINKING) updateOrb(OrbState.READY)
                persist()
            }
        }
    }

    fun stop() {
        job?.cancel(); speaker.stop(); listener.cancel()
        updateOrb(OrbState.READY); status = ""
    }

    private fun answer(reply: String, model: String, spoken: Boolean) {
        val split = VoiceText.split(reply)
        val textToShow = split.shown.ifBlank { lang.t("(no answer)", "(ei vastausta)") }
        turns = turns + Turn("assistant", textToShow, model = model)
        currentAssistAnswer = textToShow
        updateOrb(OrbState.READY)

        if (!isAssistMode) {
            val app = getApplication<Application>()
            OrbiNotification.showAnswer(app, textToShow)
            android.widget.Toast.makeText(app, "💬 $textToShow", android.widget.Toast.LENGTH_LONG).show()
        }

        val speakText = if (settings.voiceOn) VoiceText.speakable(reply, spoken, settings.readTypedReplies) else null
        if (speakText != null) {
            speaker.speak(speakText, lang, settings.speechRate)
        } else {
            onAnswerFinished?.invoke()
        }
    }

    private fun brain(): Brain {
        val s = settings
        return if (s.provider == Provider.GEMINI) {
            val primaryKey = keys.get(Provider.GEMINI, 1)
            val secondaryKey = keys.get(Provider.GEMINI, 2)
            GeminiBrain(apiKey = primaryKey, model = s.geminiModel, tools = actions, secondaryApiKey = secondaryKey)
        } else {
            ClaudeBrain(keys.get(Provider.CLAUDE, 1), s.claudeModel, actions)
        }
    }

    private fun toJson(m: Map<String, Any>) = JsonObject(m.mapValues { (_, v) ->
        when (v) { is Number -> JsonPrimitive(v); is Boolean -> JsonPrimitive(v); else -> JsonPrimitive(v.toString()) }
    })

    private val silenceHandler = android.os.Handler(android.os.Looper.getMainLooper())
    private val silenceRunnable = Runnable { if (orb == OrbState.LISTENING) talkEnd() }

    // ---- talking (hold the mic button) ----
    fun talkStart() {
        if (busy) return
        if (!listener.available) { note(lang.t("No speech recognition on this phone.", "Tässä puhelimessa ei ole puheentunnistusta.")); return }
        speaker.stop()
        draftBase = draft.trim()
        if (isAssistMode) currentAssistAnswer = null
        updateOrb(OrbState.LISTENING)
        status = lang.t("Listening…", "Kuunnellaan…")
        listener.start(lang, fastSilence = isAssistMode)
        if (isAssistMode) {
            silenceHandler.removeCallbacks(silenceRunnable)
            silenceHandler.postDelayed(silenceRunnable, 3500L)
        }
    }

    fun talkEnd() {
        silenceHandler.removeCallbacks(silenceRunnable)
        if (orb == OrbState.LISTENING) { listener.stop(); status = lang.t("Finishing…", "Viimeistellään…") }
    }

    override fun onPartial(text: String) {
        draft = join(draftBase, text)
        if (isAssistMode) {
            silenceHandler.removeCallbacks(silenceRunnable)
            silenceHandler.postDelayed(silenceRunnable, 1200L)
        }
    }

    override fun onFinal(text: String) {
        silenceHandler.removeCallbacks(silenceRunnable)
        updateOrb(OrbState.READY); status = ""
        if (text.isBlank()) {
            if (isAssistMode) onSpeechDone?.invoke()
            draft = draftBase
            return
        }
        if (settings.reviewSpeech) {
            draft = join(draftBase, text)
            draftSpoken = true
        } else {
            draft = ""
            if (!isAssistMode) {
                val app = getApplication<Application>()
                android.widget.Toast.makeText(app, "🎤 $text", android.widget.Toast.LENGTH_SHORT).show()
            }
            send(join(draftBase, text), spoken = true)
        }
    }

    override fun onError(message: String) {
        silenceHandler.removeCallbacks(silenceRunnable)
        draft = draftBase; updateOrb(OrbState.READY); status = message
        if (isAssistMode) onSpeechDone?.invoke()
    }

    private fun join(a: String, b: String) = listOf(a, b.trim()).filter { it.isNotEmpty() }.joinToString(" ")


    override fun onCleared() {
        if (!isAssistMode) {
            listener.cancel()
            speaker.shutdown()
            OrbiNotification.clear(getApplication())
        }
    }
}
