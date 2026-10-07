package com.anki.wearos.presentation.content

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ReadableTextTest {

    // A real block from the backend: 2 sentences, ~390 characters, one slab on the watch today.
    private val realBlock =
        "The use of the sum of squared residuals assumes that our residuals, the differences between " +
            "observed and predicted values, are independently and identically distributed (i.i.d.) and " +
            "follow a normal distribution. This is crucial because it underpins the statistical properties " +
            "that make minimizing the sum of squared residuals equivalent to maximum likelihood estimation."

    @Test
    fun `a long block becomes several watch-sized paragraphs`() {
        val paragraphs = splitIntoReadableParagraphs(realBlock)
        assertEquals(2, paragraphs.size)
    }

    @Test
    fun `no text is lost or reordered`() {
        val paragraphs = splitIntoReadableParagraphs(realBlock)
        assertEquals(realBlock, paragraphs.joinToString(" "))
    }

    @Test
    fun `short sentences are packed together rather than one per line`() {
        val text = "Variance measures spread. It is always non-negative. Its root is the standard deviation."
        assertEquals(listOf(text), splitIntoReadableParagraphs(text))
    }

    @Test
    fun `a sentence is never cut, even when it alone exceeds the limit`() {
        val longSentence = "Word " + "word ".repeat(79).trim() + "."
        val paragraphs = splitIntoReadableParagraphs("Short opener. $longSentence Short closer.")
        assertTrue(paragraphs.any { it == longSentence })
    }

    @Test
    fun `abbreviations and initials do not end a sentence`() {
        assertEquals(1, sentences("Use a robust method, e.g. Huber loss, when outliers exist.").size)
        assertEquals(1, sentences("Data from the U.S. Census is noisy.").size)
        assertEquals(1, sentences("See Fig. 3 for the geometry.").size)
    }

    @Test
    fun `genuine sentence boundaries do split`() {
        assertEquals(2, sentences("Gradient descent follows the slope. Newton's method uses curvature too.").size)
        assertEquals(2, sentences("Is it convex? \"Yes,\" if the Hessian is positive semidefinite.").size)
    }

    @Test
    fun `author line breaks and list items are preserved`() {
        val text = "Three cases:\n• Underfitting\n• Overfitting"
        assertEquals(listOf("Three cases:", "• Underfitting", "• Overfitting"), splitIntoReadableParagraphs(text))
    }

    @Test
    fun `labels read as plain language, never as snake_case`() {
        assertEquals("Think about it", blockLabel("reflection"))
        assertEquals("Common mistake", blockLabel("misconception"))
        assertEquals("Brand new type", blockLabel("brand_new_type"))
    }

    @Test
    fun `labels mark transitions, not every block`() {
        assertTrue(shouldLabel("analogy", previousBlockType = "intuition", lessonStrategy = null))
        assertFalse(shouldLabel("derivation_step", previousBlockType = "derivation_step", lessonStrategy = null))
        // The header already shows the strategy; repeating it on the first block is noise.
        assertFalse(shouldLabel("hidden_assumptions", previousBlockType = null, lessonStrategy = "hidden_assumption"))
    }
}
