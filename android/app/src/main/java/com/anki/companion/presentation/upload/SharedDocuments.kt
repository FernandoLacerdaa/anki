package com.anki.companion.presentation.upload

import android.content.Intent
import android.net.Uri

/**
 * The documents another app handed us through the share sheet.
 *
 * Reading them is deliberately a pure function over the `Intent` rather than something the
 * Activity does to a ViewModel: an Activity can be recreated (rotation, process death, the system
 * reclaiming memory while the student is still choosing in Drive), and the same intent is
 * delivered again when it is. Parsing has to be idempotent and side-effect free, or a rotation
 * mid-upload would upload the same PDF twice.
 */
object SharedDocuments {

    /** Every shareable document in this intent, in the order the sending app listed them. */
    fun from(intent: Intent?): List<Uri> {
        if (intent == null) return emptyList()
        return when (intent.action) {
            Intent.ACTION_SEND -> listOfNotNull(singleStream(intent))
            Intent.ACTION_SEND_MULTIPLE -> multipleStreams(intent)
            else -> emptyList()
        }
    }

    @Suppress("DEPRECATION")
    private fun singleStream(intent: Intent): Uri? =
        // getParcelableExtra(String, Class) exists only from API 33; minSdk here is 26, so the
        // deprecated overload is the one that works across the supported range.
        intent.getParcelableExtra(Intent.EXTRA_STREAM) as? Uri

    @Suppress("DEPRECATION")
    private fun multipleStreams(intent: Intent): List<Uri> =
        intent.getParcelableArrayListExtra<Uri>(Intent.EXTRA_STREAM).orEmpty().filterNotNull()
}
