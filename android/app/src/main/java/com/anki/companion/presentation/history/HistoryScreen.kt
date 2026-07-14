package com.anki.companion.presentation.history

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ListItem
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel

@Composable
fun HistoryScreen(viewModel: HistoryViewModel = hiltViewModel()) {
    val state by viewModel.uiState.collectAsState()

    when (val current = state) {
        is HistoryUiState.Loading -> CircularProgressIndicator(modifier = Modifier.padding(24.dp))
        is HistoryUiState.Error -> Text(current.message, modifier = Modifier.padding(24.dp))
        is HistoryUiState.Ready -> {
            if (current.documents.isEmpty()) {
                Column(modifier = Modifier.fillMaxSize().padding(24.dp)) {
                    Text("No documents uploaded yet.")
                }
            } else {
                LazyColumn {
                    items(current.documents) { document ->
                        ListItem(
                            headlineContent = { Text(document.filename) },
                            supportingContent = { Text("Status: ${document.status}") },
                        )
                    }
                }
            }
        }
    }
}
