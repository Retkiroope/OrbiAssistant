package app.orbiassistant.orbi

import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import app.orbiassistant.core.Lang
import app.orbiassistant.core.VoiceText
import java.util.Locale

/**
 * Hold-to-talk speech input (recorder.py + Google speech on the PC). Android's own recognizer, so nothing
 * extra to install. Must be used from the main thread.
 */
class Listener(private val ctx: Context, private val cb: Callback) {
    interface Callback {
        fun onPartial(text: String)
        fun onFinal(text: String)
        fun onError(message: String)
        fun onLevel(rms: Float) {}
    }

    private var rec: SpeechRecognizer? = null
    val available get() = SpeechRecognizer.isRecognitionAvailable(ctx)

    fun start(lang: Lang, fastSilence: Boolean = false) {
        stopNow()
        val r = SpeechRecognizer.createSpeechRecognizer(ctx)
        rec = r
        r.setRecognitionListener(object : RecognitionListener {
            override fun onReadyForSpeech(params: Bundle?) {}
            override fun onBeginningOfSpeech() {}
            override fun onRmsChanged(rmsdB: Float) = cb.onLevel(rmsdB)
            override fun onBufferReceived(buffer: ByteArray?) {}
            override fun onEndOfSpeech() {}
            override fun onEvent(eventType: Int, params: Bundle?) {}
            override fun onPartialResults(partialResults: Bundle?) {
                best(partialResults)?.let(cb::onPartial)
            }
            override fun onResults(results: Bundle?) {
                cb.onFinal(best(results).orEmpty())
            }
            override fun onError(error: Int) {
                cb.onError(when (error) {
                    SpeechRecognizer.ERROR_NO_MATCH, SpeechRecognizer.ERROR_SPEECH_TIMEOUT ->
                        lang.t("Didn't catch that.", "En saanut selvää.")
                    SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS ->
                        lang.t("Orbi needs the microphone permission.", "Orbi tarvitsee mikrofonin luvan.")
                    SpeechRecognizer.ERROR_NETWORK, SpeechRecognizer.ERROR_NETWORK_TIMEOUT ->
                        lang.t("Speech recognition needs a network connection.", "Puheentunnistus tarvitsee verkkoyhteyden.")
                    else -> lang.t("Speech recognition error ($error).", "Puheentunnistuksen virhe ($error).")
                })
            }
        })
        val silenceMs = if (fastSilence) 1200L else 4000L
        r.startListening(Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
            .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            .putExtra(RecognizerIntent.EXTRA_LANGUAGE, lang.speechTag)
            .putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true)
            .putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_COMPLETE_SILENCE_LENGTH_MILLIS, silenceMs)
            .putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_POSSIBLY_COMPLETE_SILENCE_LENGTH_MILLIS, silenceMs))
    }

    /** Let go of the talk button: finish and deliver what was heard. */
    fun stop() { rec?.stopListening() }

    fun cancel() = stopNow()

    private fun stopNow() {
        rec?.run { cancel(); destroy() }
        rec = null
    }

    private fun best(b: Bundle?) =
        b?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull()?.takeIf { it.isNotBlank() }
}

/** Reads answers aloud sentence by sentence (voice.py). Uses the phone's own text-to-speech voices. */
class Speaker(ctx: Context, private val onSpeaking: (Boolean) -> Unit) {
    private var ready = false
    private var pending: Pair<String, Lang>? = null
    private var rate = 1.0f
    private val tts: TextToSpeech = TextToSpeech(ctx.applicationContext) { status ->
        ready = status == TextToSpeech.SUCCESS
        pending?.let { (t, l) -> speak(t, l, rate) }
        pending = null
    }

    init {
        tts.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
            override fun onStart(utteranceId: String?) = onSpeaking(true)
            override fun onDone(utteranceId: String?) { if (utteranceId == LAST) onSpeaking(false) }
            @Deprecated("Deprecated in Java")
            override fun onError(utteranceId: String?) = onSpeaking(false)
        })
    }

    fun speak(text: String, lang: Lang, rate: Float) {
        this.rate = rate
        if (!ready) { pending = text to lang; return }
        tts.language = if (lang == Lang.FI) Locale("fi", "FI") else Locale.UK
        tts.setSpeechRate(rate)
        val parts = VoiceText.sentences(text)
        parts.forEachIndexed { i, s ->
            tts.speak(s, if (i == 0) TextToSpeech.QUEUE_FLUSH else TextToSpeech.QUEUE_ADD, null,
                if (i == parts.lastIndex) LAST else "orbi_$i")
        }
    }

    fun stop() { tts.stop(); onSpeaking(false) }

    fun shutdown() = tts.shutdown()

    private companion object { const val LAST = "orbi_last" }
}
