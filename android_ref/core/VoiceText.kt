package app.orbiassistant.core

/** Splits an answer into what is shown and what is read aloud (the "VOICE:" line, like voice.py). */
object VoiceText {
    data class Split(val shown: String, val voice: String?)

    fun split(reply: String): Split {
        val trimmed = reply.trimStart()
        if (!trimmed.startsWith("VOICE:", ignoreCase = true)) return Split(reply.trim(), null)
        val nl = trimmed.indexOf('\n')
        val voice = (if (nl < 0) trimmed.substring(6) else trimmed.substring(6, nl)).trim()
        val shown = if (nl < 0) voice else trimmed.substring(nl + 1).trim()
        return Split(shown.ifEmpty { voice }, voice.ifEmpty { null })
    }

    /** What to read aloud: the VOICE line, else (for spoken messages) the whole reply without markdown. */
    fun speakable(reply: String, spoken: Boolean, readTyped: Boolean): String? {
        val s = split(reply)
        if (!spoken && !readTyped) return null
        return s.voice ?: plain(s.shown).ifBlank { null }
    }

    /** Remove markdown, code and links so the voice never reads symbols aloud. */
    fun plain(text: String): String = text
        .replace(Regex("```[\\s\\S]*?```"), " ")
        .replace(Regex("`([^`]*)`"), "$1")
        .replace(Regex("!?\\[([^\\]]*)]\\([^)]*\\)"), "$1")
        .replace(Regex("https?://\\S+"), " ")
        .replace(Regex("(?m)^\\s{0,3}#{1,6}\\s*"), "")
        .replace(Regex("(?m)^\\s*[-*+]\\s+"), "")
        .replace(Regex("(?m)^\\s*\\|.*\\|\\s*$"), " ")
        .replace(Regex("[*_~>#|]"), "")
        .replace(Regex("[ \\t]+"), " ")
        .replace(Regex("\\n{2,}"), "\n")
        .trim()

    /** Sentence pieces, so speech can start on the first one while the rest is prepared. */
    fun sentences(text: String): List<String> =
        text.split(Regex("(?<=[.!?])\\s+|\\n+")).map { it.trim() }.filter { it.isNotEmpty() }
}
