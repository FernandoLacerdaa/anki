package com.anki.companion.presentation.progress

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.anki.companion.data.api.dto.RepairOfferDto
import com.anki.companion.data.api.dto.StreakDayDto
import com.anki.companion.data.api.dto.StreakDto
import com.anki.companion.presentation.components.AnkiCard
import com.anki.companion.presentation.components.ProgressTrack
import com.anki.companion.presentation.components.SectionLabel
import com.anki.companion.presentation.components.StatusDot
import com.anki.companion.presentation.theme.AnkiPalette
import com.anki.companion.presentation.theme.AnkiSpacing
import com.anki.companion.presentation.theme.GamePalette
import java.time.Duration
import java.time.LocalDateTime
import java.time.LocalTime

/**
 * The study streak, as a game worth coming back to.
 *
 * Every mechanic here earns its place from retention research rather than decoration:
 * - The FLAME evolves (ember → blaze → gold → legend) at the milestones where drop-off falls — a
 *   week-plus streak is where Duolingo saw users stop leaving, so the first change is at 7.
 * - The GOAL RING is separate from the streak. One lesson keeps the streak alive; the ring asks for a
 *   few more and shows how close you are. Daily goals lifted Duolingo's DAU by 25%.
 * - REPAIR turns the worst moment — a broken streak, after which 30-day retention drops 40% — into an
 *   offer: three lessons today and yesterday is forgiven.
 * - REST DAYS stay, framed as something you hold. Two is the cap because two beat one, and three
 *   beat two by nothing.
 */
@Composable
fun StreakCard(streak: StreakDto, onSetGoal: (Int) -> Unit) {
    var pickingGoal by rememberSaveable { mutableStateOf(false) }

    AnkiCard {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(AnkiSpacing.between),
                modifier = Modifier.semantics { contentDescription = "${streak.current} day streak" },
            ) {
                Flame(streak.flame, 46.dp)
                Column {
                    Text(
                        streak.current.toString(),
                        style = MaterialTheme.typography.headlineSmall.copy(
                            fontSize = 40.sp,
                            lineHeight = 42.sp,
                            fontWeight = FontWeight.SemiBold,
                        ),
                        color = if (streak.current > 0) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    TierLabel(streak.flame)
                }
            }
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                GoalRing(streak.todayLessons, streak.dailyGoal, streak.goalMetToday)
                Text(
                    "${streak.dailyGoalLabel} goal ▾",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier
                        .clip(RoundedCornerShape(6.dp))
                        .clickable { pickingGoal = !pickingGoal }
                        .padding(horizontal = 4.dp, vertical = 4.dp),
                )
            }
        }

        if (pickingGoal) {
            Spacer(Modifier.height(AnkiSpacing.inner))
            GoalPicker(current = streak.dailyGoal) { goal ->
                pickingGoal = false
                if (goal != streak.dailyGoal) onSetGoal(goal)
            }
        }

        Spacer(Modifier.height(AnkiSpacing.inner))
        val repair = streak.repair
        if (repair != null) RepairBanner(repair) else TodayLine(streak)

        streak.nextMilestone?.let { next ->
            Spacer(Modifier.height(AnkiSpacing.sectionGap - AnkiSpacing.tight))
            MilestoneBar(streak.current, streak.lastMilestone ?: 0, next, streak.flame)
        }

        Spacer(Modifier.height(AnkiSpacing.sectionGap))
        ActivityStrip(streak.days)

        Spacer(Modifier.height(AnkiSpacing.sectionGap))
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            RestDays(streak)
            if (streak.longest > 0) {
                Text(
                    "Best · ${days(streak.longest)}",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
    }
}

@Composable
private fun TierLabel(tier: String) {
    val name = when (tier) {
        "ember" -> "Ember"
        "blaze" -> "Blaze"
        "gold" -> "Gold"
        "legend" -> "Legend"
        else -> null
    }
    Text(
        buildAnnotatedString {
            append("day streak")
            if (name != null) {
                append(" · ")
                withStyle(SpanStyle(color = GamePalette.flame(tier).first, fontWeight = FontWeight.Medium)) { append("$name flame") }
            }
        },
        style = MaterialTheme.typography.bodySmall,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
    )
}

/** What today means, in one line. Loss-framed only while there's something to save, and the
 * countdown appears only in the evening — when it's useful, not as all-day pressure. */
@Composable
private fun TodayLine(streak: StreakDto) {
    val (dot, text) = when {
        streak.goalMetToday -> AnkiPalette.success to "Daily goal complete · streak safe"
        streak.studiedToday -> {
            val left = streak.dailyGoal - streak.todayLessons
            AnkiPalette.success to "Streak safe · $left more ${if (left == 1) "lesson" else "lessons"} to close your ring"
        }
        streak.current > 0 -> {
            val late = LocalTime.now().hour >= 18
            GamePalette.ember to "Learn one thing today to keep your ${streak.current}-day streak" +
                if (late) " · ${untilMidnight()} left" else ""
        }
        else -> MaterialTheme.colorScheme.onSurfaceVariant to "Learn one thing on your watch to start a streak"
    }
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AnkiSpacing.inner)) {
        StatusDot(color = dot, size = 6.dp)
        Text(text, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

/** The churn moment — yesterday broke the streak — turned into an offer to earn it back. */
@Composable
private fun RepairBanner(repair: RepairOfferDto) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(12.dp))
            .background(GamePalette.ember.copy(alpha = 0.10f))
            .padding(horizontal = 14.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(AnkiSpacing.tight),
    ) {
        Text(
            "Win back your ${repair.atStake}-day streak",
            style = MaterialTheme.typography.titleSmall.copy(fontWeight = FontWeight.SemiBold),
            color = GamePalette.ember,
        )
        Text(
            "You missed yesterday. Do ${repair.needed} lessons on your watch today to restore it · ${untilMidnight()} left",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Spacer(Modifier.height(AnkiSpacing.tight))
        ProgressTrack(progress = repair.done.toFloat() / repair.needed, color = GamePalette.ember)
        Text(
            "${repair.done} of ${repair.needed} lessons",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

/** Progress from the last milestone to the next — a bar that is always partly full. */
@Composable
private fun MilestoneBar(current: Int, from: Int, next: Int, tier: String) {
    Column(verticalArrangement = Arrangement.spacedBy(AnkiSpacing.inner)) {
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            Text("Next milestone · $next days", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Text("${days(next - current)} to go", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        val color = if (tier == "out") MaterialTheme.colorScheme.onSurfaceVariant else GamePalette.flame(tier).first
        ProgressTrack(progress = (current - from).toFloat() / (next - from).coerceAtLeast(1), color = color)
    }
}

/**
 * The last five weeks, one square per day, oldest at the top-left and today at the bottom-right.
 *
 * Shaded by how much was learned that day rather than drawn as on/off, so the strip shows effort.
 * Rest days are hollow violet, repaired days hollow ember — covered, not studied. Days before the
 * student ever started are blank rather than misses: someone who found the app last week hasn't
 * failed for a month.
 */
@Composable
private fun ActivityStrip(days: List<StreakDayDto>) {
    Column(verticalArrangement = Arrangement.spacedBy(CELL_GAP)) {
        SectionLabel("Last 5 weeks")
        Spacer(Modifier.height(AnkiSpacing.tight))
        // Fixed-size cells, not stretched to the card: at full width each day became a large tile
        // and the strip turned into the hero of the screen. It is a detail you glance at.
        days.chunked(7).forEach { week ->
            Row(horizontalArrangement = Arrangement.spacedBy(CELL_GAP)) {
                week.forEach { day -> DayCell(day, Modifier.size(CELL_SIZE)) }
            }
        }
    }
}

@Composable
private fun DayCell(day: StreakDayDto, modifier: Modifier) {
    val shape = RoundedCornerShape(5.dp)
    val base = modifier.clip(shape)
    val label = "${day.date}: ${day.state}${if (day.count > 0) ", ${day.count} lessons" else ""}"

    Box(
        modifier = when (day.state) {
            "studied" -> base.background(AnkiPalette.violetSoft.copy(alpha = intensity(day.count)))
            "rested" -> base.border(1.5.dp, AnkiPalette.violetSoft.copy(alpha = 0.55f), shape)
            "repaired" -> base.border(1.5.dp, GamePalette.ember.copy(alpha = 0.75f), shape)
            "today" -> base.border(1.5.dp, MaterialTheme.colorScheme.primary, shape)
            "missed" -> base.background(AnkiPalette.track.copy(alpha = 0.55f))
            else -> base.background(AnkiPalette.surfaceRaised.copy(alpha = 0.5f)) // before
        }.semantics { contentDescription = label },
    )
}

/** Three steps of shading, not a continuous scale: at this size more steps are indistinguishable,
 * and a few clear levels read better than a gradient the eye can't resolve. */
private fun intensity(count: Int): Float = when {
    count >= 6 -> 1.0f
    count >= 3 -> 0.72f
    else -> 0.45f
}

@Composable
private fun RestDays(streak: StreakDto) {
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AnkiSpacing.inner)) {
        Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
            repeat(streak.maxRestDays) { index ->
                val held = index < streak.restDays
                Box(
                    modifier = Modifier
                        .size(9.dp)
                        .clip(RoundedCornerShape(3.dp))
                        .then(
                            if (held) {
                                Modifier.background(AnkiPalette.violetSoft)
                            } else {
                                Modifier.border(1.dp, AnkiPalette.track, RoundedCornerShape(3.dp))
                            },
                        ),
                )
            }
        }
        Text(
            if (streak.restDays >= streak.maxRestDays) {
                "Rest days · ${streak.restDays} of ${streak.maxRestDays}"
            } else {
                "Rest days · next in ${streak.nextRestDayIn}"
            },
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

private fun days(n: Int) = if (n == 1) "1 day" else "$n days"

/** Time left until local midnight, when today's chance ends. */
private fun untilMidnight(): String {
    val now = LocalDateTime.now()
    val minutes = Duration.between(now, now.toLocalDate().plusDays(1).atStartOfDay()).toMinutes().coerceAtLeast(1)
    return if (minutes >= 60) "${minutes / 60}h ${minutes % 60}m" else "${minutes}m"
}

private val CELL_GAP = 5.dp
private val CELL_SIZE = 20.dp
