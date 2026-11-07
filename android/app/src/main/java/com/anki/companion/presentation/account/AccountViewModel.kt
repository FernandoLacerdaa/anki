package com.anki.companion.presentation.account

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.anki.companion.data.api.dto.AccountDto
import com.anki.companion.data.api.dto.DeviceDto
import com.anki.companion.data.api.userMessage
import com.anki.companion.data.repository.AccountRepository
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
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
}

@HiltViewModel
class AccountViewModel @Inject constructor(private val repository: AccountRepository) : ViewModel() {

    private val _state = MutableStateFlow<AccountUiState>(AccountUiState.Loading)
    val state: StateFlow<AccountUiState> = _state.asStateFlow()

    private val _watch = MutableStateFlow(WatchConnect())
    val watch: StateFlow<WatchConnect> = _watch.asStateFlow()

    private val _dialog = MutableStateFlow<AccountDialog?>(null)
    val dialog: StateFlow<AccountDialog?> = _dialog.asStateFlow()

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
