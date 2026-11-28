package app.orbiassistant.core

import com.anthropic.client.AnthropicClient
import com.anthropic.client.okhttp.AnthropicOkHttpClient
import com.anthropic.core.JsonValue
import com.anthropic.errors.AnthropicServiceException
import com.anthropic.errors.UnauthorizedException
import com.anthropic.errors.RateLimitException
import com.anthropic.models.beta.messages.BetaCacheControlEphemeral
import com.anthropic.models.beta.messages.BetaContentBlockParam
import com.anthropic.models.beta.messages.BetaMessageParam
import com.anthropic.models.beta.messages.BetaOutputConfig
import com.anthropic.models.beta.messages.BetaStopReason
import com.anthropic.models.beta.messages.BetaTextBlockParam
import com.anthropic.models.beta.messages.BetaTool
import com.anthropic.models.beta.messages.BetaToolResultBlockParam
import com.anthropic.models.beta.messages.BetaWebSearchTool20260209
import com.anthropic.models.beta.messages.MessageCreateParams
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonObject

/**
 * Claude through the Anthropic API (your own key, uses credits), ported from brain_smart.SmartBrain.
 * Uses the official Anthropic Java SDK. Server-side refusal fallbacks are on, like the PC version.
 */
class ClaudeBrain(
    apiKey: String,
    override val model: String,
    private val tools: ToolRunner,
    client: AnthropicClient? = null,
) : Brain {
    override val provider = Provider.CLAUDE
    private val hasKey = apiKey.isNotBlank()
    private val client: AnthropicClient by lazy { client ?: AnthropicOkHttpClient.builder().apiKey(apiKey).build() }

    override fun respond(ask: Ask): Reply {
        if (!hasKey) throw BrainError(ask.lang.t(
            "No Claude API key yet. Add it in Settings (platform.claude.com > API keys).",
            "Claude API -avainta ei ole vielä. Lisää se asetuksiin (platform.claude.com > API keys)."))
        val messages = mutableListOf<BetaMessageParam>()
        for (t in ask.history) {
            if (t.role == "note" || t.text.isBlank()) continue
            messages += if (t.role == "assistant") BetaMessageParam.ofAssistant(t.text) else BetaMessageParam.ofUser(t.text)
        }
        messages += BetaMessageParam.ofUser(SystemPrompt.tag(ask.text, ask.spoken))
        val system = SystemPrompt.build(model, provider.maker, ask.lang, ask.notes, webSearch = true)
        var usedModel = model
        try {
            repeat(Brain.MAX_ROUNDS) {
                val response = client.beta().messages().create(params(system, messages, ask.spoken))
                usedModel = response.model().asString()
                // keep the full content (thinking + tool calls) for the next round
                messages += response.toParam()
                val stop = response.stopReason().orElse(null)
                if (stop == BetaStopReason.PAUSE_TURN) return@repeat
                if (stop == BetaStopReason.REFUSAL)
                    return Reply(ask.lang.t("(Claude declined to answer this.)", "(Claude kieltäytyi vastaamasta tähän.)"), usedModel)
                if (stop != BetaStopReason.TOOL_USE) {
                    val text = response.content().mapNotNull { b -> b.text().map { it.text() }.orElse(null) }
                        .joinToString("\n").trim()
                    return Reply(text, usedModel)
                }
                val results = mutableListOf<BetaContentBlockParam>()
                for (block in response.content()) {
                    val use = block.toolUse().orElse(null) ?: continue
                    ask.onStep(PhoneTools.step(use.name(), ask.lang))
                    val args = toJson(use._input())
                    val result = runCatching { tools.run(use.name(), args) }
                    results += BetaContentBlockParam.ofToolResult(BetaToolResultBlockParam.builder()
                        .toolUseId(use.id())
                        .content(result.getOrElse { "Error: ${it.message}" })
                        .isError(result.isFailure)
                        .build())
                }
                messages += BetaMessageParam.ofUserOfContentBlockParams(results)
            }
        } catch (e: UnauthorizedException) {
            throw BrainError(ask.lang.t("The Claude API key was not accepted. Check it in Settings.",
                "Claude API -avainta ei hyväksytty. Tarkista se asetuksista."))
        } catch (e: RateLimitException) {
            throw BrainError(ask.lang.t("Claude API is busy or the limit is reached. Try again soon.",
                "Claude API on ruuhkainen tai raja täynnä. Yritä hetken päästä."))
        } catch (e: AnthropicServiceException) {
            throw BrainError("Claude API ${e.statusCode()}: ${e.message}")
        }
        throw BrainError(ask.lang.t("Stopped after too many tool steps.", "Pysähtyi: liian monta työvaihetta."))
    }

    private fun params(system: String, messages: List<BetaMessageParam>, spoken: Boolean): MessageCreateParams =
        MessageCreateParams.builder()
            .model(model)
            .maxTokens(16000L)
            .systemOfBetaTextBlockParams(listOf(BetaTextBlockParam.builder().text(system).build()))
            .messages(messages)
            .apply { toolDefinitions().forEach { addTool(it) } }
            .addTool(BetaWebSearchTool20260209.builder().maxUses(3L).build())
            // spoken = quick answers, typed = a bit more thought (claude_effort / claude_effort_typed on the PC)
            .outputConfig(BetaOutputConfig.builder()
                .effort(if (spoken) BetaOutputConfig.Effort.LOW else BetaOutputConfig.Effort.MEDIUM).build())
            .cacheControl(BetaCacheControlEphemeral.builder().build())   // re-sent history is much cheaper
            .addBeta("server-side-fallback-2026-07-01")
            .fallbacksDefault()
            .build()

    companion object {
        fun toolDefinitions(): List<BetaTool> = PhoneTools.ALL.map { t ->
            val props = BetaTool.InputSchema.Properties.builder()
            for ((k, v) in t.properties()) props.putAdditionalProperty(k, JsonValue.from(toPlain(v)))
            BetaTool.builder()
                .name(t.name)
                .description(t.description)
                .inputSchema(BetaTool.InputSchema.builder().properties(props.build()).required(t.required()).build())
                .build()
        }

        /** kotlinx JSON -> plain maps/lists for the SDK's JsonValue.from. */
        fun toPlain(e: kotlinx.serialization.json.JsonElement): Any? = when (e) {
            is JsonObject -> e.mapValues { toPlain(it.value) }
            is kotlinx.serialization.json.JsonArray -> e.map { toPlain(it) }
            is kotlinx.serialization.json.JsonNull -> null
            is kotlinx.serialization.json.JsonPrimitive -> if (e.isString) e.content
                else e.content.toLongOrNull() ?: e.content.toDoubleOrNull() ?: e.content.toBooleanStrictOrNull()
        }

        /** The SDK's tool input -> kotlinx JSON for the ToolRunner. */
        fun toJson(v: JsonValue): JsonObject =
            runCatching { Json.parseToJsonElement(com.anthropic.core.jsonMapper().writeValueAsString(v)).jsonObject }
                .getOrElse { JsonObject(emptyMap()) }
    }
}
