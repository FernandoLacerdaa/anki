package com.anki.wearos.presentation.content

/**
 * Shaping teaching text for a 1.3" round screen.
 *
 * The Teacher Agent writes paragraphs sized for a phone: the median block is ~290 characters and
 * the longest seen was ~1,600 — about 25 lines on a watch, delivered as a single unbroken slab. That
 * is unpleasant to read anywhere, and on Wear it is actively broken: the scrolling list scales and
 * fades each item by its distance from the screen centre, so one tall paragraph visibly shrinks
 * while you are still reading its first lines.
 *
 * So the watch re-paragraphs what it receives: short paragraphs of a sentence or two, each its own
 * list item, so the list's scaling acts on small units and the eye gets a break every few lines.
 * Sentences are never cut — a single long sentence stays whole rather than being split mid-thought.
 *
 * Pure Kotlin with no Android dependencies, so it is unit-tested on the JVM.
 */

/** About seven lines of 15sp text at a watch's width — roughly what fits on screen at once. */
const val WATCH_PARAGRAPH_CHARS = 170

/** Where one sentence ends and the next begins: terminal punctuation, optionally closed by a
 * bracket or quote, then whitespace, then something that starts a sentence. Digits are deliberately
 * not sentence starters, so "see Fig. 3" stays together. */
private val SENTENCE_BOUNDARY = Regex("""(?<=[.!?][)\]"'”’]?)\s+(?=[A-Z"“(\[])""")

/** Abbreviations that end in a period without ending a sentence. Compared lower-case. */
private val ABBREVIATIONS = setOf(
    "e.g.", "i.e.", "vs.", "etc.", "cf.", "al.", "fig.", "eq.", "approx.", "dr.", "mr.", "mrs.", "ms.", "no.",
)

/**
 * Splits [text] into watch-sized paragraphs.
 *
 * Line breaks the author wrote are kept as hard breaks (they are usually list items). Within each
 * line, sentences are packed greedily up to [maxChars]; a sentence longer than that on its own
 * becomes its own paragraph, unsplit.
 */
fun splitIntoReadableParagraphs(text: String, maxChars: Int = WATCH_PARAGRAPH_CHARS): List<String> {
    val paragraphs = mutableListOf<String>()
    for (line in text.split('\n')) {
        val trimmed = line.trim()
        if (trimmed.isEmpty()) continue
        // A list item is a unit already; re-flowing it into its neighbours would lose the list.
        if (trimmed.startsWith("•") || trimmed.startsWith("- ")) {
            paragraphs += trimmed
            continue
        }
        paragraphs += packSentences(sentences(trimmed), maxChars)
    }
    return paragraphs
}

/** Sentences of a single line, with false splits after abbreviations and initials repaired. */
internal fun sentences(line: String): List<String> {
    val raw = line.split(SENTENCE_BOUNDARY).map { it.trim() }.filter { it.isNotEmpty() }
    val merged = mutableListOf<String>()
    for (piece in raw) {
        val previous = merged.lastOrNull()
        if (previous != null && endsWithAbbreviation(previous)) {
            merged[merged.lastIndex] = "$previous $piece"
        } else {
            merged += piece
        }
    }
    return merged
}

private fun endsWithAbbreviation(sentence: String): Boolean {
    val lastWord = sentence.substringAfterLast(' ').lowercase()
    if (lastWord in ABBREVIATIONS) return true
    // Initials and dotted acronyms: "U.S.", "J.", "i.i.d." — every letter followed by a period.
    return lastWord.length >= 2 && lastWord.matches(Regex("""(\p{L}\.)+"""))
}

private fun packSentences(sentences: List<String>, maxChars: Int): List<String> {
    val packed = mutableListOf<String>()
    var current = StringBuilder()
    for (sentence in sentences) {
        val wouldBe = if (current.isEmpty()) sentence.length else current.length + 1 + sentence.length
        if (current.isNotEmpty() && wouldBe > maxChars) {
            packed += current.toString()
            current = StringBuilder()
        }
        if (current.isNotEmpty()) current.append(' ')
        current.append(sentence)
    }
    if (current.isNotEmpty()) packed += current.toString()
    return packed
}

/**
 * The short label shown above a block, saying what kind of thinking it asks for.
 *
 * Phrased for a student, not as the backend's enum: "Think about it", not `reflection`. Unknown
 * types still get a readable label rather than none, so a new block type added server-side is
 * never shown as raw snake_case.
 */
fun blockLabel(blockType: String): String = when (blockType) {
    "intuition" -> "Intuition"
    "analogy" -> "Analogy"
    "geometric_picture", "visualization" -> "Picture it"
    "historical_motivation" -> "Where it came from"
    "hidden_assumptions", "hidden_assumption" -> "Hidden assumption"
    "derivation_step" -> "Derivation"
    "proof_step" -> "Proof"
    "formula" -> "Formula"
    "definition" -> "Definition"
    "real_world_application" -> "In the real world"
    "industry_example" -> "In practice"
    "programming_implementation" -> "In code"
    "counterexample" -> "Counterexample"
    "misconception" -> "Common mistake"
    "complexity" -> "Cost"
    "research_implication" -> "In research"
    "reflection" -> "Think about it"
    "challenge_question" -> "Try this"
    "next_concept" -> "Up next"
    else -> blockType.replace('_', ' ').trim().replaceFirstChar { it.uppercase() }
}

/** Blocks that ask the student something rather than tell them — set apart visually so a question
 * reads as a pause, not as more exposition. */
fun isPrompt(blockType: String): Boolean = blockType == "reflection" || blockType == "challenge_question"

/** The quiet closing pointer to what comes next — de-emphasised, it is navigation, not content. */
fun isSignpost(blockType: String): Boolean = blockType == "next_concept"

/**
 * Whether a block needs its label at all.
 *
 * Labels mark *transitions*. Three derivation steps in a row get one "Derivation" label, not three;
 * and a block whose label merely repeats the lesson's own strategy (already shown in the header)
 * gets none. Every label that survives tells the student something changed.
 */
fun shouldLabel(blockType: String, previousBlockType: String?, lessonStrategy: String?): Boolean {
    if (blockType == previousBlockType) return false
    if (lessonStrategy != null && normalise(blockType) == normalise(lessonStrategy)) return false
    return true
}

private fun normalise(type: String) = type.lowercase().replace("_", "").removeSuffix("s")
