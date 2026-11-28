package app.orbiassistant.orbi

import android.accessibilityservice.AccessibilityService
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.media.AudioManager
import android.net.Uri
import android.os.BatteryManager
import android.os.Environment
import android.os.StatFs
import android.provider.AlarmClock
import android.view.KeyEvent
import app.orbiassistant.core.FastCommands
import app.orbiassistant.core.NoteStore
import app.orbiassistant.core.ToolRunner
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.intOrNull
import kotlinx.serialization.json.jsonPrimitive
import java.net.URLEncoder
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** The phone tools (skills.py on the PC). Each returns a short text the AI reads. */
class PhoneActions(private val ctx: Context, private val notes: NoteStore) : ToolRunner {
    private val audio = ctx.getSystemService(Context.AUDIO_SERVICE) as AudioManager
    var onAppSwitched: (() -> Unit)? = null

    override fun run(name: String, args: JsonObject): String {
        fun str(k: String) = args[k]?.jsonPrimitive?.contentOrNull?.trim().orEmpty()
        fun int(k: String) = args[k]?.jsonPrimitive?.let { it.intOrNull ?: it.contentOrNull?.toDoubleOrNull()?.toInt() }
        return when (name) {
            "open_app" -> openApp(str("name"))
            "open_website" -> openUrl(str("url"))
            "web_search_in_browser" -> openUrl("https://www.google.com/search?q=" + enc(str("query")))
            "play_on_youtube" -> openUrl("https://www.youtube.com/results?search_query=" + enc(str("query")))
            "set_volume" -> setVolume(int("percent") ?: return "Missing percent")
            "media_control" -> media(str("action"))
            "set_timer" -> setTimer(int("seconds") ?: return "Missing seconds", str("label"))
            "set_alarm" -> setAlarm(int("hour") ?: return "Missing hour", int("minute") ?: 0, str("label"))
            "get_datetime" -> SimpleDateFormat("EEEE d MMMM yyyy, HH:mm", Locale.getDefault()).format(Date())
            "system_status" -> status()
            "remember" -> notes.add(str("fact"))
            "recall" -> notes.all().let { if (it.isEmpty()) "No saved notes." else it.joinToString("\n") { n -> "- $n" } }
            "read_screen" -> readScreen()
            "tap_screen" -> tapScreen(str("target"))
            "scroll_screen" -> scrollScreen(str("direction") != "up")
            "press_home" -> globalAction(AccessibilityService.GLOBAL_ACTION_HOME, "Pressed Home")
            "press_back" -> globalAction(AccessibilityService.GLOBAL_ACTION_BACK, "Pressed Back")
            "open_recents" -> globalAction(AccessibilityService.GLOBAL_ACTION_RECENTS, "Opened Recent Apps")
            "take_screenshot" -> if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.P) {
                globalAction(AccessibilityService.GLOBAL_ACTION_TAKE_SCREENSHOT, "Took screenshot")
            } else "Screenshots via accessibility require Android 9+"
            else -> "Unknown tool: $name"
        }
    }

    private fun readScreen(): String {
        val s = OrbiAccessibilityService.instance
            ?: return "Accessibility Service is off. Enable Orbi in Settings > Accessibility to let Orbi read the screen."
        return s.readScreenText()
    }

    private fun tapScreen(target: String): String {
        if (target.isEmpty()) return "Missing target text to tap."
        val s = OrbiAccessibilityService.instance
            ?: return "Accessibility Service is off. Enable Orbi in Settings > Accessibility to tap screen items."
        val ok = s.tapText(target)
        return if (ok) "Tapped \"$target\" on screen." else "Could not find \"$target\" on screen."
    }

    private fun scrollScreen(forward: Boolean): String {
        val s = OrbiAccessibilityService.instance
            ?: return "Accessibility Service is off. Enable Orbi in Settings > Accessibility to scroll the screen."
        val ok = s.scroll(forward)
        onAppSwitched?.invoke()
        return if (ok) "Scrolled screen ${if (forward) "down" else "up"}." else "Could not scroll screen."
    }

    private fun globalAction(action: Int, ok: String): String {
        val s = OrbiAccessibilityService.instance
            ?: return "Accessibility Service is off. Enable Orbi in Settings > Accessibility to perform device actions."
        val done = s.performGlobal(action)
        if (done) onAppSwitched?.invoke()
        return if (done) ok else "Failed to perform action."
    }

    /** Matches the spoken name against launchable apps: exact label, then starts-with, then contains. Fallback to website. */
    private fun openApp(spoken: String): String {
        if (spoken.isEmpty()) return "Missing app name"
        val pm = ctx.packageManager
        val launcher = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
        val apps = pm.queryIntentActivities(launcher, PackageManager.MATCH_ALL)
            .map { it.loadLabel(pm).toString() to it.activityInfo.packageName }
        val want = spoken.lowercase(Locale.getDefault()).removeSuffix(" app").removeSuffix(" sovellus")
        val hit = apps.firstOrNull { it.first.lowercase() == want }
            ?: apps.firstOrNull { it.first.lowercase().startsWith(want) }
            ?: apps.firstOrNull { it.first.lowercase().contains(want) }
            ?: apps.firstOrNull { it.second.lowercase().contains(want.replace(" ", "")) }
        if (hit != null) {
            val intent = pm.getLaunchIntentForPackage(hit.second)
            if (intent != null) return start(intent, "Opened ${hit.first}.")
        }
        val site = FastCommands.SITES[want]
        if (site != null) return openUrl(site)
        return "No app called \"$spoken\" on this phone."
    }

    private fun openUrl(raw: String): String {
        if (raw.isEmpty()) return "Missing URL"
        val url = if (raw.startsWith("http://") || raw.startsWith("https://")) raw else "https://$raw"
        return start(Intent(Intent.ACTION_VIEW, Uri.parse(url)), "Opened $url")
    }

    private fun setVolume(percent: Int): String {
        val max = audio.getStreamMaxVolume(AudioManager.STREAM_MUSIC)
        val p = percent.coerceIn(0, 100)
        audio.setStreamVolume(AudioManager.STREAM_MUSIC, Math.round(max * p / 100f), AudioManager.FLAG_SHOW_UI)
        return "Media volume set to $p%."
    }

    private fun media(action: String): String {
        val code = when (action) {
            "next" -> KeyEvent.KEYCODE_MEDIA_NEXT
            "previous" -> KeyEvent.KEYCODE_MEDIA_PREVIOUS
            "stop" -> KeyEvent.KEYCODE_MEDIA_STOP
            else -> KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE
        }
        audio.dispatchMediaKeyEvent(KeyEvent(KeyEvent.ACTION_DOWN, code))
        audio.dispatchMediaKeyEvent(KeyEvent(KeyEvent.ACTION_UP, code))
        return "Sent $action to the media player."
    }

    private fun setTimer(seconds: Int, label: String): String {
        if (seconds <= 0) return "The timer needs a length."
        val i = Intent(AlarmClock.ACTION_SET_TIMER)
            .putExtra(AlarmClock.EXTRA_LENGTH, seconds)
            .putExtra(AlarmClock.EXTRA_SKIP_UI, true)
        if (label.isNotEmpty()) i.putExtra(AlarmClock.EXTRA_MESSAGE, label)
        val m = seconds / 60; val s = seconds % 60
        return start(i, "Timer started: ${if (m > 0) "$m min " else ""}${if (s > 0) "$s s" else ""}".trim())
    }

    private fun setAlarm(hour: Int, minute: Int, label: String): String {
        val i = Intent(AlarmClock.ACTION_SET_ALARM)
            .putExtra(AlarmClock.EXTRA_HOUR, hour.coerceIn(0, 23))
            .putExtra(AlarmClock.EXTRA_MINUTES, minute.coerceIn(0, 59))
            .putExtra(AlarmClock.EXTRA_SKIP_UI, true)
        if (label.isNotEmpty()) i.putExtra(AlarmClock.EXTRA_MESSAGE, label)
        return start(i, "Alarm set for %02d:%02d.".format(hour, minute))
    }

    private fun status(): String {
        val bm = ctx.getSystemService(Context.BATTERY_SERVICE) as BatteryManager
        val level = bm.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)
        val charging = bm.isCharging
        val st = StatFs(Environment.getDataDirectory().path)
        val freeGb = st.availableBytes / 1_000_000_000.0
        return "Battery $level%${if (charging) ", charging" else ""}. Free storage %.1f GB.".format(freeGb)
    }

    private fun start(intent: Intent, ok: String): String = try {
        ctx.startActivity(intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        onAppSwitched?.invoke()
        ok
    } catch (e: ActivityNotFoundException) {
        "No app on this phone can do that."
    } catch (e: SecurityException) {
        "Android blocked that: ${e.message}"
    }

    private fun enc(s: String) = URLEncoder.encode(s, "UTF-8")
}
