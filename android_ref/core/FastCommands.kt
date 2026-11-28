package app.orbiassistant.core

/**
 * Instant commands that need no AI (fast_commands.py): they run in a few milliseconds, cost nothing and
 * work without a key. Anything not matched here goes to the AI.
 */
sealed class Fast {
    data class Tool(val name: String, val args: Map<String, Any>) : Fast()
    data object NewChat : Fast()
}

object FastCommands {
    private val POLITE = Regex(
        "^(?:hey\\s+orbi[\\s,]+|orbi[\\s,]+)?(?:please\\s+|can\\s+you\\s+|could\\s+you\\s+|would\\s+you\\s+|voisitko\\s+|voitko\\s+|voisitsä\\s+|pystytkö\\s+|ole\\s+hyvä\\s+ja\\s+)+",
        RegexOption.IGNORE_CASE)
    private val TRAIL = Regex("[\\s,]+(?:please|thanks|thank you|kiitos|kiitti)[.!?]*$", RegexOption.IGNORE_CASE)
    private val DOMAIN = Regex(
        "^(?:https?://)?(?:www\\.)?[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\\.[a-z0-9-]+)*\\.(?:com|org|net|io|dev|ai|app|gg|tv|fi|se|de|uk|eu|co|me|xyz|info)(?:/\\S*)?$",
        RegexOption.IGNORE_CASE)

    /** Words for fallback websites if an app is not installed. */
    val SITES = mapOf(
        "youtube" to "https://www.youtube.com", "google" to "https://www.google.com",
        "gmail" to "https://mail.google.com", "yle" to "https://yle.fi", "areena" to "https://areena.yle.fi",
        "ilmatieteen laitos" to "https://www.ilmatieteenlaitos.fi", "netflix" to "https://www.netflix.com",
        "facebook" to "https://www.facebook.com",
    )

    /** Known app names for single-word spoken commands (e.g. "spotify", "kamera", "gmail"). */
    private val KNOWN_APPS = setOf(
        "spotify", "camera", "kamera", "youtube", "whatsapp", "instagram", "tiktok", "facebook",
        "twitter", "x", "calculator", "laskin", "clock", "kello", "gallery", "galleria", "photos", "kuvat",
        "settings", "asetukset", "chrome", "browser", "selain", "maps", "kartat", "mail", "gmail",
        "sähköposti", "telegram", "signal", "discord", "reddit", "netflix", "areena", "yle", "ruutu", "katsomo"
    )

    /** Common speech recognition mishearings mapped to their intended words. */
    private val PHONETIC_FIXES = mapOf(
        "spotifai" to "spotify", "spoti fai" to "spotify", "spotifee" to "spotify", "spot high" to "spotify", "spotifi" to "spotify",
        "yutuup" to "youtube", "you tube" to "youtube", "yutuubi" to "youtube", "juutuubi" to "youtube", "youtub" to "youtube",
        "wat sapp" to "whatsapp", "whats app" to "whatsapp", "vatsappi" to "whatsapp", "vat sap" to "whatsapp", "whatapp" to "whatsapp",
        "tik tok" to "tiktok", "tik toki" to "tiktok", "tick tock" to "tiktok",
        "insta" to "instagram", "insta gram" to "instagram", "in sta" to "instagram",
        "g mail" to "gmail", "gmaiil" to "gmail", "gee mail" to "gmail",
        "face book" to "facebook", "feisbuuk" to "facebook",
        "snap chat" to "snapchat", "snäppi" to "snapchat",
        "net flix" to "netflix", "netfliksi" to "netflix",
        "dis cord" to "discord", "tiskord" to "discord",
        "opwn" to "open", "opem" to "open", "ope" to "open", "openn" to "open",
        "avaas" to "avaa", "avaatko" to "avaa",
        "taymer" to "timer", "tiimeri" to "timer", "tiimer" to "timer",
        "alaarmi" to "alarm", "alaarm" to "alarm", "hälytys" to "alarm"
    )

    private fun levenshtein(s1: String, s2: String): Int {
        val dp = Array(s1.length + 1) { IntArray(s2.length + 1) }
        for (i in 0..s1.length) dp[i][0] = i
        for (j in 0..s2.length) dp[0][j] = j
        for (i in 1..s1.length) {
            for (j in 1..s2.length) {
                val cost = if (s1[i - 1] == s2[j - 1]) 0 else 1
                dp[i][j] = minOf(
                    dp[i - 1][j] + 1,
                    dp[i][j - 1] + 1,
                    dp[i - 1][j - 1] + cost
                )
            }
        }
        return dp[s1.length][s2.length]
    }

    fun normalizeSpeech(low: String): String {
        var text = low
        for ((wrong, right) in PHONETIC_FIXES) {
            text = text.replace(wrong, right)
        }
        return text
    }

    fun fuzzyApp(word: String): String {
        val clean = word.lowercase().trim()
        val direct = PHONETIC_FIXES[clean] ?: KNOWN_APPS.find { it == clean }
        if (direct != null) return direct
        return KNOWN_APPS.minByOrNull { levenshtein(clean, it) }
            ?.takeIf { levenshtein(clean, it) <= 2 && clean.length >= 4 }
            ?: clean
    }

    fun parse(input: String): Fast? {
        var raw = input.trim().trimEnd('.', '!', '?')
        raw = POLITE.replace(raw, "").let { TRAIL.replace(it, "") }.trim()
        if (raw.isEmpty()) return null
        var low = raw.lowercase()
        low = normalizeSpeech(low)

        if (low.matches(Regex("new (?:chat|conversation)|uusi keskustelu|uusi"))) return Fast.NewChat

        // time & date
        if (low.matches(Regex("(?:what(?:'s| is) the )?time(?: is it)?|what time is it|paljonko kello on|mitä kello on|mikä kello on|kello|pvm|päivämäärä|mikä päivä tänään on|what day is it"))) {
            return Fast.Tool("get_datetime", emptyMap())
        }

        // system status & battery
        if (low.matches(Regex("(?:paljonko\\s+)?akku(?:a)?(?:\\s+on)?(?:\\s+jäljellä)?|akun\\s+varaus|battery(?:\\s+status)?|how\\s+much\\s+battery|järjestelmän\\s+tila|system\\s+status"))) {
            return Fast.Tool("system_status", emptyMap())
        }

        // navigation & global actions
        if (low.matches(Regex("koti|kotisivu|kotivalikko|mene kotiin|palaa kotiin|home|go home|home screen"))) {
            return Fast.Tool("press_home", emptyMap())
        }
        if (low.matches(Regex("takaisin|palaa|go back|back"))) {
            return Fast.Tool("press_back", emptyMap())
        }
        if (low.matches(Regex("viimeisimmät(?: sovellukset)?|recents|recent apps"))) {
            return Fast.Tool("open_recents", emptyMap())
        }
        if (low.matches(Regex("ota (?:kuva|kuvakaappaus|ruudunkaappaus)|kuvakaappaus|ruudunkaappaus|screenshot|take screenshot"))) {
            return Fast.Tool("take_screenshot", emptyMap())
        }

        // screen reading & accessibility interaction
        if (low.matches(Regex("lue (?:näyttö|ruutu|teksti|näytön sisältö)|mitä näytöllä (?:lukee|on)|read (?:the )?screen|read text"))) {
            return Fast.Tool("read_screen", emptyMap())
        }
        Regex("^(?:paina|napauta|klikkaa|tap|click)\\s+(.+)$", RegexOption.IGNORE_CASE).find(raw)?.let {
            return Fast.Tool("tap_screen", mapOf("target" to it.groupValues[1].trim()))
        }
        if (low.matches(Regex("vieritä|skrollaa|scroll|scroll this reel|vieritä alaspäin|skrollaa alaspäin|scroll down"))) {
            return Fast.Tool("scroll_screen", mapOf("direction" to "down"))
        }
        if (low.matches(Regex("vieritä ylöspäin|skrollaa ylöspäin|scroll up"))) {
            return Fast.Tool("scroll_screen", mapOf("direction" to "up"))
        }

        // memory & notes
        Regex("^(?:muista että|muista|tallenna muistiinpano|remember that|remember)\\s+(.+)$", RegexOption.IGNORE_CASE).find(raw)?.let {
            return Fast.Tool("remember", mapOf("fact" to it.groupValues[1].trim()))
        }
        if (low.matches(Regex("mitä muistat|näytä muistiinpanot|muistiinpanot|recall|saved notes|what do you remember"))) {
            return Fast.Tool("recall", emptyMap())
        }

        // volume
        Regex("(?:(?:set|change|put|turn|aseta|säädä)\\s+)?(?:the\\s+)?(?:volume|sound|äänenvoimakkuus|volyymi|äänet|ääni)(?:\\s+(?:to|at|tasolle))?\\s+(\\d{1,3})\\s*(?:%|percent|prosenttia)?")
            .matchEntire(low)?.let { return Fast.Tool("set_volume", mapOf("percent" to it.groupValues[1].toInt().coerceIn(0, 100))) }
        if (low.matches(Regex("mute(?: the)?(?: sound| volume| phone)?|mykistä|äänet pois|hiljennä"))) {
            return Fast.Tool("set_volume", mapOf("percent" to 0))
        }

        // media
        if (low.matches(Regex("(?:pause|play|resume)(?: the)?(?: music| song| video| podcast| spotify)?|tauko|jatka(?: musiikkia| toistoa)?"))) {
            return Fast.Tool("media_control", mapOf("action" to "play_pause"))
        }
        if (low.matches(Regex("(?:next|skip)(?: the)?(?: song| track| video)?|seuraava(?: kappale| biisi)?"))) {
            return Fast.Tool("media_control", mapOf("action" to "next"))
        }
        if (low.matches(Regex("(?:previous|prev|last)(?: song| track| video)?|edellinen(?: kappale| biisi)?"))) {
            return Fast.Tool("media_control", mapOf("action" to "previous"))
        }
        if (low.matches(Regex("stop(?: the)? (?:music|playback|song)|lopeta (?:musiikki|toisto)"))) {
            return Fast.Tool("media_control", mapOf("action" to "stop"))
        }

        // timer: "set a timer for 5 minutes", "10 min timer", "ajastin 5 minuuttia"
        if (Regex("\\b(timer|ajastin)\\b").containsMatchIn(low)) {
            val secs = durationSeconds(low)
            if (secs > 0) {
                val label = Regex("\\b(?:for|called|named)\\s+([a-zäöå][a-zäöå '\\-]{1,40})$").find(low)?.groupValues?.get(1)
                    ?.takeIf { durationSeconds(it) == 0 }
                return Fast.Tool("set_timer", buildMap { put("seconds", secs); label?.let { put("label", it) } })
            }
        }

        // alarm: "set alarm for 07:00", "herätys 7:00", "herätys klo 7:30"
        Regex("^(?:set\\s+alarm\\s+for|herätys\\s+(?:klo\\s+)?|hälytys\\s+(?:klo\\s+)?)\\s*(\\d{1,2})[:. ](\\d{2})$").find(low)?.let {
            val h = it.groupValues[1].toInt().coerceIn(0, 23)
            val m = it.groupValues[2].toInt().coerceIn(0, 59)
            return Fast.Tool("set_alarm", mapOf("hour" to h, "minute" to m))
        }

        // search
        Regex("^(?:google|search google for|search (?:the )?web for|googlaa|hae googlesta)\\s+(.+)$", RegexOption.IGNORE_CASE)
            .find(raw)?.let { return Fast.Tool("web_search_in_browser", mapOf("query" to it.groupValues[1])) }
        (Regex("^(?:play|search|soita|etsi)\\s+(.+?)\\s+(?:on youtube|in youtube|youtubessa|youtubesta)$", RegexOption.IGNORE_CASE).find(raw)
            ?: Regex("^(?:youtube|search youtube for|etsi youtubesta)\\s+(.+)$", RegexOption.IGNORE_CASE).find(raw))
            ?.let { return Fast.Tool("play_on_youtube", mapOf("query" to it.groupValues[1])) }

        // Explicit website request ("mene sivulle yle.fi", "go to domain.com")
        Regex("^(?:go to|mene sivulle)\\s+(.+)$", RegexOption.IGNORE_CASE).find(low)?.let {
            val target = it.groupValues[1].trim()
            if (DOMAIN.matches(target)) return Fast.Tool("open_website", mapOf("url" to target))
        }

        // open app / site: prioritize installed app first!
        Regex("^(?:open|launch|start|go to|avaa|käynnistä|mene|hope|opwn|avaas|avaatko)\\s+(?:my\\s+|the\\s+)?(.+)$", RegexOption.IGNORE_CASE).find(low)?.let {
            val target = it.groupValues[1].trim().removeSuffix(" app").removeSuffix(" sovellus").trim()
            if (target.isEmpty() || target.split(" ").size > 4) return null
            if (DOMAIN.matches(target)) return Fast.Tool("open_website", mapOf("url" to target))
            val fixedApp = fuzzyApp(target)
            return Fast.Tool("open_app", mapOf("name" to fixedApp))
        }

        // Single-word app matches (e.g. "spotify", "youtube", "gmail", "camera")
        val fixedSingle = fuzzyApp(low)
        if (KNOWN_APPS.contains(fixedSingle)) {
            return Fast.Tool("open_app", mapOf("name" to fixedSingle))
        }

        return null
    }

    /** "1h 20m", "5 minutes", "90 sekuntia" -> seconds. 0 = none found. */
    fun durationSeconds(low: String): Int {
        var total = 0.0
        Regex("(\\d+(?:[.,]\\d+)?)[\\s-]*(hours?|hrs?|h|tuntia|tunti|tunnin|minutes?|mins?|m|minuuttia|minuutti|minuutin|seconds?|secs?|s|sekuntia|sekunti|sekunnin)\\b")
            .findAll(low).forEach { m ->
                val n = m.groupValues[1].replace(',', '.').toDouble()
                val u = m.groupValues[2]
                total += when {
                    u.startsWith("h") || u.startsWith("tun") -> n * 3600
                    u.startsWith("s") -> n
                    else -> n * 60
                }
            }
        return total.toInt()
    }
}
