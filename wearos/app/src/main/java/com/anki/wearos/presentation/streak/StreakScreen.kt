package com.anki.wearos.presentation.streak

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.TransformOrigin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.wear.compose.foundation.lazy.ScalingLazyColumn
import androidx.wear.compose.foundation.lazy.ScalingLazyColumnDefaults
import androidx.wear.compose.foundation.lazy.rememberScalingLazyListState
import androidx.wear.compose.material.MaterialTheme
import androidx.wear.compose.material.Text
import com.anki.wearos.data.api.dto.AchievementDto
import com.anki.wearos.data.api.dto.StreakDayDto
import com.anki.wearos.data.api.dto.StreakDto
import com.anki.wearos.presentation.components.AccentDot
import com.anki.wearos.presentation.components.AnkiScaffold
import com.anki.wearos.presentation.components.ErrorState
import com.anki.wearos.presentation.components.ProgressTrack
import com.anki.wearos.presentation.components.SkeletonBlock
import com.anki.wearos.presentation.components.rotaryScroll
import com.anki.wearos.presentation.theme.AnkiPalette
import com.anki.wearos.presentation.theme.AnkiSpacing
import com.anki.wearos.presentation.theme.GamePalette
import java.time.LocalDate
import java.time.format.TextStyle
import java.util.Locale

/**
 * The study streak, one swipe from the library — the same game as the phone, re-pitched for a
 * round 1.2" screen.
 *
 * Built as a glance plus detail. The glance fills the first screen and needs no scrolling: today's
 * goal count, the flame and number, the personal record, one tinted status pill, and the week. The
 * detail — a new badge, the next milestone, the level, rest days — sits below the fold for the bezel.
 * Everything used to be one list that never fit, so the level ran under the page dots.
 *
 * The daily goal is the screen's own edge: an arc around the bezel that fills with each lesson, the
 * way activity rings do. On a round watch that is the most glanceable place there is, and it costs
 * no room in the middle.
 *
 * Centred throughout. On a round display, left-aligned content runs into the bezel; a centred column
 * reads as deliberate.
 */
@Composable
fun StreakScreen(
    viewModel: StreakViewModel = hiltViewModel(),
    /** False while this is the off-screen page, so it doesn't hold the bezel's focus. */
    active: Boolean = true,
) {
    val state by viewModel.uiState.collectAsState()

    when (val current = state) {
        is StreakUiState.Loading -> AnkiScaffold(listState = null) {
            Column(
                modifier = Modifier.fillMaxSize(),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.Center,
            ) {
                SkeletonBlock(width = 48.dp, height = 36.dp)
                Spacer(Modifier.height(AnkiSpacing.inner))
                SkeletonBlock(width = 120.dp, height = 12.dp)
            }
        }
        is StreakUiState.Error -> AnkiScaffold(listState = null) {
            ErrorState(error = current.error, onRetry = { viewModel.refresh() })
        }
        is StreakUiState.Ready -> StreakContent(current.streak, current.unlocked, current.unlockedCount, active)
    }
}

@Composable
internal fun StreakContent(streak: StreakDto, unlocked: AchievementDto?, unlockedCount: Int, active: Boolean) {
    // Centred on the "best" caption, not the top: that puts the whole glance — goal, flame and
    // number, status, the week — inside the circle at rest, between the time and the page dots.
    // The detail (badge, milestone, level, rest days) sits below the fold for the bezel to reach.
    // Still a scrolling list so that large system fonts scroll instead of losing the bottom.
    val listState = rememberScalingLazyListState(initialCenterItemIndex = GLANCE_CENTRE)
    // No position indicator: the goal ring already owns the screen's edge, and the indicator was
    // drawn straight on top of it.
    AnkiScaffold(listState = listState, showPositionIndicator = false, timeAnchorItem = GLANCE_CENTRE) {
        Box(Modifier.fillMaxSize()) {
            EdgeGoalRing(streak.todayLessons, streak.dailyGoal, streak.goalMetToday)
            ScalingLazyColumn(
                state = listState,
                modifier = Modifier.fillMaxSize().rotaryScroll(listState, active),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(AnkiSpacing.tight),
                // Barely any shrink: this is a glance screen, and Wear's default 0.7 made the week
                // row and status visibly smaller than the number they belong to.
                scalingParams = ScalingLazyColumnDefaults.scalingParams(edgeScale = 0.9f, edgeAlpha = 0.6f),
            ) {
                // --- The glance ---
                item { GoalCaption(streak) }
                item { Hero(streak) }
                item { RecordCaption(streak) }
                item { StatusPill(streak) }
                item { WeekRow(streak.days.takeLast(7)) }
                // Room for the page dots: without it the first detail line peeked out underneath
                // them, and the glance ended in a collision instead of at the week.
                item { Spacer(Modifier.height(FOLD_GAP)) }
                // --- Below the fold ---
                if (unlocked != null) item { UnlockedChip(unlocked, unlockedCount) }
                item { MilestoneLine(streak) }
                item { LevelLine(streak) }
                item { RestDays(streak) }
            }
        }
    }
}

/**
 * The daily goal as an arc around the bezel. Two gaps: one at the top for the time, one at the
 * bottom for the page dots — the arc runs down the right side, then up the left, as one clockwise
 * stroke, so filling it reads as a single motion.
 */
@Composable
private fun EdgeGoalRing(done: Int, goal: Int, met: Boolean) {
    val target = (done.toFloat() / goal.coerceAtLeast(1)).coerceIn(0f, 1f)
    val fill = remember { Animatable(0f) }
    LaunchedEffect(target) { fill.animateTo(target, tween(800, easing = FastOutSlowInEasing)) }
    val color = if (met) AnkiPalette.success else AnkiPalette.violetSoft

    Canvas(
        Modifier
            .fillMaxSize()
            .padding(3.dp)
            .semantics { contentDescription = "$done of $goal lessons today" },
    ) {
        val stroke = 5.dp.toPx()
        val topLeft = Offset(stroke / 2, stroke / 2)
        val arc = Size(size.width - stroke, size.height - stroke)
        // Canvas angles: 0° is 3 o'clock, clockwise. Right side: from 2 o'clock (-60°) down to just
        // right of 6 (70°). Left side: from just left of 6 (110°) up to 10 o'clock (240°).
        val segments = listOf(-60f to 130f, 110f to 130f)
        segments.forEach { (start, sweep) ->
            drawArc(AnkiPalette.track, start, sweep, false, topLeft, arc, style = Stroke(stroke, cap = StrokeCap.Round))
        }
        var remaining = fill.value * 260f
        segments.forEach { (start, sweep) ->
            val drawn = remaining.coerceAtMost(sweep)
            if (drawn > 0f) {
                drawArc(color, start, drawn, false, topLeft, arc, style = Stroke(stroke, cap = StrokeCap.Round))
            }
            remaining -= drawn
        }
    }
}

/** Labels the ring around the edge, which otherwise means nothing at a glance. */
@Composable
private fun GoalCaption(streak: StreakDto) {
    Text(
        "${streak.todayLessons.coerceAtMost(99)}/${streak.dailyGoal} TODAY",
        style = MaterialTheme.typography.caption3.copy(fontWeight = FontWeight.Medium, letterSpacing = 0.8.sp),
        color = if (streak.goalMetToday) AnkiPalette.success else MaterialTheme.colors.onSurfaceVariant,
    )
}

@Composable
private fun Hero(streak: StreakDto) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(6.dp),
        modifier = Modifier.semantics { contentDescription = "${streak.current} day streak" },
    ) {
        Flame(streak.flame, 34.dp)
        Text(
            streak.current.toString(),
            style = MaterialTheme.typography.title3.copy(fontSize = 46.sp, lineHeight = 48.sp, fontWeight = FontWeight.SemiBold),
            color = if (streak.current > 0) MaterialTheme.colors.onSurface else MaterialTheme.colors.onSurfaceVariant,
        )
    }
}

/** The personal record, framed to pull: while you are on your best run it says so; otherwise it
 * names the number to beat. */
@Composable
private fun RecordCaption(streak: StreakDto) {
    val onRecord = streak.current > 1 && streak.current >= streak.longest
    Text(
        when {
            onRecord -> "day streak · your best yet"
            streak.longest > streak.current -> "day streak · best ${streak.longest}"
            else -> "day streak"
        },
        style = MaterialTheme.typography.caption2,
        color = if (onRecord) GamePalette.flame(streak.flame).first else MaterialTheme.colors.onSurfaceVariant,
    )
}

/**
 * What today needs, as one tinted pill — the line a glance is for. Its colour carries the meaning
 * before the words are read: green is done, ember is at stake, violet is an invitation.
 */
@Composable
private fun StatusPill(streak: StreakDto) {
    val repair = streak.repair
    val (color, text) = when {
        repair != null -> GamePalette.ember to "Win back ${repair.atStake} days · ${repair.done}/${repair.needed}"
        streak.goalMetToday -> AnkiPalette.success to "Goal complete"
        streak.studiedToday -> AnkiPalette.success to "Streak safe · ${streak.dailyGoal - streak.todayLessons} to goal"
        streak.current > 0 -> GamePalette.ember to "Keep it alive today"
        streak.longest > 0 -> AnkiPalette.violetSoft to "Start a new streak"
        else -> AnkiPalette.violetSoft to "Start your first streak"
    }
    Text(
        text,
        style = MaterialTheme.typography.caption2.copy(fontWeight = FontWeight.Medium),
        color = color,
        maxLines = 1,
        modifier = PaddingTop
            .clip(RoundedCornerShape(50))
            .background(color.copy(alpha = 0.14f))
            .padding(horizontal = 12.dp, vertical = 5.dp),
    )
}

private const val FLAME_OUTER =
    "M12 1.6C12.4 4.6 14.2 6.4 16 8.3C18 10.4 19.6 12.6 19.6 15.4C19.6 19.6 16.2 22.4 12 22.4C7.8 22.4 4.4 19.6 4.4 15.4C4.4 12.9 5.6 10.8 7.4 9.4C7.4 11.2 8.3 12.6 9.6 13.2C9.2 9.2 10.4 5 12 1.6Z"
private const val FLAME_INNER =
    "M12 12.2C13.2 13.6 14.6 14.8 14.6 16.8C14.6 18.6 13.4 19.8 12 19.8C10.6 19.8 9.4 18.6 9.4 16.8C9.4 15.6 10.1 14.6 10.9 14C11 15 11.5 15.7 12.1 15.9C11.9 14.6 11.9 13.3 12 12.2Z"

/** Same flame as the phone. It ignites once when it appears and then holds still — on a watch, a
 * looping animation is a battery cost paid for as long as the page is open. */
@Composable
private fun Flame(tier: String, size: Dp) {
    val (outer, core) = GamePalette.flame(tier)
    val outerPath = remember { PathParser().parsePathString(FLAME_OUTER).toPath() }
    val innerPath = remember { PathParser().parsePathString(FLAME_INNER).toPath() }
    val lit = tier != "out"
    val ignite = remember(tier) { Animatable(if (lit) 0.55f else 1f) }
    LaunchedEffect(tier) { ignite.animateTo(1f, spring(dampingRatio = 0.42f, stiffness = 260f)) }
    Canvas(
        Modifier
            .size(size)
            .graphicsLayer {
                scaleX = ignite.value
                scaleY = ignite.value
                transformOrigin = TransformOrigin(0.5f, 0.9f)
            },
    ) {
        if (lit) {
            drawCircle(
                brush = Brush.radialGradient(listOf(outer.copy(alpha = 0.32f), Color.Transparent)),
                radius = this.size.minDimension * 0.72f,
                center = Offset(this.size.width / 2, this.size.height * 0.62f),
            )
        }
        val k = this.size.minDimension / 24f
        scale(k, k, pivot = Offset.Zero) {
            drawPath(outerPath, outer)
            drawPath(innerPath, core)
        }
    }
}

/** Something new was earned. The watch announces it — what, and that it's new — and the phone plays
 * the moment and marks it seen, so the watch never consumes it. */
@Composable
private fun UnlockedChip(a: AchievementDto, count: Int) {
    val tint = GamePalette.medal(a.tier)
    Column(
        horizontalAlignment = Alignment.CenterHorizontally,
        modifier = PaddingTop
            .clip(RoundedCornerShape(16.dp))
            .background(tint.copy(alpha = 0.12f))
            .padding(horizontal = 14.dp, vertical = 6.dp),
    ) {
        Text(
            if (count > 1) "NEW BADGES" else "NEW BADGE",
            style = MaterialTheme.typography.caption3.copy(fontSize = 10.sp, letterSpacing = 0.8.sp),
            color = tint,
        )
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            Box(Modifier.size(8.dp).clip(CircleShape).background(tint))
            Text(
                if (count > 1) "${a.title} +${count - 1}" else a.title,
                style = MaterialTheme.typography.caption2.copy(fontWeight = FontWeight.Medium),
                color = MaterialTheme.colors.onSurface,
                maxLines = 1,
            )
        }
    }
}

/** The last seven days, today on the right, each with its weekday initial beneath. */
@Composable
private fun WeekRow(days: List<StreakDayDto>) {
    Row(
        horizontalArrangement = Arrangement.spacedBy(CELL_GAP),
        modifier = PaddingTop,
    ) {
        days.forEach { day ->
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                DayCell(day)
                Spacer(Modifier.height(3.dp))
                Text(
                    weekdayInitial(day.date),
                    style = MaterialTheme.typography.caption3.copy(fontSize = 9.sp, lineHeight = 10.sp),
                    color = MaterialTheme.colors.onSurfaceVariant,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.width(CELL_SIZE),
                )
            }
        }
    }
}

@Composable
private fun DayCell(day: StreakDayDto) {
    val shape = RoundedCornerShape(4.dp)
    val base = Modifier.size(CELL_SIZE).clip(shape)
    Box(
        modifier = when (day.state) {
            "studied" -> base.background(AnkiPalette.violetSoft.copy(alpha = intensity(day.count)))
            "rested" -> base.border(1.5.dp, AnkiPalette.violetSoft.copy(alpha = 0.55f), shape)
            "repaired" -> base.border(1.5.dp, GamePalette.ember.copy(alpha = 0.75f), shape)
            "today" -> base.border(1.5.dp, MaterialTheme.colors.primary, shape)
            "missed" -> base.background(AnkiPalette.track.copy(alpha = 0.55f))
            else -> base.background(AnkiPalette.surfaceRaised.copy(alpha = 0.5f))
        }.semantics { contentDescription = "${day.date}: ${day.state}" },
    )
}

/** The next milestone and how close it is, in the flame's colour — the bar that is always partly
 * full, which is the point: a goal in sight pulls harder than one out of view. */
@Composable
private fun MilestoneLine(streak: StreakDto) {
    val next = streak.nextMilestone ?: return
    val from = streak.lastMilestone ?: 0
    val color = if (streak.flame == "out") MaterialTheme.colors.onSurfaceVariant else GamePalette.flame(streak.flame).first
    Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = PaddingTop.width(116.dp)) {
        Text("NEXT MILESTONE", style = MaterialTheme.typography.caption3, color = MaterialTheme.colors.onSurfaceVariant)
        Spacer(Modifier.height(4.dp))
        ProgressTrack(
            progress = (streak.current - from).toFloat() / (next - from).coerceAtLeast(1),
            height = 3.dp,
            color = color,
            modifier = Modifier.fillMaxWidth(),
        )
        Spacer(Modifier.height(3.dp))
        val left = next - streak.current
        Text(
            "$next days · $left to go",
            style = MaterialTheme.typography.caption3.copy(fontSize = 10.sp),
            color = MaterialTheme.colors.onSurfaceVariant,
        )
    }
}

/** The level, which only ever goes up — the counterweight to a streak that can be lost. */
@Composable
private fun LevelLine(streak: StreakDto) {
    val level = streak.level
    Column(
        horizontalAlignment = Alignment.CenterHorizontally,
        modifier = PaddingTop.width(116.dp),
    ) {
        Text(
            "LV ${level.level} · ${level.title.uppercase()}",
            style = MaterialTheme.typography.caption3,
            color = AnkiPalette.violetSoft,
        )
        Spacer(Modifier.height(4.dp))
        ProgressTrack(progress = level.progress, height = 3.dp, modifier = Modifier.fillMaxWidth())
        Spacer(Modifier.height(3.dp))
        Text(
            "${level.xpToNext} XP to next",
            style = MaterialTheme.typography.caption3.copy(fontSize = 10.sp),
            color = MaterialTheme.colors.onSurfaceVariant,
        )
    }
}

@Composable
private fun RestDays(streak: StreakDto) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(AnkiSpacing.inner),
        modifier = PaddingTop.padding(bottom = 14.dp),
    ) {
        Row(horizontalArrangement = Arrangement.spacedBy(3.dp)) {
            repeat(streak.maxRestDays) { index ->
                val held = index < streak.restDays
                Box(
                    modifier = Modifier
                        .size(7.dp)
                        .clip(RoundedCornerShape(2.dp))
                        .then(
                            if (held) Modifier.background(AnkiPalette.violetSoft)
                            else Modifier.border(1.dp, AnkiPalette.track, RoundedCornerShape(2.dp)),
                        ),
                )
            }
        }
        Text(
            if (streak.restDays >= streak.maxRestDays) "Rest days full" else "Rest day in ${streak.nextRestDayIn}",
            style = MaterialTheme.typography.caption3,
            color = MaterialTheme.colors.onSurfaceVariant,
        )
    }
}

/** Mon -> "M". Parsed from the server's ISO date, in the watch's locale. */
private fun weekdayInitial(isoDate: String): String = runCatching {
    LocalDate.parse(isoDate).dayOfWeek.getDisplayName(TextStyle.NARROW, Locale.getDefault())
}.getOrDefault("")

private fun intensity(count: Int): Float = when {
    count >= 6 -> 1.0f
    count >= 3 -> 0.72f
    else -> 0.45f
}

/** The item the page opens centred on — the "best" caption, which puts the whole glance in view. */
private const val GLANCE_CENTRE = 2

/** Empty space between the glance and the detail below it, sized to clear the page dots. */
private val FOLD_GAP = 30.dp

private val CELL_SIZE = 16.dp
private val CELL_GAP = 5.dp
/** A little separation above each secondary line, so the number keeps its room. */
private val PaddingTop = Modifier.padding(top = 6.dp)
