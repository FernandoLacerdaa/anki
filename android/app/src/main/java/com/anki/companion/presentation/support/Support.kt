package com.anki.companion.presentation.support

import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.widget.Toast
import com.anki.companion.BuildConfig

/**
 * The ways out to a human, and to the pages a store listing links to.
 *
 * The help, privacy, terms and delete-account pages are served by the same server the app talks to
 * (backend app/web/pages.py), so they always describe the service this build actually uses, and
 * work for someone who is signed out — the moment they most need help.
 */
object Support {
    const val HELP = "support"
    const val PRIVACY = "privacy"
    const val TERMS = "terms"
    const val DELETE_ACCOUNT = "delete-account"

    fun url(page: String): String = BuildConfig.ANKI_BASE_URL.trimEnd('/') + "/" + page

    fun open(context: Context, page: String) {
        val intent = Intent(Intent.ACTION_VIEW, Uri.parse(url(page))).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        try {
            context.startActivity(intent)
        } catch (_: ActivityNotFoundException) {
            Toast.makeText(context, "No browser found. Visit ${url(page)}", Toast.LENGTH_LONG).show()
        }
    }

    /**
     * A support email with what support will ask for anyway already filled in — app version, phone,
     * Android version, and the account — so the first reply can be an answer, not a question.
     * Nothing is sent without the student pressing Send in their own mail app.
     */
    fun email(context: Context, supportEmail: String, accountEmail: String?) {
        val body = buildString {
            append("\n\n\n— Please keep the lines below, they help us help you —\n")
            append("App: ${BuildConfig.VERSION_NAME} (${BuildConfig.VERSION_CODE})\n")
            append("Phone: ${Build.MANUFACTURER} ${Build.MODEL}\n")
            append("Android: ${Build.VERSION.RELEASE} (API ${Build.VERSION.SDK_INT})\n")
            accountEmail?.let { append("Account: $it\n") }
        }
        val intent = Intent(Intent.ACTION_SENDTO, Uri.parse("mailto:"))
            .putExtra(Intent.EXTRA_EMAIL, arrayOf(supportEmail))
            .putExtra(Intent.EXTRA_SUBJECT, "Help with the app")
            .putExtra(Intent.EXTRA_TEXT, body)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        try {
            context.startActivity(intent)
        } catch (_: ActivityNotFoundException) {
            Toast.makeText(context, "No email app found. Write to $supportEmail", Toast.LENGTH_LONG).show()
        }
    }
}
