package com.mymusic.app.engine

import com.mymusic.app.model.TrackMetadata
import java.text.Normalizer
import kotlin.math.abs

class AudioMatchException(message: String) : RuntimeException(message)

data class YtSearchCandidate(
    val title: String,
    val uploader: String,
    val durationSec: Double?,
    val url: String,
)

object CandidateMatcher {
    private const val DURATION_TOLERANCE_SEC = 30.0
    private val unwantedKeywords = listOf(
        "remix",
        "nightcore",
        "sped up",
        "speed up",
        "slowed",
        "reverb",
        "8d",
        "karaoke",
        "instrumental",
        "cover",
        "live",
        "reaction",
    )
    private val featParenRegex = Regex("\\((?:feat\\.|ft\\.|with)[^)]*\\)", RegexOption.IGNORE_CASE)
    private val featBracketRegex = Regex("\\[(?:feat\\.|ft\\.|with)[^\\]]*\\]", RegexOption.IGNORE_CASE)
    private val nonWordRegex = Regex("[^\\p{L}\\p{N}\\s]")
    private val whitespaceRegex = Regex("\\s+")

    fun normalizeText(text: String): String {
        val decomposed = Normalizer.normalize(text, Normalizer.Form.NFKD)
        val stripped = decomposed.replace(Regex("\\p{M}+"), "")
        val lowered = stripped.lowercase()
        val clean = nonWordRegex.replace(lowered, " ")
        return whitespaceRegex.replace(clean, " ").trim()
    }

    private fun stripFeatSuffix(title: String): String {
        var out = featParenRegex.replace(title, "")
        out = featBracketRegex.replace(out, "")
        return out.trim()
    }

    private fun significantTokens(text: String): Set<String> {
        return normalizeText(text).split(" ").filter { it.length >= 2 }.toSet()
    }

    fun selectBestCandidate(
        entries: List<YtSearchCandidate>,
        track: TrackMetadata,
        useClosestMatch: Boolean = false,
    ): YtSearchCandidate {
        val valid = entries.filter { it.url.isNotBlank() }
        if (valid.isEmpty()) {
            throw AudioMatchException("Tidak ada hasil pencarian untuk '${track.title} - ${track.primaryArtist}'.")
        }

        val cleanTitle = stripFeatSuffix(track.title)
        val trackTitleNorm = normalizeText(cleanTitle)
        val titleTokens = significantTokens(cleanTitle)
        val artistTokens = significantTokens(track.primaryArtist)
        val trackDur = track.durationSeconds

        val scored = mutableListOf<Pair<Double, YtSearchCandidate>>()
        for (entry in valid) {
            val entryTitleNorm = normalizeText(entry.title)
            val combinedNorm = normalizeText("${entry.title} ${entry.uploader}")

            var titleMatch = trackTitleNorm.isNotEmpty() && trackTitleNorm in entryTitleNorm
            if (!titleMatch && titleTokens.isNotEmpty()) {
                val entryTokens = significantTokens(entry.title)
                val overlap = titleTokens.intersect(entryTokens).size.toDouble() / titleTokens.size
                titleMatch = overlap >= 0.6
            }

            val artistMatch = if (artistTokens.isNotEmpty()) {
                artistTokens.any { it in combinedNorm }
            } else {
                true
            }

            val durDiff = if (entry.durationSec != null && trackDur > 0) {
                abs(entry.durationSec - trackDur)
            } else {
                0.0
            }
            val durationOk = entry.durationSec == null || trackDur <= 0 || durDiff <= DURATION_TOLERANCE_SEC

            if (!titleMatch || !artistMatch || !durationOk) continue

            var penalty = 0.0
            for (kw in unwantedKeywords) {
                if (kw in entryTitleNorm && kw !in trackTitleNorm) {
                    penalty += 25.0
                }
            }
            val uploaderLower = entry.uploader.lowercase()
            if ("official audio" in entryTitleNorm || "topic" in uploaderLower) {
                penalty -= 5.0
            }

            scored += (durDiff + penalty) to entry
        }

        if (scored.isNotEmpty()) {
            return scored.minBy { it.first }.second
        }

        if (useClosestMatch) {
            return valid.minBy { entry ->
                abs((entry.durationSec ?: trackDur) - trackDur)
            }
        }

        throw AudioMatchException(
            "Tidak ditemukan audio YouTube yang cocok untuk '${track.title} - ${track.primaryArtist}'."
        )
    }
}
