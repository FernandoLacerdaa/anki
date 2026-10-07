package com.anki.wearos.presentation

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Path
import androidx.activity.ComponentActivity
import androidx.compose.ui.test.junit4.AndroidComposeTestRule
import java.io.File
import java.io.FileOutputStream

/**
 * Shared plumbing for the render tests: draw the window to a bitmap, mask it to the round screen,
 * and save frames as one PNG in `build/screenshots/`.
 *
 * Every render test uses [QUALIFIERS] — a 216dp round watch at xhdpi, a 40mm Galaxy Watch.
 */
internal object RoundWatch {
    const val QUALIFIERS = "w216dp-h216dp-round-watch-xhdpi"
}

internal class ScreenRenderer(private val compose: AndroidComposeTestRule<*, ComponentActivity>) {

    /** The clock in the corner ticks forever, so the UI is never "idle"; time is advanced by hand,
     * enough for any scroll, crossfade or fill animation to finish. Call once, before rendering. */
    fun pauseClock() {
        compose.mainClock.autoAdvance = false
    }

    fun settle(millis: Long = 1_000L) {
        compose.mainClock.advanceTimeBy(millis)
        compose.waitForIdle() // with the clock paused this only flushes recomposition
    }

    /** Draws the window into a bitmap. Compose's own captureToImage waits for a hardware redraw that
     * Robolectric never delivers, so the view is drawn directly onto a software canvas instead. */
    fun snapshot(): Bitmap {
        val view = compose.activity.window.decorView
        val bitmap = Bitmap.createBitmap(view.width, view.height, Bitmap.Config.ARGB_8888)
        compose.runOnUiThread { view.draw(Canvas(bitmap)) }
        return bitmap
    }

    fun save(name: String, frames: List<Bitmap>) {
        val out = File("build/screenshots").apply { mkdirs() }
        FileOutputStream(File(out, "$name.png")).use {
            stitch(frames.map(::round)).compress(Bitmap.CompressFormat.PNG, 100, it)
        }
    }

    /** What the student actually sees: everything outside the circle is bezel. */
    private fun round(src: Bitmap): Bitmap {
        val out = Bitmap.createBitmap(src.width, src.height, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(out)
        canvas.drawColor(BEZEL)
        canvas.clipPath(
            Path().apply { addCircle(src.width / 2f, src.height / 2f, minOf(src.width, src.height) / 2f, Path.Direction.CW) },
        )
        canvas.drawBitmap(src, 0f, 0f, null)
        return out
    }

    /** Frames in reading order, three to a row. */
    private fun stitch(frames: List<Bitmap>): Bitmap {
        val gap = 24
        val columns = minOf(3, frames.size)
        val rows = (frames.size + columns - 1) / columns
        val w = frames[0].width
        val h = frames[0].height
        val out = Bitmap.createBitmap(columns * w + (columns - 1) * gap, rows * h + (rows - 1) * gap, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(out)
        canvas.drawColor(BEZEL)
        frames.forEachIndexed { i, frame ->
            canvas.drawBitmap(frame, (i % columns) * (w + gap).toFloat(), (i / columns) * (h + gap).toFloat(), null)
        }
        return out
    }

    private companion object {
        val BEZEL = Color.rgb(48, 48, 52)
    }
}
