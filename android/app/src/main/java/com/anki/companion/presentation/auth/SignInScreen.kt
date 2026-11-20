package com.anki.companion.presentation.auth

import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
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
import androidx.compose.ui.Modifier
import androidx.compose.ui.autofill.ContentType
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import com.anki.companion.R
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.contentType
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.LinkAnnotation
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.withLink
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.hilt.navigation.compose.hiltViewModel
import com.anki.companion.presentation.support.Support
import com.anki.companion.presentation.theme.AnkiShapes
import com.anki.companion.presentation.theme.AnkiSpacing

/**
 * The first screen for anyone signed out. Sign-in, sign-up and "forgot password" are one screen with
 * modes, not separate routes: they ask for almost the same thing, and keeping the typed email across
 * the switch removes the most common way to fumble the first launch.
 *
 * The watch never shows this — it signs in by a code typed into this app (Account → Your watch).
 */
@Composable
fun SignInScreen(viewModel: SignInViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val signedOutBecause by viewModel.signedOutBecause.collectAsStateWithLifecycle()
    val context = LocalContext.current
    val focus = LocalFocusManager.current
    var showPassword by remember { mutableStateOf(false) }
    val submit = {
        focus.clearFocus()
        viewModel.submit()
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            // Clear of the status bar, the navigation bar and the keyboard (Android 15+ edge to edge).
            .safeDrawingPadding()
            .padding(horizontal = AnkiSpacing.screenHorizontal, vertical = AnkiSpacing.screenCentered),
        verticalArrangement = Arrangement.spacedBy(AnkiSpacing.between),
    ) {
        Spacer(Modifier.height(40.dp))
        Image(
            painter = painterResource(R.drawable.palmful_mark),
            contentDescription = "Palmful",
            modifier = Modifier.size(56.dp),
        )
        Text(
            when (state.mode) {
                SignInMode.SIGN_IN -> "Welcome back"
                SignInMode.CREATE -> "Create your account"
                SignInMode.FORGOT_EMAIL -> "Reset your password"
                SignInMode.FORGOT_CODE -> "Check your email"
            },
            style = MaterialTheme.typography.headlineSmall,
            color = MaterialTheme.colorScheme.onSurface,
        )
        Text(
            when (state.mode) {
                SignInMode.SIGN_IN -> "Sign in to pick up where you left off."
                SignInMode.CREATE -> "Upload your notes here, then study them on your watch."
                SignInMode.FORGOT_EMAIL -> "We'll email you a 6-digit code."
                SignInMode.FORGOT_CODE ->
                    "If there's an account for ${state.email.trim()}, a 6-digit code is on its way. " +
                        "It works for 15 minutes."
            },
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        if (state.mode == SignInMode.SIGN_IN) {
            signedOutBecause?.let {
                Text(it, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
        Spacer(Modifier.height(AnkiSpacing.inner))

        if (state.mode == SignInMode.CREATE) {
            OutlinedTextField(
                value = state.name,
                onValueChange = viewModel::setName,
                label = { Text("Your name (optional)") },
                singleLine = true,
                shape = AnkiShapes.inset,
                keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Words, imeAction = ImeAction.Next),
                modifier = Modifier.fillMaxWidth().semantics { contentType = ContentType.PersonFullName },
            )
        }

        if (state.mode != SignInMode.FORGOT_CODE) {
            OutlinedTextField(
                value = state.email,
                onValueChange = viewModel::setEmail,
                label = { Text("Email") },
                singleLine = true,
                shape = AnkiShapes.inset,
                keyboardOptions = KeyboardOptions(
                    keyboardType = KeyboardType.Email,
                    imeAction = if (state.mode == SignInMode.FORGOT_EMAIL) ImeAction.Done else ImeAction.Next,
                ),
                keyboardActions = KeyboardActions(onDone = { submit() }),
                // Lets password managers and Google autofill offer the saved login.
                modifier = Modifier.fillMaxWidth().semantics { contentType = ContentType.Username + ContentType.EmailAddress },
            )
        } else {
            OutlinedTextField(
                value = state.code,
                onValueChange = viewModel::setCode,
                label = { Text("6-digit code") },
                singleLine = true,
                shape = AnkiShapes.inset,
                textStyle = MaterialTheme.typography.titleMedium.copy(fontFamily = FontFamily.Monospace, letterSpacing = 4.sp),
                supportingText = { Text("Not there? Check spam or promotions.") },
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.NumberPassword, imeAction = ImeAction.Next),
                modifier = Modifier.fillMaxWidth().semantics { contentType = ContentType.SmsOtpCode },
            )
        }

        if (state.mode != SignInMode.FORGOT_EMAIL) {
            val choosing = state.mode != SignInMode.SIGN_IN
            OutlinedTextField(
                value = state.password,
                onValueChange = viewModel::setPassword,
                label = { Text(if (state.mode == SignInMode.FORGOT_CODE) "New password" else "Password") },
                supportingText = if (choosing) {
                    { Text("At least ${SignInUiState.MIN_PASSWORD} characters") }
                } else {
                    null
                },
                singleLine = true,
                shape = AnkiShapes.inset,
                visualTransformation = if (showPassword) VisualTransformation.None else PasswordVisualTransformation(),
                trailingIcon = {
                    TextButton(onClick = { showPassword = !showPassword }) { Text(if (showPassword) "Hide" else "Show") }
                },
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password, imeAction = ImeAction.Done),
                keyboardActions = KeyboardActions(onDone = { submit() }),
                modifier = Modifier.fillMaxWidth().semantics {
                    contentType = if (choosing) ContentType.NewPassword else ContentType.Password
                },
            )
        }

        state.error?.let {
            Text(
                it,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.error,
                modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite },
            )
        }

        if (state.mode == SignInMode.CREATE) {
            Text(
                buildAnnotatedString {
                    append("By creating an account you agree to the ")
                    withLink(LinkAnnotation.Url(Support.url(Support.TERMS))) { append("Terms of use") }
                    append(" and ")
                    withLink(LinkAnnotation.Url(Support.url(Support.PRIVACY))) { append("Privacy policy") }
                    append(".")
                },
                style = MaterialTheme.typography.bodySmall.copy(color = MaterialTheme.colorScheme.onSurfaceVariant),
            )
        }

        Button(
            onClick = submit,
            enabled = state.canSubmit,
            shape = AnkiShapes.button,
            modifier = Modifier.fillMaxWidth().height(AnkiSpacing.touchTarget + 4.dp),
        ) {
            if (state.working) {
                CircularProgressIndicator(
                    modifier = Modifier.size(18.dp),
                    strokeWidth = 2.dp,
                    color = MaterialTheme.colorScheme.onPrimary,
                )
            } else {
                Text(
                    when (state.mode) {
                        SignInMode.SIGN_IN -> "Sign in"
                        SignInMode.CREATE -> "Create account"
                        SignInMode.FORGOT_EMAIL -> "Send code"
                        SignInMode.FORGOT_CODE -> "Set new password"
                    },
                    style = MaterialTheme.typography.labelLarge,
                )
            }
        }

        when (state.mode) {
            SignInMode.SIGN_IN -> {
                TextButton(onClick = { viewModel.goTo(SignInMode.FORGOT_EMAIL) }, modifier = Modifier.fillMaxWidth()) {
                    Text("Forgot password?")
                }
                TextButton(onClick = { viewModel.goTo(SignInMode.CREATE) }, modifier = Modifier.fillMaxWidth()) {
                    Text("New here? Create an account")
                }
            }
            SignInMode.CREATE -> TextButton(onClick = { viewModel.goTo(SignInMode.SIGN_IN) }, modifier = Modifier.fillMaxWidth()) {
                Text("Already have an account? Sign in")
            }
            SignInMode.FORGOT_EMAIL -> TextButton(onClick = { viewModel.goTo(SignInMode.SIGN_IN) }, modifier = Modifier.fillMaxWidth()) {
                Text("Back to sign in")
            }
            SignInMode.FORGOT_CODE -> {
                TextButton(onClick = { viewModel.goTo(SignInMode.FORGOT_EMAIL) }, modifier = Modifier.fillMaxWidth()) {
                    Text("Didn't get it? Send a new code")
                }
                TextButton(onClick = { viewModel.goTo(SignInMode.SIGN_IN) }, modifier = Modifier.fillMaxWidth()) {
                    Text("Back to sign in")
                }
            }
        }

        // Signed-out people need help most and have no Account tab to find it in.
        TextButton(onClick = { Support.open(context, Support.HELP) }, modifier = Modifier.fillMaxWidth()) {
            Text("Trouble signing in? Get help", color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        Row(horizontalArrangement = Arrangement.Center, modifier = Modifier.fillMaxWidth()) {
            TextButton(onClick = { Support.open(context, Support.PRIVACY) }) {
                Text("Privacy", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            TextButton(onClick = { Support.open(context, Support.TERMS) }) {
                Text("Terms", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}
