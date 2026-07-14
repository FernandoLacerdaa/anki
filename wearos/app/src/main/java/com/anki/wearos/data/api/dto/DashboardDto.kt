package com.anki.wearos.data.api.dto

import com.squareup.moshi.Json
import com.squareup.moshi.JsonClass

/** Mirrors backend/app/schemas/dashboard.py's DashboardSummary — the watch shows an
 * abbreviated slice of this (see ProgressScreen), the full graph view is the phone/dashboard's
 * job, not the watch's. */
@JsonClass(generateAdapter = true)
data class DashboardSummaryDto(
    @Json(name = "concepts_total") val conceptsTotal: Int,
    @Json(name = "concepts_by_knowledge_state") val conceptsByKnowledgeState: Map<String, Int>,
    @Json(name = "mastery_avg") val masteryAvg: Double,
    @Json(name = "transfer_ability_avg") val transferAbilityAvg: Double,
    @Json(name = "curiosity_avg") val curiosityAvg: Double,
    @Json(name = "misconceptions_open") val misconceptionsOpen: Int,
    @Json(name = "misconceptions_resolved") val misconceptionsResolved: Int,
    @Json(name = "connections_discovered_total") val connectionsDiscoveredTotal: Int,
    @Json(name = "connections_pending") val connectionsPending: Int,
    @Json(name = "connections_approved") val connectionsApproved: Int,
)
