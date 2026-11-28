package app.orbiassistant.core

import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import java.io.File

@Serializable
data class Chat(val id: String, val title: String, val updated: Long, val turns: List<Turn>)

/**
 * Saved chats (like chats.py): newest first, the newest 50 kept, app notes never saved.
 * A chat idle for 2 hours starts fresh next time (IDLE_RESET_SECONDS on the PC).
 */
class ChatStore(private val file: File) {
    private val json = Json { ignoreUnknownKeys = true; prettyPrint = false }

    fun load(): List<Chat> = runCatching {
        if (file.isFile) json.decodeFromString<List<Chat>>(file.readText()) else emptyList()
    }.getOrElse { emptyList() }

    fun save(chat: Chat) {
        val clean = chat.copy(turns = chat.turns.filter { it.role != "note" })
        if (clean.turns.isEmpty()) return
        val all = listOf(clean) + load().filter { it.id != chat.id }
        write(all.sortedByDescending { it.updated }.take(KEEP))
    }

    fun delete(id: String) = write(load().filter { it.id != id })

    private fun write(chats: List<Chat>) {
        file.parentFile?.mkdirs()
        val tmp = File(file.path + ".tmp")
        tmp.writeText(json.encodeToString(chats))
        if (!tmp.renameTo(file)) { file.writeText(tmp.readText()); tmp.delete() }
    }

    companion object {
        const val KEEP = 50
        const val IDLE_RESET_MS = 2L * 60 * 60 * 1000

        fun title(firstUserText: String): String {
            val t = firstUserText.trim().replace(Regex("\\s+"), " ")
            return if (t.length <= 48) t else t.take(47).trimEnd() + "…"
        }

        fun isStale(chat: Chat, now: Long) = now - chat.updated > IDLE_RESET_MS
    }
}

/** Saved notes about the user (memory.json on the PC). */
class NoteStore(private val file: File) {
    private val json = Json { ignoreUnknownKeys = true }

    fun all(): List<String> = runCatching {
        if (file.isFile) json.decodeFromString<List<String>>(file.readText()) else emptyList()
    }.getOrElse { emptyList() }

    fun add(fact: String): String {
        val f = fact.trim()
        if (f.isEmpty()) return "Nothing to remember."
        val notes = all()
        if (notes.any { it.equals(f, ignoreCase = true) }) return "Already saved."
        file.parentFile?.mkdirs()
        file.writeText(json.encodeToString(notes + f))
        return "Saved: $f"
    }

    fun remove(index: Int) {
        val n = all().toMutableList()
        if (index in n.indices) { n.removeAt(index); file.writeText(json.encodeToString(n)) }
    }
}
