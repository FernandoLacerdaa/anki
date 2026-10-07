package com.anki.companion.presentation.progress

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.LinearOutSlowInEasing
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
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
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.TransformOrigin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import com.anki.companion.data.api.dto.AchievementDto
import com.anki.companion.data.api.dto.AchievementsDto
import com.anki.companion.data.api.dto.LevelDto
import com.anki.companion.presentation.components.AnkiCard
import com.anki.companion.presentation.components.ProgressTrack
import com.anki.companion.presentation.components.SectionLabel
import com.anki.companion.presentation.theme.AnkiPalette
import com.anki.companion.presentation.theme.AnkiShapes
import com.anki.companion.presentation.theme.AnkiSpacing
import com.anki.companion.presentation.theme.GamePalette
import kotlin.math.cos
import kotlin.math.sin

/*
 * The game layer's building blocks: flame, goal ring, level, medals, and the moment an achievement
 * is earned. The same shapes and hex values as the web dashboard and the watch.
 *
 * Animation is spent only on moments: the flame ignites once when it appears, the ring fills once,
 * a medal pops once. Nothing loops — an infinite animation is a frame loop that never idles, running
 * the whole time the tab is open, for decoration (the same reason SkeletonBlock doesn't shimmer).
 */

private const val FLAME_OUTER =
    "M12 1.6C12.4 4.6 14.2 6.4 16 8.3C18 10.4 19.6 12.6 19.6 15.4C19.6 19.6 16.2 22.4 12 22.4C7.8 22.4 4.4 19.6 4.4 15.4C4.4 12.9 5.6 10.8 7.4 9.4C7.4 11.2 8.3 12.6 9.6 13.2C9.2 9.2 10.4 5 12 1.6Z"
private const val FLAME_INNER =
    "M12 12.2C13.2 13.6 14.6 14.8 14.6 16.8C14.6 18.6 13.4 19.8 12 19.8C10.6 19.8 9.4 18.6 9.4 16.8C9.4 15.6 10.1 14.6 10.9 14C11 15 11.5 15.7 12.1 15.9C11.9 14.6 11.9 13.3 12 12.2Z"
private const val SPARK = "M12 2.5L14.4 9.6L21.5 12L14.4 14.4L12 21.5L9.6 14.4L2.5 12L9.6 9.6Z"
private const val CHECK = "M5 12.5L9.5 17L19 7.5"

/** The streak's flame. Its tier (and so its colour) comes from the server. */
@Composable
fun Flame(tier: String, size: Dp, modifier: Modifier = Modifier) {
    val (outer, core) = GamePalette.flame(tier)
    val outerPath = remember { PathParser().parsePathString(FLAME_OUTER).toPath() }
    val innerPath = remember { PathParser().parsePathString(FLAME_INNER).toPath() }
    val lit = tier != "out"
    val ignite = remember(tier) { Animatable(if (lit) 0.55f else 1f) }
    LaunchedEffect(tier) { ignite.animateTo(1f, spring(dampingRatio = 0.42f, stiffness = 260f)) }

    Canvas(
        modifier
            .size(size)
            .graphicsLayer {
                scaleX = ignite.value
                scaleY = ignite.value
                transformOrigin = TransformOrigin(0.5f, 0.9f)
            },
    ) {
        if (lit) {
            // A soft halo instead of a drop shadow: Compose has no path shadow, and a radial wash
            // reads as light coming off the flame.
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

/**
 * The daily goal ring. Kept separate from the streak on purpose: one lesson keeps the streak, the
 * goal is extra — so an ambitious goal can never cost someone their streak. A nearly-closed ring
 * pulls harder than a number (the goal-gradient effect), which is why it's a ring at all.
 */
@Composable
fun GoalRing(done: Int, goal: Int, met: Boolean, size: Dp = 64.dp) {
    val target = (done.toFloat() / goal.coerceAtLeast(1)).coerceIn(0f, 1f)
    val sweep = remember { Animatable(0f) }
    LaunchedEffect(target) { sweep.animateTo(target, tween(700, easing = FastOutSlowInEasing)) }
    val color = if (met) AnkiPalette.success else AnkiPalette.violetSoft

    Box(
        modifier = Modifier.size(size).semantics { contentDescription = "$done of $goal lessons today" },
        contentAlignment = Alignment.Center,
    ) {
        Canvas(Modifier.size(size)) {
            val stroke = 6.dp.toPx()
            val topLeft = Offset(stroke / 2, stroke / 2)
            val arc = Size(this.size.width - stroke, this.size.height - stroke)
            drawArc(AnkiPalette.track, 0f, 360f, false, topLeft, arc, style = Stroke(stroke))
            if (sweep.value > 0f) {
                drawArc(color, -90f, 360f * sweep.value, false, topLeft, arc, style = Stroke(stroke, cap = StrokeCap.Round))
            }
        }
        Text(
            "${done.coerceAtMost(99)}/$goal",
            style = MaterialTheme.typography.titleSmall.copy(fontWeight = FontWeight.SemiBold),
            color = MaterialTheme.colorScheme.onSurface,
        )
    }
}

/** Named presets rather than a free number: a commitment with a name is easier to pick and keep. */
private val GOALS = listOf(1 to "Casual", 3 to "Regular", 5 to "Serious", 10 to "Intense")

@Composable
fun GoalPicker(current: Int, onPick: (Int) -> Unit) {
    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        GOALS.forEach { (goal, label) ->
            val selected = goal == current
            Column(
                modifier = Modifier
                    .weight(1f)
                    .clip(AnkiShapes.inset)
                    .background(AnkiPalette.surfaceRaised)
                    .then(if (selected) Modifier.border(1.5.dp, MaterialTheme.colorScheme.primary, AnkiShapes.inset) else Modifier)
                    .clickable { onPick(goal) }
                    .padding(vertical = AnkiSpacing.inner),
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                Text(goal.toString(), style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.SemiBold))
                Text(label, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}

/** XP only ever goes up — the counterweight to a streak that can be lost. */
@Composable
fun LevelCard(level: LevelDto) {
    AnkiCard {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AnkiSpacing.between)) {
                Box(
                    modifier = Modifier.size(38.dp).clip(RoundedCornerShape(12.dp)).background(AnkiPalette.accentWash),
                    contentAlignment = Alignment.Center,
                ) {
                    Text(
                        level.level.toString(),
                        style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.Bold),
                        color = AnkiPalette.violetSoft,
                    )
                }
                Column {
                    Text(level.title, style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.onSurface)
                    Text("Level ${level.level}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
            Text("${level.xp} XP", style = MaterialTheme.typography.titleSmall, color = AnkiPalette.violetSoft)
        }
        Spacer(Modifier.height(AnkiSpacing.inner))
        ProgressTrack(progress = level.progress)
        Spacer(Modifier.height(AnkiSpacing.tight))
        Text(
            "${level.xpToNext} XP to level ${level.level + 1} · 10 XP per lesson",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

/** A medal: the tier's colour once earned, grey until then. */
@Composable
fun Medal(achievement: AchievementDto, size: Dp, modifier: Modifier = Modifier) {
    val tint = if (achievement.unlocked) GamePalette.medal(achievement.tier) else MaterialTheme.colorScheme.onSurfaceVariant
    val glyph = remember(achievement.category) {
        PathParser().parsePathString(
            when (achievement.category) {
                "streak" -> FLAME_OUTER
                "learning" -> SPARK
                else -> CHECK
            },
        ).toPath()
    }
    val stroked = achievement.category != "streak" && achievement.category != "learning"
    Box(
        modifier = modifier
            .size(size)
            .clip(CircleShape)
            .background(if (achievement.unlocked) tint.copy(alpha = 0.16f) else AnkiPalette.surfaceRaised)
            .then(if (achievement.unlocked) Modifier.border(1.5.dp, tint, CircleShape) else Modifier)
            .graphicsLayer { alpha = if (achievement.unlocked) 1f else 0.5f },
        contentAlignment = Alignment.Center,
    ) {
        Canvas(Modifier.size(size * 0.45f)) {
            val k = this.size.minDimension / 24f
            scale(k, k, pivot = Offset.Zero) {
                if (stroked) {
                    drawPath(glyph, tint, style = Stroke(width = 2.6f, cap = StrokeCap.Round, join = StrokeJoin.Round))
                } else {
                    drawPath(glyph, tint)
                }
            }
        }
    }
}

/**
 * Achievements: earned first, then the locked ones closest to being earned — the nearest goal is the
 * most useful thing to show beside what's done. Locked ones show their progress: an unfinished bar
 * pulls (the Zeigarnik effect), a hidden goal doesn't.
 */
@Composable
fun AchievementsSection(data: AchievementsDto) {
    var showAll by rememberSaveable { mutableStateOf(false) }
    val sorted = remember(data) {
        data.achievements.sortedWith(compareBy<AchievementDto> { !it.unlocked }.thenByDescending { if (it.unlocked) 0f else it.progress })
    }
    val shown = if (showAll) sorted else sorted.take(6)

    Column(verticalArrangement = Arrangement.spacedBy(AnkiSpacing.inner)) {
        Row(
            modifier = Modifier.fillMaxWidth().padding(top = AnkiSpacing.inner),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            SectionLabel("Achievements")
            Text(
                "${data.unlockedCount} of ${data.total}",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        AnkiCard {
            shown.chunked(3).forEachIndexed { index, row ->
                if (index > 0) Spacer(Modifier.height(AnkiSpacing.between))
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(AnkiSpacing.inner)) {
                    row.forEach { BadgeCell(it, Modifier.weight(1f)) }
                    repeat(3 - row.size) { Spacer(Modifier.weight(1f)) }
                }
            }
            if (sorted.size > 6) {
                TextButton(onClick = { showAll = !showAll }, modifier = Modifier.align(Alignment.CenterHorizontally)) {
                    Text(
                        if (showAll) "Show less" else "Show all ${sorted.size}",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }
    }
}

@Composable
private fun BadgeCell(a: AchievementDto, modifier: Modifier) {
    Column(
        modifier = modifier.semantics {
            contentDescription = "${a.title}: ${a.description}. " + if (a.unlocked) "Earned" else "${a.value} of ${a.threshold}"
        },
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Medal(a, 50.dp)
        Spacer(Modifier.height(AnkiSpacing.inner))
        Text(
            a.title,
            style = MaterialTheme.typography.labelLarge,
            color = if (a.unlocked) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.onSurfaceVariant,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
        Text(
            a.description,
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            textAlign = TextAlign.Center,
            maxLines = 2,
        )
        if (!a.unlocked && a.threshold > 1 && a.progress > 0f) {
            Spacer(Modifier.height(AnkiSpacing.tight + 2.dp))
            ProgressTrack(
                progress = a.progress,
                height = 3.dp,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.fillMaxWidth(0.56f),
            )
        }
    }
}

/**
 * The moment an achievement is earned: a burst, a medal that pops, a haptic tick — once, then out of
 * the way. Celebration is proportional to the thing celebrated; this is the biggest moment the app
 * has, so it is the only place with this much motion. Compose scales every animation here by the
 * system's animator duration, so "remove animations" in accessibility settings turns it off.
 */
@Composable
fun CelebrationDialog(achievement: AchievementDto, remaining: Int, onDismiss: () -> Unit) {
    val haptics = LocalHapticFeedback.current
    val pop = remember(achievement.key) { Animatable(0.3f) }
    val burst = remember(achievement.key) { Animatable(0f) }
    LaunchedEffect(achievement.key) {
        haptics.performHapticFeedback(HapticFeedbackType.LongPress)
        pop.animateTo(1f, spring(dampingRatio = 0.45f, stiffness = 320f))
    }
    LaunchedEffect(achievement.key) { burst.animateTo(1f, tween(900, easing = LinearOutSlowInEasing)) }
    val tint = GamePalette.medal(achievement.tier)

    Dialog(onDismissRequest = onDismiss) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(22.dp))
                .background(AnkiPalette.surface)
                .padding(start = 24.dp, end = 24.dp, top = 30.dp, bottom = 20.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Box(contentAlignment = Alignment.Center, modifier = Modifier.size(150.dp)) {
                Canvas(Modifier.size(150.dp)) {
                    val t = burst.value
                    if (t < 1f) {
                        val reach = size.minDimension / 2 * t
                        repeat(14) { i ->
                            val angle = Math.toRadians(i * 360.0 / 14)
                            drawCircle(
                                color = (if (i % 2 == 0) tint else AnkiPalette.violetSoft).copy(alpha = 1f - t),
                                radius = 3.dp.toPx(),
                                center = center + Offset((cos(angle) * reach).toFloat(), (sin(angle) * reach).toFloat()),
                            )
                        }
                    }
                }
                Medal(achievement, 88.dp, Modifier.graphicsLayer { scaleX = pop.value; scaleY = pop.value })
            }
            SectionLabel("Achievement unlocked")
            Spacer(Modifier.height(AnkiSpacing.tight))
            Text(
                achievement.title,
                style = MaterialTheme.typography.titleLarge.copy(fontWeight = FontWeight.SemiBold),
                color = MaterialTheme.colorScheme.onSurface,
            )
            Text(
                achievement.description,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                textAlign = TextAlign.Center,
            )
            Spacer(Modifier.height(AnkiSpacing.sectionGap))
            Button(
                onClick = onDismiss,
                shape = AnkiShapes.button,
                colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.primary),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Text(if (remaining > 1) "Next" else "Nice", fontWeight = FontWeight.SemiBold)
            }
        }
    }
}
