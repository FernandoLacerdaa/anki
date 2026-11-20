package com.anki.companion.presentation.auth

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.anki.companion.data.api.userMessage
import com.anki.companion.data.auth.SessionStore
import com.anki.companion.data.repository.AccountRepository
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

/** The four things this screen can be doing. Forgetting a password is two steps: ask for a code,
 * then type it with a new password. */
enum class SignInMode { SIGN_IN, CREATE, FORGOT_EMAIL, FORGOT_CODE }

data class SignInUiState(
    val mode: SignInMode = SignInMode.SIGN_IN,
    val name: String = "",
    val email: String = "",
    val password: String = "",
    val code: String = "",
    val working: Boolean = false,
    val error: String? = null,
) {
    val creating: Boolean get() = mode == SignInMode.CREATE

    /** Checked here as well as on the server, so the obvious mistakes are caught before a round trip. */
    val canSubmit: Boolean
        get() = !working && email.contains('@') && when (mode) {
            SignInMode.SIGN_IN -> password.isNotEmpty()
            SignInMode.CREATE -> password.length >= MIN_PASSWORD
            SignInMode.FORGOT_EMAIL -> true
            SignInMode.FORGOT_CODE -> code.length == CODE_LENGTH && password.length >= MIN_PASSWORD
        }

    companion object {
        const val MIN_PASSWORD = 8
        const val CODE_LENGTH = 6
    }
}

/** Sign in, create an account, or reset a forgotten password. Success needs no navigation: saving
 * the session flips the app's session state, and MainActivity swaps this screen for the library. */
@HiltViewModel
class SignInViewModel @Inject constructor(
    private val account: AccountRepository,
    session: SessionStore,
) : ViewModel() {

    /** Why the app was signed out, if it wasn't the student's choice (see [SessionStore.clear]). */
    val signedOutBecause: StateFlow<String?> = session.endedBecause

    private val _state = MutableStateFlow(SignInUiState())
    val state: StateFlow<SignInUiState> = _state.asStateFlow()

    fun setName(value: String) = _state.update { it.copy(name = value, error = null) }
    fun setEmail(value: String) = _state.update { it.copy(email = value, error = null) }
    fun setPassword(value: String) = _state.update { it.copy(password = value, error = null) }
    fun setCode(value: String) =
        _state.update { it.copy(code = value.filter(Char::isDigit).take(SignInUiState.CODE_LENGTH), error = null) }

    /** Switching modes keeps the email — someone who meant "create" shouldn't retype it — but never
     * carries a password into a different form. */
    fun goTo(mode: SignInMode) =
        _state.update { it.copy(mode = mode, password = "", code = "", error = null, working = false) }

    fun submit() {
        val current = _state.value
        if (!current.canSubmit) return
        _state.update { it.copy(working = true, error = null) }
        viewModelScope.launch {
            try {
                when (current.mode) {
                    SignInMode.SIGN_IN -> account.signIn(current.email, current.password)
                    SignInMode.CREATE -> account.signUp(current.email, current.password, current.name)
                    SignInMode.FORGOT_EMAIL -> {
                        account.forgotPassword(current.email)
                        _state.update { it.copy(mode = SignInMode.FORGOT_CODE, working = false) }
                    }
                    SignInMode.FORGOT_CODE -> account.resetPassword(current.email, current.code, current.password)
                }
            } catch (e: Exception) {
                _state.update {
                    it.copy(
                        working = false,
                        error = e.userMessage(
                            when (current.mode) {
                                SignInMode.SIGN_IN -> "Couldn't sign in."
                                SignInMode.CREATE -> "Couldn't create your account."
                                SignInMode.FORGOT_EMAIL -> "Couldn't send the code."
                                SignInMode.FORGOT_CODE -> "Couldn't reset your password."
                            },
                        ),
                    )
                }
            }
        }
    }
}
