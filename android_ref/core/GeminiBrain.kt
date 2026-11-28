package app.orbiassistant.core

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonArray
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put
import kotlinx.serialization.json.putJsonArray
import kotlinx.serialization.json.putJsonObject

/**
 * Gemini through Google AI Studio's REST API (free key), ported from brain_gemini.py.
 * No Google Search grounding on the free tier, so web questions open a Google search instead.
 */
class GeminiBrain(
    private val apiKey: String,
    override val model: String,
    private val tools: ToolRunner,
    private val secondaryApiKey: String = "",
    private val http: HttpPost = UrlHttp,
    private val sleep: (Long) -> Unit = { Thread.sleep(it) },
) : Brain {
    override val provider = Provider.GEMINI

    override fun respond(ask: Ask): Reply {
        val activeKeys = listOf(apiKey, secondaryApiKey).filter { it.isNotBlank() }
        if (activeKeys.isEmpty()) throw BrainError(ask.lang.t(
            "No Gemini API key yet. Add it in Settings (free from aistudio.google.com).",
            "Gemini API -avainta ei ole vielä. Lisää se asetuksiin (ilmainen: aistudio.google.com)."))
        val contents = mutableListOf<JsonObject>()
        for (t in ask.history) {
            if (t.role == "note" || t.text.isBlank()) continue
            contents += textContent(if (t.role == "assistant") "model" else "user", t.text)
        }
        contents += textContent("user", SystemPrompt.tag(ask.text, ask.spoken))
        val system = SystemPrompt.build(model, provider.maker, ask.lang, ask.notes, webSearch = false)
        var usedModel = model
        var currentTargetModel = model
        repeat(Brain.MAX_ROUNDS) { round ->
            val data: JsonObject
            if (round == 0) {
                // Use the cheapest/highest-limit model as a fallback (3.5 Flash Lite)
                val fallbackModel = "gemini-3.5-flash-lite"
                val modelsToTry = if (model != fallbackModel) listOf(model, fallbackModel) else listOf(model)
                var successData: JsonObject? = null
                var lastErr = ""
                for (m in modelsToTry) {
                    try {
                        successData = post(system, contents, m)
                        currentTargetModel = m
                        break
                    } catch (e: BrainError) {
                        lastErr = e.message ?: ""
                        // Fallback ONLY on Quota Exceeded (429) or Server Busy (503).
                        // DO NOT fallback on 400 or 404 so the user knows if a model is unavailable.
                        if (lastErr.contains("429") || lastErr.contains("503") || lastErr.contains("busy")) {
                            continue
                        } else {
                            throw e
                        }
                    }
                }
                data = successData ?: throw BrainError(lastErr)
            } else {
                data = post(system, contents, currentTargetModel)
            }
            data["modelVersion"]?.jsonPrimitive?.contentOrNull?.let { usedModel = it }
            val cands = data["candidates"] as? JsonArray
            if (cands.isNullOrEmpty()) {
                val why = (data["promptFeedback"] as? JsonObject)?.get("blockReason")?.jsonPrimitive?.contentOrNull
                throw BrainError("Gemini gave no answer (${why ?: "no answer"})")
            }
            val content = (cands[0].jsonObject["content"] as? JsonObject)
                ?: buildJsonObject { put("role", "model"); putJsonArray("parts") {} }
            // keep the content as it came (it holds thought signatures Gemini needs in the next round)
            contents += if (content.containsKey("role")) content else JsonObject(content + ("role" to JsonPrimitive("model")))
            val parts = (content["parts"] as? JsonArray)?.map { it.jsonObject } ?: emptyList()
            val calls = parts.mapNotNull { it["functionCall"] as? JsonObject }
            if (calls.isEmpty()) {
                val text = parts.filter { it["thought"]?.jsonPrimitive?.contentOrNull != "true" }
                    .mapNotNull { it["text"]?.jsonPrimitive?.contentOrNull?.trim() }
                    .filter { it.isNotEmpty() }.joinToString("\n")
                return Reply(text, usedModel)
            }
            val results = buildJsonArray {
                for (call in calls) {
                    val name = call["name"]?.jsonPrimitive?.contentOrNull ?: ""
                    val args = call["args"] as? JsonObject ?: JsonObject(emptyMap())
                    ask.onStep(PhoneTools.step(name, ask.lang))
                    val result = runCatching { tools.run(name, args) }.getOrElse { "Error: ${it.message}" }
                    add(buildJsonObject {
                        putJsonObject("functionResponse") {
                            put("name", name)
                            putJsonObject("response") { put("result", result) }
                        }
                    })
                }
            }
            contents += buildJsonObject { put("role", "user"); put("parts", results) }
        }
        throw BrainError(ask.lang.t("Stopped after too many tool steps.", "Pysähtyi: liian monta työvaihetta."))
    }

    private fun post(system: String, contents: List<JsonObject>, targetModel: String): JsonObject {
        val keys = listOf(apiKey, secondaryApiKey).filter { it.isNotBlank() }
        var lastErr = ""
        for (k in keys) {
            val body = buildJsonObject {
                putJsonObject("systemInstruction") { putJsonArray("parts") { add(buildJsonObject { put("text", system) }) } }
                put("contents", JsonArray(contents))
                put("tools", declarations())
            }
            var code = 0
            var text = ""
            for ((i, wait) in RETRY_WAITS_MS.withIndex()) {
                val r = http.post(API.format(targetModel),
                    mapOf("Content-Type" to "application/json", "x-goog-api-key" to k), body.toString())
                code = r.first; text = r.second
                if (code !in BUSY_CODES || i == RETRY_WAITS_MS.lastIndex) break
                sleep(wait)
            }
            val json = runCatching { Json.parseToJsonElement(text).jsonObject }.getOrNull()
            if (code in 200..299 && json != null) {
                return json
            }
            val msg = (json?.get("error") as? JsonObject)?.get("message")?.jsonPrimitive?.contentOrNull ?: "HTTP $code"
            lastErr = when {
                code in BUSY_CODES -> "Google's Gemini servers are busy right now (tried ${RETRY_WAITS_MS.size} times). Try again in a minute, or pick Claude API in the AI menu."
                code == 429 -> "Gemini 429 quota: free limit for $targetModel used up ($msg)"
                else -> "Gemini $code: $msg"
            }
            if (code == 400 || code == 404) break // Do not try the backup key for model not found/invalid errors
        }
        throw BrainError(lastErr)
    }

    companion object {
        val RETRY_WAITS_MS = listOf(1500L, 4000L, 8000L, 0L)   // 4 tries, about 14 s of waiting at most
        val BUSY_CODES = setOf(500, 503)
        const val API = "https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent"

        fun textContent(role: String, text: String) = buildJsonObject {
            put("role", role)
            putJsonArray("parts") { add(buildJsonObject { put("text", text) }) }
        }

        fun declarations(): JsonArray = buildJsonArray {
            add(buildJsonObject {
                putJsonArray("functionDeclarations") {
                    for (t in PhoneTools.ALL) add(buildJsonObject {
                        put("name", t.name)
                        put("description", t.description)
                        if (t.params.isNotEmpty()) putJsonObject("parameters") {
                            put("type", "object")
                            put("properties", t.properties())
                            putJsonArray("required") { t.required().forEach { add(JsonPrimitive(it)) } }
                        }
                    })
                }
            })
        }
    }
}
