package app.orbiassistant.core

import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import kotlinx.serialization.json.putJsonArray
import kotlinx.serialization.json.putJsonObject

/** One parameter of a phone tool. type = "string" | "integer". */
data class Param(val name: String, val type: String, val description: String, val required: Boolean = true,
                 val enum: List<String>? = null)

data class ToolSpec(val name: String, val description: String, val params: List<Param> = emptyList()) {
    /** JSON-schema "properties" map (shared by the Claude and Gemini tool formats). */
    fun properties(): JsonObject = buildJsonObject {
        for (p in params) putJsonObject(p.name) {
            put("type", p.type)
            put("description", p.description)
            p.enum?.let { values -> putJsonArray("enum") { values.forEach { add(kotlinx.serialization.json.JsonPrimitive(it)) } } }
        }
    }

    fun required(): List<String> = params.filter { it.required }.map { it.name }
}

/** Runs a tool on the phone. The Android app implements it; tests use a fake. Returns a short result text. */
fun interface ToolRunner {
    fun run(name: String, args: JsonObject): String
}

/**
 * The phone versions of Orbi's PC tools (skills.py / tool_table.py).
 */
object PhoneTools {
    val ALL = listOf(
        ToolSpec("open_app", "Open an app installed on the phone by its name, e.g. Spotify, Camera, YouTube.",
            listOf(Param("name", "string", "The app's name as the user said it"))),
        ToolSpec("open_website", "Open a website or URL in the browser.",
            listOf(Param("url", "string", "Full URL or a domain like yle.fi"))),
        ToolSpec("web_search_in_browser", "Open a Google search for the query in the browser.",
            listOf(Param("query", "string", "What to search for"))),
        ToolSpec("play_on_youtube", "Search YouTube for a song or video and open the results.",
            listOf(Param("query", "string", "Song, artist or video"))),
        ToolSpec("set_volume", "Set the phone's media volume in percent (0-100).",
            listOf(Param("percent", "integer", "0 to 100"))),
        ToolSpec("media_control", "Control whatever is playing (music, podcasts, video).",
            listOf(Param("action", "string", "What to do", enum = listOf("play_pause", "next", "previous", "stop")))),
        ToolSpec("set_timer", "Start a countdown timer in the phone's clock app.",
            listOf(Param("seconds", "integer", "Length in seconds"),
                   Param("label", "string", "Optional name for the timer", required = false))),
        ToolSpec("set_alarm", "Set an alarm in the phone's clock app.",
            listOf(Param("hour", "integer", "0-23"), Param("minute", "integer", "0-59"),
                   Param("label", "string", "Optional name for the alarm", required = false))),
        ToolSpec("get_datetime", "Get the current date, time and weekday on the phone."),
        ToolSpec("system_status", "Battery level, charging state and free storage of the phone."),
        ToolSpec("remember", "Save a short note about the user to remember in later chats.",
            listOf(Param("fact", "string", "The note to save"))),
        ToolSpec("recall", "List the saved notes about the user."),
        ToolSpec("read_screen", "Read the text and content from the active app open on the screen."),
        ToolSpec("tap_screen", "Tap or click text, a button, or label visible on the screen.",
            listOf(Param("target", "string", "The text or button label to tap"))),
        ToolSpec("scroll_screen", "Scroll the active app up or down on screen.",
            listOf(Param("direction", "string", "up or down", enum = listOf("down", "up")))),
        ToolSpec("press_home", "Press the phone's Home button."),
        ToolSpec("press_back", "Press the phone's Back button."),
        ToolSpec("open_recents", "Open the phone's recent apps view."),
        ToolSpec("take_screenshot", "Take a screenshot of the phone screen."),
    )

    /** Short status-line text while a tool runs ("live steps"). */
    fun step(name: String, lang: Lang): String = when (name) {
        "open_app" -> lang.t("Opening the app", "Avataan sovellusta")
        "open_website" -> lang.t("Opening the website", "Avataan sivua")
        "web_search_in_browser" -> lang.t("Opening a Google search", "Avataan Google-haku")
        "play_on_youtube" -> lang.t("Searching YouTube", "Haetaan YouTubesta")
        "set_volume" -> lang.t("Setting the volume", "Asetetaan äänenvoimakkuus")
        "media_control" -> lang.t("Controlling media", "Ohjataan toistoa")
        "set_timer" -> lang.t("Starting a timer", "Käynnistetään ajastin")
        "set_alarm" -> lang.t("Setting an alarm", "Asetetaan herätys")
        "web_search" -> lang.t("Searching the web", "Haetaan verkosta")
        "remember" -> lang.t("Saving a note", "Tallennetaan muistiinpano")
        "read_screen" -> lang.t("Reading screen content", "Luetaan ruudun sisältöä")
        "tap_screen" -> lang.t("Tapping screen element", "Painetaan ruudulta")
        "scroll_screen" -> lang.t("Scrolling screen", "Vieritetään ruutua")
        "press_home" -> lang.t("Going Home", "Mennään kotivalikkoon")
        "press_back" -> lang.t("Going Back", "Mennään takaisin")
        "open_recents" -> lang.t("Opening Recent Apps", "Avataan viimeisimmät sovellukset")
        "take_screenshot" -> lang.t("Taking screenshot", "Otetaan kuvakaappaus")
        else -> lang.t("Working: $name", "Työskennellään: $name")
    }
}
