package com.anki.companion.presentation.account

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.autofill.ContentType
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.contentType
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.hilt.navigation.compose.hiltViewModel
import com.anki.companion.BuildConfig
import com.anki.companion.data.api.dto.DeviceDto
import com.anki.companion.data.api.dto.UsageDto
import com.anki.companion.presentation.components.AnkiCard
import com.anki.companion.presentation.components.MessageState
import com.anki.companion.presentation.components.ProgressTrack
import com.anki.companion.presentation.components.ScreenHeader
import com.anki.companion.presentation.components.SectionLabel
import com.anki.companion.presentation.components.SkeletonBlock
import com.anki.companion.presentation.support.Support
import com.anki.companion.presentation.theme.AnkiPalette
import com.anki.companion.presentation.theme.AnkiShapes
import com.anki.companion.presentation.theme.AnkiSpacing
import java.time.Duration
import java.time.Instant
import java.time.LocalDateTime
import java.time.OffsetDateTime
import java.time.ZoneOffset

/**
 * Who is signed in, what's left of this month's allowance, and the watch.
 *
 * The limits are shown before they bite — "3 of 10 uploads used" here is what keeps the refusal on
 * the eleventh upload from being a surprise. Connecting the watch lives here because the phone is
 * where typing happens: the watch shows a code, and this is where it goes.
 */
@Composable
fun AccountScreen(viewModel: AccountViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val watch by viewModel.watch.collectAsStateWithLifecycle()
    val dialog by viewModel.dialog.collectAsStateWithLifecycle()
    val exportState by viewModel.export.collectAsStateWithLifecycle()
    val context = LocalContext.current
    // The system "save as" sheet: the student picks where the file goes (Downloads, Drive, …), so
    // the app needs no storage permission.
    val saveExport = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("application/json")) { uri ->
        if (uri != null) viewModel.exportTo { context.contentResolver.openOutputStream(uri) }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(horizontal = AnkiSpacing.screenHorizontal, vertical = AnkiSpacing.screenVertical),
        verticalArrangement = Arrangement.spacedBy(AnkiSpacing.sectionGap),
    ) {
        ScreenHeader(title = "Account")

        when (val current = state) {
            is AccountUiState.Loading -> Column(verticalArrangement = Arrangement.spacedBy(AnkiSpacing.between)) {
                repeat(3) { AnkiCard { SkeletonBlock(fraction = 0.6f); SkeletonBlock(height = 5.dp) } }
            }

            is AccountUiState.Error -> MessageState(
                title = "Can't load your account",
                detail = current.message,
                action = { Button(onClick = viewModel::load, shape = AnkiShapes.button) { Text("Try again") } },
            )

            is AccountUiState.Ready -> LazyColumn(verticalArrangement = Arrangement.spacedBy(AnkiSpacing.between)) {
                val account = current.account
                if (!account.emailVerified) {
                    item(key = "confirm") {
                        AnkiCard {
                            Text("Confirm your email", style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.onSurface)
                            Text(
                                "Confirm ${account.email} with a 6-digit code, so you can always get back in if you forget your password.",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                            Spacer(Modifier.height(AnkiSpacing.inner))
                            Row(horizontalArrangement = Arrangement.spacedBy(AnkiSpacing.between)) {
                                // Sending first is the common path: an account made before confirmation
                                // existed never got a code, and a code from sign-up may have expired.
                                Button(onClick = { viewModel.confirmEmail(resend = true) }, shape = AnkiShapes.button) {
                                    Text("Send code")
                                }
                                TextButton(onClick = { viewModel.confirmEmail(resend = false) }) { Text("I have a code") }
                            }
                        }
                    }
                }

                item(key = "who") {
                    AnkiCard {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Column(Modifier.weight(1f)) {
                                Text(
                                    account.displayName ?: "Add your name",
                                    style = MaterialTheme.typography.titleMedium,
                                    color = if (account.displayName != null) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                            }
                            TextButton(onClick = { viewModel.openDialog(AccountDialog.EditName()) }) { Text("Edit") }
                        }
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Column(Modifier.weight(1f)) {
                                Text(account.email, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurface)
                                Text(
                                    if (account.emailVerified) "Confirmed" else "Not confirmed yet",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = if (account.emailVerified) AnkiPalette.success else MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                            }
                            TextButton(onClick = { viewModel.openDialog(AccountDialog.ChangeEmail()) }) { Text("Change") }
                        }
                    }
                }

                item(key = "limits-label") { Section("Your allowance") }
                item(key = "uploads") {
                    UsageCard(
                        title = "Uploads",
                        usage = account.limits.uploads,
                        period = "in the last 30 days",
                        footnote = "Files up to ${account.limits.maxUploadMb} MB each.",
                    )
                }
                item(key = "lessons") {
                    UsageCard(title = "Lessons", usage = account.limits.lessons, period = "in the last 24 hours")
                }

                item(key = "watch-label") { Section("Your watch") }
                item(key = "watch") {
                    WatchCard(
                        state = watch,
                        onCode = viewModel::setWatchCode,
                        onConnect = viewModel::connectWatch,
                    )
                }

                item(key = "devices-label") { Section("Signed in on") }
                items(current.devices.size, key = { "device-" + current.devices[it].id }) { index ->
                    DeviceRow(current.devices[index], onSignOut = viewModel::signOutDevice)
                }
                if (current.devices.count { !it.current } > 1) {
                    item(key = "sign-out-others") {
                        TextButton(onClick = { viewModel.openDialog(AccountDialog.SignOutOthers) }) {
                            Text("Sign out everywhere else")
                        }
                    }
                }

                item(key = "security-label") { Section("Security and data") }
                item(key = "security") {
                    AnkiCard {
                        LinkRow("Change password", "Signs out your other devices") {
                            viewModel.openDialog(AccountDialog.ChangePassword())
                        }
                        LinkRow(
                            "Download my data",
                            when (val e = exportState) {
                                ExportState.Idle -> "Your account, Study Spaces and history as a file"
                                ExportState.Working -> "Preparing your file…"
                                ExportState.Saved -> "Saved. Look in the folder you picked."
                                is ExportState.Failed -> e.message
                            },
                            subtitleColor = when (exportState) {
                                ExportState.Saved -> AnkiPalette.success
                                is ExportState.Failed -> MaterialTheme.colorScheme.error
                                else -> null
                            },
                        ) { saveExport.launch("my-data.json") }
                    }
                }

                item(key = "help-label") { Section("Help") }
                item(key = "help") {
                    AnkiCard {
                        LinkRow("Help center", "Answers to common questions") { Support.open(context, Support.HELP) }
                        LinkRow("Contact support", account.supportEmail ?: "Email us") {
                            val to = account.supportEmail
                            if (to != null) Support.email(context, to, account.email) else Support.open(context, Support.HELP)
                        }
                        LinkRow("Privacy policy") { Support.open(context, Support.PRIVACY) }
                        LinkRow("Terms of use") { Support.open(context, Support.TERMS) }
                    }
                }

                item(key = "actions") {
                    Column(modifier = Modifier.padding(top = AnkiSpacing.inner)) {
                        TextButton(onClick = { viewModel.openDialog(AccountDialog.SignOut) }) { Text("Sign out") }
                        TextButton(onClick = { viewModel.openDialog(AccountDialog.DeleteAccount()) }) {
                            Text("Delete account", color = MaterialTheme.colorScheme.error)
                        }
                    }
                }
                item(key = "version") {
                    Text(
                        "Version ${BuildConfig.VERSION_NAME} (${BuildConfig.VERSION_CODE})",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.padding(start = AnkiSpacing.inner),
                    )
                }
                item(key = "end") { Spacer(Modifier.height(AnkiSpacing.sectionGap)) }
            }
        }
    }

    when (val open = dialog) {
        is AccountDialog.SignOut -> ConfirmSignOut(onConfirm = viewModel::signOut, onDismiss = viewModel::closeDialog)
        is AccountDialog.ChangePassword -> ChangePasswordDialog(
            state = open,
            onSubmit = viewModel::changePassword,
            onDismiss = viewModel::closeDialog,
        )
        is AccountDialog.DeleteAccount -> DeleteAccountDialog(
            state = open,
            onSubmit = viewModel::deleteAccount,
            onDismiss = viewModel::closeDialog,
        )
        is AccountDialog.SignOutOthers -> AnkiDialog(
            title = "Sign out everywhere else?",
            body = { Text("Every other phone, watch and browser is signed out straight away. This phone stays signed in.") },
            confirm = { TextButton(onClick = viewModel::signOutOthers) { Text("Sign out others") } },
            onDismiss = viewModel::closeDialog,
        )
        is AccountDialog.EditName -> EditNameDialog(
            state = open,
            initial = (state as? AccountUiState.Ready)?.account?.displayName.orEmpty(),
            onSubmit = viewModel::updateName,
            onDismiss = viewModel::closeDialog,
        )
        is AccountDialog.ChangeEmail -> ChangeEmailDialog(
            state = open,
            onSubmit = viewModel::requestEmailChange,
            onDismiss = viewModel::closeDialog,
        )
        is AccountDialog.EnterCode -> EnterCodeDialog(
            state = open,
            onSubmit = viewModel::submitCode,
            onResend = viewModel::resendCode,
            onDismiss = viewModel::closeDialog,
        )
        null -> Unit
    }
}

@Composable
private fun LinkRow(
    title: String,
    subtitle: String? = null,
    subtitleColor: androidx.compose.ui.graphics.Color? = null,
    onClick: () -> Unit,
) {
    Column(
        Modifier
            .fillMaxWidth()
            .heightIn(min = AnkiSpacing.touchTarget)
            .clickable(onClick = onClick)
            .padding(vertical = AnkiSpacing.tight),
        verticalArrangement = Arrangement.Center,
    ) {
        Text(title, style = MaterialTheme.typography.bodyLarge, color = MaterialTheme.colorScheme.onSurface)
        subtitle?.let {
            Text(it, style = MaterialTheme.typography.bodySmall, color = subtitleColor ?: MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

@Composable
private fun EditNameDialog(state: AccountDialog.EditName, initial: String, onSubmit: (String) -> Unit, onDismiss: () -> Unit) {
    var name by remember { mutableStateOf(initial) }
    AnkiDialog(
        title = "Your name",
        body = {
            Column(verticalArrangement = Arrangement.spacedBy(AnkiSpacing.inner)) {
                OutlinedTextField(
                    value = name,
                    onValueChange = { name = it.take(80) },
                    label = { Text("Name (optional)") },
                    singleLine = true,
                    shape = AnkiShapes.inset,
                    keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Words, imeAction = ImeAction.Done),
                    keyboardActions = KeyboardActions(onDone = { onSubmit(name) }),
                    modifier = Modifier.fillMaxWidth(),
                )
                state.error?.let { Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall) }
            }
        },
        confirm = { TextButton(onClick = { onSubmit(name) }, enabled = !state.working) { Text(if (state.working) "Saving…" else "Save") } },
        onDismiss = onDismiss,
    )
}

@Composable
private fun ChangeEmailDialog(state: AccountDialog.ChangeEmail, onSubmit: (String, String) -> Unit, onDismiss: () -> Unit) {
    var email by remember { mutableStateOf("") }
    var password by remember { mutableStateOf("") }
    AnkiDialog(
        title = "Change email",
        body = {
            Column(verticalArrangement = Arrangement.spacedBy(AnkiSpacing.inner)) {
                Text("We'll send a code to the new address. Your account only moves once you type it in.")
                OutlinedTextField(
                    value = email,
                    onValueChange = { email = it },
                    label = { Text("New email") },
                    singleLine = true,
                    shape = AnkiShapes.inset,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email, imeAction = ImeAction.Next),
                    modifier = Modifier.fillMaxWidth(),
                )
                PasswordField(password, { password = it }, "Your password")
                state.error?.let { Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall) }
            }
        },
        confirm = {
            TextButton(
                onClick = { onSubmit(email, password) },
                enabled = !state.working && email.contains('@') && password.isNotEmpty(),
            ) { Text(if (state.working) "Sending…" else "Send code") }
        },
        onDismiss = onDismiss,
    )
}

@Composable
private fun EnterCodeDialog(
    state: AccountDialog.EnterCode,
    onSubmit: (String) -> Unit,
    onResend: () -> Unit,
    onDismiss: () -> Unit,
) {
    var code by remember(state.sentTo) { mutableStateOf("") }
    state.done?.let { message ->
        AnkiDialog(
            title = if (state.newEmail != null) "Email changed" else "Email confirmed",
            body = { Text(message) },
            confirm = { TextButton(onClick = onDismiss) { Text("Done") } },
            onDismiss = onDismiss,
            showCancel = false,
        )
        return
    }
    AnkiDialog(
        title = "Enter the code",
        body = {
            Column(verticalArrangement = Arrangement.spacedBy(AnkiSpacing.inner)) {
                Text("We emailed a 6-digit code to ${state.sentTo}. It works for 30 minutes. Check spam if it isn't there.")
                OutlinedTextField(
                    value = code,
                    onValueChange = { value -> code = value.filter(Char::isDigit).take(6) },
                    label = { Text("6-digit code") },
                    singleLine = true,
                    shape = AnkiShapes.inset,
                    textStyle = MaterialTheme.typography.titleMedium.copy(fontFamily = FontFamily.Monospace, letterSpacing = 4.sp),
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.NumberPassword, imeAction = ImeAction.Done),
                    keyboardActions = KeyboardActions(onDone = { if (code.length == 6) onSubmit(code) }),
                    modifier = Modifier.fillMaxWidth(),
                )
                state.notice?.let { Text(it, style = MaterialTheme.typography.bodySmall) }
                state.error?.let { Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall) }
                TextButton(onClick = onResend, enabled = !state.working) { Text("Send a new code") }
            }
        },
        confirm = {
            TextButton(onClick = { onSubmit(code) }, enabled = !state.working && code.length == 6) {
                Text(if (state.working) "Checking…" else "Confirm")
            }
        },
        onDismiss = onDismiss,
    )
}

@Composable
private fun Section(text: String) {
    SectionLabel(text, modifier = Modifier.padding(top = AnkiSpacing.inner))
}

@Composable
private fun UsageCard(title: String, usage: UsageDto, period: String, footnote: String? = null) {
    val unlimited = usage.limit == 0
    val full = !unlimited && usage.used >= usage.limit
    AnkiCard {
        Row(modifier = Modifier.fillMaxWidth(), verticalAlignment = Alignment.Bottom) {
            Text(title, style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.onSurface)
            Spacer(Modifier.weight(1f))
            Text(
                if (unlimited) "${usage.used} · unlimited" else "${usage.used} of ${usage.limit}",
                style = MaterialTheme.typography.bodyMedium,
                color = if (full) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        if (!unlimited) {
            Spacer(Modifier.height(AnkiSpacing.tight))
            ProgressTrack(
                progress = usage.used.toFloat() / usage.limit,
                color = if (full) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.primary,
            )
        }
        Spacer(Modifier.height(AnkiSpacing.tight))
        val nextFree = usage.nextFreeAt?.let(::parseInstant)
        Text(
            if (full && nextFree != null) "Limit reached — one frees up ${relativeFuture(nextFree)}." else "Used $period.",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        footnote?.let {
            Text(it, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

@Composable
private fun WatchCard(state: WatchConnect, onCode: (String) -> Unit, onConnect: () -> Unit) {
    AnkiCard {
        if (state.connected) {
            Text("Watch connected", style = MaterialTheme.typography.titleMedium, color = AnkiPalette.success)
            Text(
                "It signs itself in within a few seconds. You can study on it now.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            return@AnkiCard
        }
        Text("Connect a watch", style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.onSurface)
        Text(
            "Open Palmful on your watch. It shows a 6-character code — type it here. Nothing to type on the watch.",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Spacer(Modifier.height(AnkiSpacing.inner))
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AnkiSpacing.between)) {
            OutlinedTextField(
                value = state.code,
                onValueChange = onCode,
                placeholder = { Text("ABC234", fontFamily = FontFamily.Monospace) },
                singleLine = true,
                shape = AnkiShapes.inset,
                textStyle = MaterialTheme.typography.titleMedium.copy(
                    fontFamily = FontFamily.Monospace,
                    letterSpacing = 4.sp,
                    textAlign = TextAlign.Center,
                ),
                keyboardOptions = KeyboardOptions(
                    capitalization = KeyboardCapitalization.Characters,
                    keyboardType = KeyboardType.Ascii,
                    autoCorrect = false,
                    imeAction = ImeAction.Done,
                ),
                keyboardActions = KeyboardActions(onDone = { onConnect() }),
                modifier = Modifier.weight(1f),
            )
            Button(
                onClick = onConnect,
                enabled = state.code.length == 6 && !state.working,
                shape = AnkiShapes.button,
                modifier = Modifier.height(AnkiSpacing.touchTarget + 8.dp),
            ) {
                if (state.working) {
                    CircularProgressIndicator(Modifier.size(18.dp), strokeWidth = 2.dp, color = MaterialTheme.colorScheme.onPrimary)
                } else {
                    Text("Connect")
                }
            }
        }
        state.error?.let {
            Text(it, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
        }
    }
}

@Composable
private fun DeviceRow(device: DeviceDto, onSignOut: (DeviceDto) -> Unit) {
    AnkiCard {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    when (device.device) {
                        "watch" -> "Watch"
                        "web" -> "Web browser"
                        else -> if (device.current) "This phone" else "Phone"
                    },
                    style = MaterialTheme.typography.titleMedium,
                    color = MaterialTheme.colorScheme.onSurface,
                )
                Text(
                    if (device.current) "You're using it now" else "Last used ${relativePast(parseInstant(device.lastUsedAt))}",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            if (!device.current) {
                TextButton(onClick = { onSignOut(device) }) { Text("Sign out") }
            }
        }
    }
}

@Composable
private fun ConfirmSignOut(onConfirm: () -> Unit, onDismiss: () -> Unit) {
    AnkiDialog(
        title = "Sign out?",
        body = { Text("Your library stays in your account. Your watch stays signed in until you sign it out too.") },
        confirm = { TextButton(onClick = onConfirm) { Text("Sign out") } },
        onDismiss = onDismiss,
    )
}

@Composable
private fun ChangePasswordDialog(
    state: AccountDialog.ChangePassword,
    onSubmit: (String, String) -> Unit,
    onDismiss: () -> Unit,
) {
    var current by remember { mutableStateOf("") }
    var new by remember { mutableStateOf("") }
    if (state.done) {
        AnkiDialog(
            title = "Password changed",
            body = { Text("Every other device was signed out. This phone stays signed in.") },
            confirm = { TextButton(onClick = onDismiss) { Text("Done") } },
            onDismiss = onDismiss,
        )
        return
    }
    AnkiDialog(
        title = "Change password",
        body = {
            Column(verticalArrangement = Arrangement.spacedBy(AnkiSpacing.inner)) {
                PasswordField(current, { current = it }, "Current password")
                PasswordField(new, { new = it }, "New password (8+ characters)", isNew = true)
                Text(
                    "Other devices will be signed out, including your watch.",
                    style = MaterialTheme.typography.bodySmall,
                )
                state.error?.let { Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall) }
            }
        },
        confirm = {
            TextButton(
                onClick = { onSubmit(current, new) },
                enabled = !state.working && current.isNotEmpty() && new.length >= 8,
            ) { Text(if (state.working) "Changing…" else "Change") }
        },
        onDismiss = onDismiss,
    )
}

@Composable
private fun DeleteAccountDialog(
    state: AccountDialog.DeleteAccount,
    onSubmit: (String) -> Unit,
    onDismiss: () -> Unit,
) {
    var password by remember { mutableStateOf("") }
    AnkiDialog(
        title = "Delete your account?",
        body = {
            Column(verticalArrangement = Arrangement.spacedBy(AnkiSpacing.inner)) {
                Text("This deletes every document, your progress and your streak, on all devices. It can't be undone.")
                PasswordField(password, { password = it }, "Your password")
                Text(
                    "Forgot your password? Sign out, tap “Forgot password?”, then come back here.",
                    style = MaterialTheme.typography.bodySmall,
                )
                state.error?.let { Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall) }
            }
        },
        confirm = {
            TextButton(onClick = { onSubmit(password) }, enabled = !state.working && password.isNotEmpty()) {
                Text(if (state.working) "Deleting…" else "Delete everything", color = MaterialTheme.colorScheme.error)
            }
        },
        onDismiss = onDismiss,
    )
}

@Composable
private fun PasswordField(value: String, onChange: (String) -> Unit, label: String, isNew: Boolean = false) {
    var visible by remember { mutableStateOf(false) }
    OutlinedTextField(
        value = value,
        onValueChange = onChange,
        label = { Text(label) },
        singleLine = true,
        shape = AnkiShapes.inset,
        visualTransformation = if (visible) VisualTransformation.None else PasswordVisualTransformation(),
        trailingIcon = { TextButton(onClick = { visible = !visible }) { Text(if (visible) "Hide" else "Show") } },
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
        modifier = Modifier
            .fillMaxWidth()
            .semantics { contentType = if (isNew) ContentType.NewPassword else ContentType.Password },
    )
}

/** The library's dialog look, in one place for this screen's three dialogs. */
@Composable
private fun AnkiDialog(
    title: String,
    body: @Composable () -> Unit,
    confirm: @Composable () -> Unit,
    onDismiss: () -> Unit,
    showCancel: Boolean = true,
) {
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(title) },
        text = body,
        confirmButton = confirm,
        dismissButton = if (showCancel) {
            { TextButton(onClick = onDismiss) { Text("Cancel") } }
        } else {
            null
        },
        containerColor = AnkiPalette.surfaceRaised,
        shape = AnkiShapes.card,
        titleContentColor = MaterialTheme.colorScheme.onSurface,
        textContentColor = MaterialTheme.colorScheme.onSurfaceVariant,
    )
}

/** The server sends ISO-8601; SQLite drops the offset on the way back, so a bare timestamp is UTC. */
private fun parseInstant(value: String): Instant =
    runCatching { OffsetDateTime.parse(value).toInstant() }
        .recoverCatching { LocalDateTime.parse(value).toInstant(ZoneOffset.UTC) }
        .getOrDefault(Instant.now())

private fun relativePast(instant: Instant): String {
    val ago = Duration.between(instant, Instant.now())
    return when {
        ago.toMinutes() < 60 -> "just now"
        ago.toHours() < 24 -> "today"
        ago.toDays() < 2 -> "yesterday"
        else -> "${ago.toDays()} days ago"
    }
}

private fun relativeFuture(instant: Instant): String {
    val wait = Duration.between(Instant.now(), instant)
    return when {
        wait.toMinutes() < 60 -> "in ${maxOf(1, wait.toMinutes())} min"
        wait.toHours() < 48 -> "in ${wait.toHours()} h"
        else -> "in ${wait.toDays()} days"
    }
}
