package app.orbiassistant.orbi

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import app.orbiassistant.core.Lang
import app.orbiassistant.core.Models
import app.orbiassistant.core.Provider
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** Orbi's settings (config.json on the PC). */
data class Settings(
    val provider: Provider = Provider.GEMINI,
    val geminiModel: String = Models.default(Provider.GEMINI),
    val claudeModel: String = Models.default(Provider.CLAUDE),
    val freeOnly: Boolean = false,            // free_only (Windows app "Free models / All models")
    val lang: Lang = Lang.EN,
    val voiceOn: Boolean = true,
    val readTypedReplies: Boolean = false,   // read_typed_replies
    val reviewSpeech: Boolean = true,        // review_speech: spoken text goes to the box first
    val reopenLastChat: Boolean = true,      // reopen_last_chat
    val speechRate: Float = 1.0f,
) {
    val model get() = if (provider == Provider.GEMINI) geminiModel else claudeModel
}

class Prefs(context: Context) {
    private val sp = context.getSharedPreferences("orbi", Context.MODE_PRIVATE)

    fun load() = Settings(
        provider = Provider.of(sp.getString("brain", null)),
        geminiModel = Models.resolve(Provider.GEMINI, sp.getString("gemini_model", null)),
        claudeModel = Models.resolve(Provider.CLAUDE, sp.getString("claude_model", null)),
        freeOnly = sp.getBoolean("free_only", false),
        lang = Lang.of(sp.getString("language", null)),
        voiceOn = sp.getBoolean("voice_on", true),
        readTypedReplies = sp.getBoolean("read_typed_replies", false),
        reviewSpeech = sp.getBoolean("review_speech", true),
        reopenLastChat = sp.getBoolean("reopen_last_chat", true),
        speechRate = sp.getFloat("speech_rate", 1.0f),
    )

    fun save(s: Settings) = sp.edit()
        .putString("brain", s.provider.id)
        .putString("gemini_model", s.geminiModel)
        .putString("claude_model", s.claudeModel)
        .putBoolean("free_only", s.freeOnly)
        .putString("language", s.lang.code)
        .putBoolean("voice_on", s.voiceOn)
        .putBoolean("read_typed_replies", s.readTypedReplies)
        .putBoolean("review_speech", s.reviewSpeech)
        .putBoolean("reopen_last_chat", s.reopenLastChat)
        .putFloat("speech_rate", s.speechRate)
        .apply()

    var lastChatId: String?
        get() = sp.getString("last_chat", null)
        set(v) = sp.edit().putString("last_chat", v).apply()
}

/**
 * API keys, encrypted with a key that never leaves the Android Keystore (Windows Credential Manager on the PC).
 * Only the encrypted text is stored, and allowBackup is off, so keys are never copied off the phone.
 */
class SecureKeys(context: Context) {
    private val sp = context.getSharedPreferences("orbi_keys", Context.MODE_PRIVATE)

    fun get(provider: Provider, index: Int = 1): String {
        val keyName = if (index > 1) "${provider.id}_$index" else provider.id
        val stored = sp.getString(keyName, null) ?: return ""
        return runCatching {
            val raw = Base64.decode(stored, Base64.NO_WRAP)
            val cipher = Cipher.getInstance(TRANSFORM)
            cipher.init(Cipher.DECRYPT_MODE, key(), GCMParameterSpec(128, raw, 0, IV_LEN))
            String(cipher.doFinal(raw, IV_LEN, raw.size - IV_LEN), Charsets.UTF_8)
        }.getOrDefault("")
    }

    fun set(provider: Provider, value: String, index: Int = 1) {
        val keyName = if (index > 1) "${provider.id}_$index" else provider.id
        val v = value.trim()
        if (v.isEmpty()) { sp.edit().remove(keyName).apply(); return }
        val cipher = Cipher.getInstance(TRANSFORM)
        cipher.init(Cipher.ENCRYPT_MODE, key())
        val out = cipher.iv + cipher.doFinal(v.toByteArray(Charsets.UTF_8))
        sp.edit().putString(keyName, Base64.encodeToString(out, Base64.NO_WRAP)).apply()
    }

    fun has(provider: Provider, index: Int = 1): Boolean {
        val keyName = if (index > 1) "${provider.id}_$index" else provider.id
        return sp.contains(keyName)
    }

    private fun key(): SecretKey {
        val ks = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (ks.getEntry(ALIAS, null) as? KeyStore.SecretKeyEntry)?.let { return it.secretKey }
        val gen = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        gen.init(KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .build())
        return gen.generateKey()
    }

    private companion object {
        const val ALIAS = "orbi_api_keys"
        const val TRANSFORM = "AES/GCM/NoPadding"
        const val IV_LEN = 12
    }
}
