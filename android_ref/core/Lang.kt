package app.orbiassistant.core

/** Finnish or English, like lang.py in the Windows Orbi. */
enum class Lang(val code: String, val speechTag: String) {
    EN("en", "en-US"),
    FI("fi", "fi-FI");

    fun t(en: String, fi: String): String = if (this == FI) fi else en

    companion object {
        fun of(code: String?): Lang = if (code?.lowercase()?.startsWith("fi") == true) FI else EN
    }
}
