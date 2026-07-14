package com.anki.companion.presentation.history

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.anki.companion.data.api.dto.DocumentDto
import com.anki.companion.data.repository.DocumentRepository
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import javax.inject.Inject

sealed interface HistoryUiState {
    data object Loading : HistoryUiState
    data class Ready(val documents: List<DocumentDto>) : HistoryUiState
    data class Error(val message: String) : HistoryUiState
}

/** "Document history" (Part 3) — backed by the `GET /api/v1/documents` endpoint added in this
 * pass specifically because the Android app needed it and it didn't exist yet (an honest,
 * additive backend gap-fill, not a redesign of the documents API). Search/concept-browser
 * filtering on top of this list is a follow-up, not implemented here. */
@HiltViewModel
class HistoryViewModel @Inject constructor(
    private val repository: DocumentRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow<HistoryUiState>(HistoryUiState.Loading)
    val uiState: StateFlow<HistoryUiState> = _uiState.asStateFlow()

    init {
        refresh()
    }

    fun refresh() {
        _uiState.value = HistoryUiState.Loading
        viewModelScope.launch {
            try {
                _uiState.value = HistoryUiState.Ready(repository.listDocuments())
            } catch (e: Exception) {
                _uiState.value = HistoryUiState.Error("Couldn't load documents: ${e.message}")
            }
        }
    }
}
