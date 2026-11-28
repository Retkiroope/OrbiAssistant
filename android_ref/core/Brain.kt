package app.orbiassistant.core

/** One finished chat turn as the user sees it. role = "user" | "assistant" | "note" (app messages, never sent). */
@kotlinx.serialization.Serializable
data class Turn(val role: String, val text: String, val model: String? = null, val spoken: Boolean = false)

data class Reply(val text: String, val model: String)

class BrainError(message: String) : RuntimeException(message)

/** Everything a brain needs for one answer. */
data class Ask(
    val history: List<Turn>,      // earlier turns of this chat (notes are skipped)
    val text: String,             // the new user message
    val spoken: Boolean,
    val lang: Lang,
    val notes: List<String>,      // saved notes about the user
    val onStep: (String) -> Unit = {},
)

/** An AI that answers with the phone tools. Stateless: the chat history is passed in every time. */
interface Brain {
    val provider: Provider
    val model: String
    fun respond(ask: Ask): Reply

    companion object {
        const val MAX_ROUNDS = 10      // tool rounds per message, like the PC brains
    }
}
