package com.anki.companion.presentation.account

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.anki.companion.data.api.dto.AccountDto
import com.anki.companion.data.api.dto.DeviceDto
import com.anki.companion.data.api.userMessage
import com.anki.companion.data.repository.AccountRepository
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.OutputStream
import javax.inject.Inject

sealed interface AccountUiState {
    data object Loading : AccountUiState
    data class Error(val message: String) : AccountUiState
    data class Ready(val account: AccountDto, val devices: List<DeviceDto>) : AccountUiState
}

/** The watch-code field, apart from the rest so typing in it never re-renders the whole screen. */
data class WatchConnect(
    val code: String = "",
    val working: Boolean = false,
    val error: String? = null,
    val connected: Boolean = false,
)

/** Which confirmation is open. Each one asks for the password where the action is irreversible
 * or security-sensitive, and shows the server's answer in place if it refuses. */
sealed interface AccountDialog {
    data class ChangePassword(val working: Boolean = false, val error: String? = null, val done: Boolean = false) :
        AccountDialog
    data class DeleteAccount(val working: Boolean = false, val error: String? = null) : AccountDialog
    data object SignOut : AccountDialog
    data object SignOutOthers : AccountDialog
    data class EditName(val working: Boolean = false, val error: String? = null) : AccountDialog

    /** Typing the emailed code. [newEmail] is set when moving the account to a new address, null
     * when confirming the current one. [notice] is a quiet line like "We sent a new code". */
    data class EnterCode(
        val sentTo: String,
        val newEmail: String? = null,
        val working: Boolean = false,
        val error: String? = null,
        val notice: String? = null,
        val done: String? = null,
    ) : AccountDialog

    /** Step one of changing email: the new address and the password. */
    data class ChangeEmail(val working: Boolean = false, val error: String? = null) : AccountDialog
}

/** Downloading the data export — a line under the button, not a dialog. */
sealed interface ExportState {
    data object Idle : ExportState
    data object Working : ExportState
    data object Saved : ExportState
    data class Failed(val message: String) : ExportState
}

@HiltViewModel
class AccountViewModel @Inject constructor(private val repository: AccountRepository) : ViewModel() {

    private val _state = MutableStateFlow<AccountUiState>(AccountUiState.Loading)
    val state: StateFlow<AccountUiState> = _state.asStateFlow()

    private val _watch = MutableStateFlow(WatchConnect())
    val watch: StateFlow<WatchConnect> = _watch.asStateFlow()

    private val _dialog = MutableStateFlow<AccountDialog?>(null)
    val dialog: StateFlow<AccountDialog?> = _dialog.asStateFlow()

    private val _export = MutableStateFlow<ExportState>(ExportState.Idle)
    val export: StateFlow<ExportState> = _export.asStateFlow()

    init {
        load()
    }

    fun load() {
        viewModelScope.launch {
            try {
                val account = async { repository.account() }
                val devices = async { repository.devices() }
                _state.value = AccountUiState.Ready(account.await(), devices.await())
            } catch (e: Exception) {
                if (_state.value !is AccountUiState.Ready) {
                    _state.value = AccountUiState.Error(e.userMessage("Couldn't load your account."))
                }
            }
        }
    }

    // --- Connecting the watch -------------------------------------------------------------------

    /** Letters and digits only, upper-cased, at most six — exactly what the watch shows. */
    fun setWatchCode(value: String) {
        val code = value.uppercase().filter { it.isLetterOrDigit() }.take(CODE_LENGTH)
        _watch.value = WatchConnect(code = code)
    }

    fun connectWatch() {
        val current = _watch.value
        if (current.code.length != CODE_LENGTH || current.working) return
        _watch.value = current.copy(working = true, error = null)
        viewModelScope.launch {
            try {
                repository.connectWatch(current.code)
                _watch.value = WatchConnect(connected = true)
                // The watch collects its session within a few seconds; refresh so it appears below.
                kotlinx.coroutines.delay(WATCH_SETTLE_MS)
                load()
            } catch (e: Exception) {
                _watch.update { it.copy(working = false, error = e.userMessage("Couldn't connect the watch.")) }
            }
        }
    }

    fun signOutDevice(device: DeviceDto) {
        val current = _state.value as? AccountUiState.Ready ?: return
        _state.value = current.copy(devices = current.devices.filterNot { it.id == device.id })
        viewModelScope.launch {
            runCatching { repository.signOutDevice(device.id) }
            load()
        }
    }

    // --- Dialogs --------------------------------------------------------------------------------

    fun openDialog(dialog: AccountDialog) {
        _dialog.value = dialog
    }

    fun closeDialog() {
        _dialog.value = null
    }

    fun changePassword(current: String, new: String) {
        _dialog.value = AccountDialog.ChangePassword(working = true)
        viewModelScope.launch {
            _dialog.value = try {
                repository.changePassword(current, new)
                load() // other devices were signed out
                AccountDialog.ChangePassword(done = true)
            } catch (e: Exception) {
                AccountDialog.ChangePassword(error = e.userMessage("Couldn't change your password."))
            }
        }
    }

    fun updateName(name: String) {
        _dialog.value = AccountDialog.EditName(working = true)
        viewModelScope.launch {
            try {
                repository.updateName(name)
                _dialog.value = null
                load()
            } catch (e: Exception) {
                _dialog.value = AccountDialog.EditName(error = e.userMessage("Couldn't save your name."))
            }
        }
    }

    /** Opens the code dialog for the current email; [resend] also asks for a fresh code. */
    fun confirmEmail(resend: Boolean) {
        val email = (state.value as? AccountUiState.Ready)?.account?.email ?: return
        val open = AccountDialog.EnterCode(sentTo = email)
        _dialog.value = if (resend) open.copy(working = true) else open
        if (!resend) return
        viewModelScope.launch {
            _dialog.value = try {
                repository.sendEmailCode()
                open.copy(notice = "We sent a new code to $email.")
            } catch (e: Exception) {
                open.copy(error = e.userMessage("Couldn't send a code."))
            }
        }
    }

    fun resendCode() {
        val open = _dialog.value as? AccountDialog.EnterCode ?: return
        if (open.newEmail != null) {
            // A new code for a new address needs the password again; send them back a step.
            _dialog.value = AccountDialog.ChangeEmail()
            return
        }
        confirmEmail(resend = true)
    }

    fun requestEmailChange(newEmail: String, password: String) {
        _dialog.value = AccountDialog.ChangeEmail(working = true)
        viewModelScope.launch {
            _dialog.value = try {
                repository.changeEmail(newEmail, password)
                val address = newEmail.trim().lowercase()
                AccountDialog.EnterCode(sentTo = address, newEmail = address)
            } catch (e: Exception) {
                AccountDialog.ChangeEmail(error = e.userMessage("Couldn't change your email."))
            }
        }
    }

    fun submitCode(code: String) {
        val open = _dialog.value as? AccountDialog.EnterCode ?: return
        _dialog.value = open.copy(working = true, error = null, notice = null)
        viewModelScope.launch {
            _dialog.value = try {
                val result = repository.verifyEmail(code)
                load()
                open.copy(
                    working = false,
                    done = if (result.status == "changed") {
                        "Your account now uses ${result.email}. We let your old address know."
                    } else {
                        "Your email is confirmed. You can always reset your password with it."
                    },
                )
            } catch (e: Exception) {
                open.copy(working = false, error = e.userMessage("Couldn't check that code."))
            }
        }
    }

    fun signOutOthers() {
        _dialog.value = null
        viewModelScope.launch {
            runCatching { repository.signOutOtherDevices() }
            load()
        }
    }

    /** [open] gives the stream of the file the student picked in the system "save as" sheet. */
    fun exportTo(open: () -> OutputStream?) {
        if (_export.value == ExportState.Working) return
        _export.value = ExportState.Working
        viewModelScope.launch {
            _export.value = try {
                val stream = withContext(Dispatchers.IO) { open() } ?: error("no file")
                stream.use { repository.exportData(it) }
                ExportState.Saved
            } catch (e: Exception) {
                ExportState.Failed(e.userMessage("Couldn't save your data."))
            }
        }
    }

    fun signOut() {
        _dialog.value = null
        viewModelScope.launch { runCatching { repository.signOut() } }
    }

    fun deleteAccount(password: String) {
        _dialog.value = AccountDialog.DeleteAccount(working = true)
        viewModelScope.launch {
            try {
                repository.deleteAccount(password) // clears the session; the app returns to sign-in
            } catch (e: Exception) {
                _dialog.value = AccountDialog.DeleteAccount(error = e.userMessage("Couldn't delete your account."))
            }
        }
    }

    private companion object {
        const val CODE_LENGTH = 6
        const val WATCH_SETTLE_MS = 4_000L
    }
}
