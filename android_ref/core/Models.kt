package app.orbiassistant.core

/** Which AI answers. Android has no Claude Code / Antigravity / OpenCode CLIs, so only the API brains exist. */
enum class Provider(val id: String, val maker: String) {
    GEMINI("gemini", "Google"),
    CLAUDE("claude", "Anthropic");

    companion object {
        fun of(id: String?): Provider = entries.firstOrNull { it.id == id } ?: GEMINI
    }
}

data class ModelInfo(val id: String, val label: String, val provider: Provider, val hint: String, val isFree: Boolean)

object Models {
    val GEMINI = listOf(
        ModelInfo("gemini-3.8-flash", "Gemini 3.8 Flash", Provider.GEMINI,
            "Google AI Studio key. Fast chat and phone commands.", true),
        ModelInfo("gemini-4-hydrogen", "Gemini 4 Hydrogen", Provider.GEMINI,
            "Google AI Studio key. Experimental future model.", true),
        ModelInfo("gemini-3.6-flash", "Gemini 3.6 Flash", Provider.GEMINI,
            "Google AI Studio key. Fast fallback model.", true),
        ModelInfo("gemini-3-flash", "Gemini 3 Flash", Provider.GEMINI,
            "Google AI Studio key. Stable V3 Flash model.", true),
        ModelInfo("gemini-3.5-flash-lite", "Gemini 3.5 Flash Lite", Provider.GEMINI,
            "Google AI Studio key. Ultra-fast lightweight model.", true),
        ModelInfo("gemini-3.1-flash-lite", "Gemini 3.1 Flash Lite", Provider.GEMINI,
            "Google AI Studio key. Fast lightweight preview.", true),
        ModelInfo("gemini-3.1-pro-preview", "Gemini 3.1 Pro Preview", Provider.GEMINI,
            "Google AI Studio key. Advanced reasoning Pro model.", false),
        ModelInfo("gemini-robotics-er-2-preview", "Gemini Robotics ER 2 Preview", Provider.GEMINI,
            "Google AI Studio key. Embodied reasoning.", false),
    )
    val CLAUDE = listOf(
        ModelInfo("claude-opus-5-5", "Opus 5.5", Provider.CLAUDE, "Smartest Claude (highest credit cost).", false),
        ModelInfo("claude-sonnet-5-5", "Sonnet 5.5", Provider.CLAUDE, "Balanced smarts and cost.", false),
        ModelInfo("claude-haiku-5-5", "Haiku 5.5", Provider.CLAUDE, "Fastest and cheapest Claude.", false),
    )
    val ALL = GEMINI + CLAUDE

    fun forProvider(p: Provider, freeOnly: Boolean = false): List<ModelInfo> {
        val list = if (p == Provider.GEMINI) GEMINI else CLAUDE
        return if (freeOnly) list.filter { it.isFree } else list
    }

    fun default(p: Provider) = forProvider(p).first().id

    /** An unknown or old saved model id falls back to the provider's default, like brain_gemini.model. */
    fun resolve(p: Provider, id: String?): String = forProvider(p).firstOrNull { it.id == id }?.id ?: default(p)

    fun label(id: String): String {
        // Find exact match first
        var m = ALL.firstOrNull { it.id == id }
        // If not found, try to find a partial match (e.g. if Google replies "models/gemini-3.6-flash")
        if (m == null) {
            val baseId = id.substringAfter("models/")
            m = ALL.firstOrNull { it.id == baseId }
        }
        if (m != null) {
            return if (m.provider == Provider.GEMINI) "${m.label} API" else "${m.label} (Claude API)"
        }

        // Fallback formatting for completely unknown models that Google routes us to
        val cleanName = id.substringAfter("models/")
        val formatted = cleanName.split("-").joinToString(" ") { word -> word.replaceFirstChar { it.uppercase() } }
        return "$formatted API"
    }
}
