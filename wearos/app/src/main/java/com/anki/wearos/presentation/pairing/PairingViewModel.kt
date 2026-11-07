package com.anki.wearos.presentation.pairing

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.anki.wearos.data.api.AnkiApiService
import com.anki.wearos.data.api.dto.PairingPollRequest
import com.anki.wearos.data.auth.WatchSession
import com.anki.wearos.presentation.components.UserFacingError
import com.anki.wearos.presentation.components.toUserFacing
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import javax.inject.Inject

sealed interface PairingUiState {
    data object Loading : PairingUiState
    data class ShowingCode(val code: String) : PairingUiState
    data class Error(val error: UserFacingError) : PairingUiState
}

/**
 * Keeps a live code on screen until the phone confirms it, then signs the watch in.
 *
 * Nothing is typed here. The code expires after a few minutes; when it does, a new one replaces it
 * without the student doing anything, so a watch left on this screen is always showing a code that
 * works. A dropped connection shows a retry rather than a stale code that would silently fail.
 */
@HiltViewModel
class PairingViewModel @Inject constructor(
    private val api: AnkiApiService,
    private val session: WatchSession,
) : ViewModel() {

    private val _state = MutableStateFlow<PairingUiState>(PairingUiState.Loading)
    val state: StateFlow<PairingUiState> = _state.asStateFlow()

    private var job: Job? = null

    init {
        start()
    }

    fun start() {
        job?.cancel()
        _state.value = PairingUiState.Loading
        job = viewModelScope.launch {
            try {
                while (isActive) {
                    val pairing = api.startPairing()
                    _state.value = PairingUiState.ShowingCode(pairing.code)
                    val interval = pairing.intervalSeconds.coerceAtLeast(1) * 1_000L
                    // Poll this code until it is paired (done) or expires (loop for a new one).
                    while (isActive) {
                        delay(interval)
                        val result = api.pollPairing(PairingPollRequest(pairing.pollSecret))
                        if (result.status == "paired" && result.token != null) {
                            session.save(result.token) // MainActivity swaps in the library
                            return@launch
                        }
                        if (result.status == "expired") break
                    }
                }
            } catch (e: Exception) {
                _state.value = PairingUiState.Error(e.toUserFacing())
            }
        }
    }
}
