package com.anki.companion.presentation.auth

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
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
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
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
import com.anki.companion.presentation.components.SectionLabel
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
    val state by viewModel.state.collectAsState()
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
            .imePadding()
            .padding(horizontal = AnkiSpacing.screenHorizontal, vertical = AnkiSpacing.screenCentered),
        verticalArrangement = Arrangement.spacedBy(AnkiSpacing.between),
    ) {
        Spacer(Modifier.height(40.dp))
        SectionLabel("Anki")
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
        Spacer(Modifier.height(AnkiSpacing.inner))

        if (state.mode == SignInMode.CREATE) {
            OutlinedTextField(
                value = state.name,
                onValueChange = viewModel::setName,
                label = { Text("Your name (optional)") },
                singleLine = true,
                shape = AnkiShapes.inset,
                keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Words, imeAction = ImeAction.Next),
                modifier = Modifier.fillMaxWidth(),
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
                modifier = Modifier.fillMaxWidth(),
            )
        } else {
            OutlinedTextField(
                value = state.code,
                onValueChange = viewModel::setCode,
                label = { Text("6-digit code") },
                singleLine = true,
                shape = AnkiShapes.inset,
                textStyle = MaterialTheme.typography.titleMedium.copy(fontFamily = FontFamily.Monospace, letterSpacing = 4.sp),
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.NumberPassword, imeAction = ImeAction.Next),
                modifier = Modifier.fillMaxWidth(),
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
                modifier = Modifier.fillMaxWidth(),
            )
        }

        state.error?.let {
            Text(it, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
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
    }
}
