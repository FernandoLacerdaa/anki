package com.anki.companion.presentation.progress

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.hilt.navigation.compose.hiltViewModel
import com.anki.companion.data.api.dto.AchievementsDto
import com.anki.companion.data.api.dto.ConceptRefDto
import com.anki.companion.data.api.dto.StreakDto
import com.anki.companion.data.api.dto.StudySpaceCardDto
import com.anki.companion.data.api.dto.StudySpaceProgressDto
import com.anki.companion.presentation.components.AnkiCard
import com.anki.companion.presentation.components.MessageState
import com.anki.companion.presentation.components.ProgressTrack
import com.anki.companion.presentation.components.ScreenHeader
import com.anki.companion.presentation.components.SectionLabel
import com.anki.companion.presentation.components.SkeletonBlock
import com.anki.companion.presentation.components.StatusDot
import com.anki.companion.presentation.theme.AnkiPalette
import com.anki.companion.presentation.theme.AnkiShapes
import com.anki.companion.presentation.theme.AnkiSpacing
import com.anki.companion.presentation.theme.Danger

/**
 * Progress — every subject at a glance, or one subject in detail. No graph (see ProgressViewModel).
 */
@Composable
fun ProgressScreen(
    onOpenSubject: (String) -> Unit,
    onBack: () -> Unit,
    viewModel: ProgressViewModel = hiltViewModel(),
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    val celebrating by viewModel.celebrating.collectAsStateWithLifecycle()

    celebrating.firstOrNull()?.let { achievement ->
        CelebrationDialog(achievement, remaining = celebrating.size, onDismiss = viewModel::dismissCelebration)
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(horizontal = AnkiSpacing.screenHorizontal, vertical = AnkiSpacing.screenVertical),
        verticalArrangement = Arrangement.spacedBy(AnkiSpacing.sectionGap),
    ) {
        when (val current = state) {
            is ProgressUiState.Loading -> {
                ScreenHeader(title = "Progress")
                Column(verticalArrangement = Arrangement.spacedBy(AnkiSpacing.between)) {
                    repeat(3) {
                        AnkiCard {
                            SkeletonBlock(height = 16.dp, fraction = 0.7f)
                            Spacer(Modifier.height(AnkiSpacing.inner))
                            SkeletonBlock(height = 5.dp, fraction = 1f)
                        }
                    }
                }
            }

            is ProgressUiState.Error -> {
                ScreenHeader(title = "Progress")
                MessageState(
                    title = "Can't load your progress",
                    detail = current.message,
                    action = { Button(onClick = { viewModel.refresh() }, shape = AnkiShapes.button) { Text("Try again") } },
                )
            }

            is ProgressUiState.Overview -> {
                ScreenHeader(title = "Progress")
                Overview(current.subjects, current.streak, current.achievements, onOpenSubject, viewModel::setDailyGoal)
            }

            is ProgressUiState.Subject -> {
                ScreenHeader(title = current.progress.title, eyebrow = "‹  Progress", onEyebrowClick = onBack)
                SubjectDetail(current.progress)
            }
        }
    }
}

@Composable
private fun Overview(
    subjects: List<StudySpaceCardDto>,
    streak: StreakDto?,
    achievements: AchievementsDto?,
    onOpenSubject: (String) -> Unit,
    onSetGoal: (Int) -> Unit,
) {
    if (subjects.isEmpty() && streak == null) {
        MessageState(
            title = "Nothing to track yet",
            detail = "Add a document in your Library. Once it's ready, your progress shows up here.",
        )
        return
    }
    LazyColumn(verticalArrangement = Arrangement.spacedBy(AnkiSpacing.between)) {
        // The habit first, then the subjects. The streak is the one thing on this screen that
        // changes every day, which is what makes the tab worth opening daily.
        if (streak != null) {
            item(key = "streak") { StreakCard(streak, onSetGoal) }
            item(key = "level") { LevelCard(streak.level) }
        }
        if (achievements != null) {
            item(key = "achievements") { AchievementsSection(achievements) }
        }
        if (subjects.isNotEmpty()) {
            item(key = "subjects-label") {
                Column(modifier = Modifier.padding(top = AnkiSpacing.inner)) { SectionLabel("Subjects") }
            }
        }
        items(subjects, key = { it.id }) { subject ->
            AnkiCard(modifier = Modifier.clickable { onOpenSubject(subject.id) }) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        subject.title,
                        style = MaterialTheme.typography.titleMedium,
                        color = MaterialTheme.colorScheme.onSurface,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.weight(1f),
                    )
                    Text(
                        percent(subject.progress),
                        style = MaterialTheme.typography.titleMedium,
                        color = if (subject.progress > 0f) AnkiPalette.violetSoft else MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.padding(start = AnkiSpacing.between),
                    )
                }
                Spacer(Modifier.height(AnkiSpacing.inner))
                ProgressTrack(progress = subject.progress)
                Spacer(Modifier.height(AnkiSpacing.tight))
                Text(
                    "${subject.conceptCount} concepts",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
    }
}

@Composable
private fun SubjectDetail(p: StudySpaceProgressDto) {
    LazyColumn(verticalArrangement = Arrangement.spacedBy(AnkiSpacing.sectionGap)) {
        // The one number that matters, given the room to be read across a room.
        item(key = "hero") {
            AnkiCard {
                Text(
                    percent(p.progress),
                    style = MaterialTheme.typography.headlineSmall.copy(fontSize = 40.sp, lineHeight = 44.sp, fontWeight = FontWeight.SemiBold),
                    color = MaterialTheme.colorScheme.onSurface,
                )
                Text(
                    "of ${p.conceptCount} concepts learned",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Spacer(Modifier.height(AnkiSpacing.between))
                ProgressTrack(progress = p.progress, height = 6.dp)
                Spacer(Modifier.height(AnkiSpacing.between))
                // Three buckets that always add up to the concept count — no category is ever
                // invented or double-counted, so the numbers can be trusted at a glance.
                Row(horizontalArrangement = Arrangement.spacedBy(AnkiSpacing.sectionGap)) {
                    Count(p.mastered, "Learned", AnkiPalette.success)
                    Count(p.learning, "In progress", AnkiPalette.violetSoft)
                    Count(p.notStarted, "Not started", MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }

        item(key = "next") {
            ConceptList(
                label = "Up next",
                concepts = p.upNext,
                empty = "Nothing left to start — you've seen every concept here.",
            )
        }

        if (p.needsReview.isNotEmpty()) {
            item(key = "review") {
                ConceptList(label = "Needs review", concepts = p.needsReview, empty = "", accent = Danger)
            }
        }

        if (p.recentlyMastered.isNotEmpty()) {
            item(key = "mastered") {
                ConceptList(label = "Recently learned", concepts = p.recentlyMastered, empty = "", accent = AnkiPalette.success)
            }
        }
    }
}

@Composable
private fun Count(value: Int, label: String, dot: Color) {
    Column {
        Text(
            value.toString(),
            style = MaterialTheme.typography.titleMedium,
            color = MaterialTheme.colorScheme.onSurface,
        )
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AnkiSpacing.tight)) {
            StatusDot(color = dot, size = 6.dp)
            Text(label, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

@Composable
private fun ConceptList(label: String, concepts: List<ConceptRefDto>, empty: String, accent: Color? = null) {
    Column(verticalArrangement = Arrangement.spacedBy(AnkiSpacing.inner)) {
        SectionLabel(label)
        if (concepts.isEmpty()) {
            Text(empty, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        } else {
            AnkiCard {
                concepts.forEachIndexed { index, concept ->
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(AnkiSpacing.between),
                        modifier = Modifier.padding(vertical = AnkiSpacing.tight),
                    ) {
                        if (accent != null) {
                            StatusDot(color = accent, size = 6.dp)
                        } else {
                            // Numbered: "up next" is an order, and the number says so.
                            Text(
                                "${index + 1}",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                        Text(
                            concept.name,
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurface,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                    }
                }
            }
        }
    }
}

private fun percent(value: Float): String = "${(value.coerceIn(0f, 1f) * 100).toInt()}%"
