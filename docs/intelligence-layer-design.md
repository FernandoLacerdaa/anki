# Intelligence Layer — Canonical Specification

Design phase per `STEP4_INTELLIGENCE_LAYER.md`. Steps 1–3's architecture, ontology, and ingestion pipeline are treated as immutable. This document extends — and where it goes deeper, supersedes — Step 2's Student Model (§7) and Notification Engine (§8) sketches; it does not touch the knowledge graph schema, extraction pipeline, or Teacher Agent built in Step 3.

Per the source doc's own rule: implementation proceeds **one milestone at a time**, each left fully tested before the next begins. This document covers Phases 1–11 (design); only Milestone 1 (§11) is implemented now.

---

## Phase 1 — Student Model

The central design decision: **per-concept state** (`review_state`, extended) vs. **per-user state** (a new lightweight table). Fields like mental fatigue and cognitive load describe the learner's condition *right now, across whatever they're studying* — folding them into a per-concept row would make them meaningless (fatigue isn't a property of one concept). Fields like mastery and transfer ability are inherently *about* a specific concept.

| Field | Scope | Class | Definition | Storage | Update rule | Decay |
|---|---|---|---|---|---|---|
| `stability`, `difficulty` | per-concept | Deterministic | FSRS memory parameters | `review_state` | py-fsrs `Scheduler.review_card` on each graded response | FSRS's own formula (no separate decay step) |
| `retrievability` | per-concept | Deterministic | FSRS recall probability at time *t*, closed-form from stability | computed, cached at last update | recomputed on read or on each event | continuous exponential-ish decay (FSRS formula) |
| `reps`, `lapses` | per-concept | Deterministic | counters | `review_state` | increment on graded response | none |
| `mental_model_maturity` | per-concept | Deterministic | distinct content_types answered correctly ÷ distinct content_types attempted, for this concept | `review_state` | recomputed from `review_logs` on each event | none (ratio, not time-decayed) |
| `transfer_ability` | per-concept | Probabilistic | accuracy on transfer-oriented content_types specifically (approximated today via `deep_question`/`why_question`, until dedicated Application/Challenge types ship — Step1 roadmap V1), sample-size-aware | `review_state` | recomputed from `review_logs` | none |
| `confidence` | per-concept | Probabilistic | inverse-normalized response-latency variance on recall-type responses; 0.5 neutral prior under 2 samples | `review_state` | recomputed from `review_logs` | none |
| `curiosity` | per-concept | Deterministic | rolling rate of `interesting` reactions for this concept | `review_state` | recomputed from `review_logs` | implicit — rolling window |
| `concept_confusion` | per-concept | Deterministic | co-occurrence of wrong answers across this concept's `contrasts`-linked neighbors | `review_state` | recomputed from `review_logs` + `concept_edges` | none |
| `misconception_pressure` | per-concept | Deterministic | count of unresolved `misconceptions` rows linked to this concept | `review_state` | recomputed from `misconceptions` | drops to 0 when resolved |
| `mastery` | per-concept | Probabilistic | weighted blend: `0.4·retrievability + 0.3·mental_model_maturity + 0.3·transfer_ability` | `review_state` | recomputed after the above | inherits retrievability's decay |
| `knowledge_state` | per-concept | Deterministic | discrete state, Phase 2 | `review_state` | derived after every event | demotion to `forgotten` is itself a decay-driven transition |
| `misconceived` | per-concept | Deterministic | bool, mirrors `misconception_pressure > 0` | `review_state` | derived | clears when resolved |
| `explanation_attempts` | per-concept | Deterministic | count of distinct content_types served while still below `understood` | `review_state` | increment | none |
| `connection_density` | per-concept | Deterministic | count of active edges to other `understood+` concepts | computed on read (graph query) | — | — |
| `knowledge_gaps` | per-user | Deterministic | prerequisite concepts with low mastery, graph traversal | computed on read | — | — |
| `mental_fatigue` | **per-user** | Probabilistic | rolling exponential decay of consecutive negative signals (ignored / didn't-know) | new `student_state` table | updated on each event | exponential toward 0 with no negative signals |
| `cognitive_load` | **per-user** | Probabilistic | joint signal from recent response latency + error rate across the active session | new `student_state` table | updated on each event | resets each session |
| `preferred_learning_style` | **per-user** | Deterministic | argmax success-rate by content_type across all concepts | new `student_state` table | periodic batch recompute | none |

**Zero fields require a live LLM call to update.** The only place raw model reasoning touches student state is the Misconception Detector (Step2 §4) *characterizing* a misconception — the resulting `misconception_pressure` count is then pure arithmetic. This is the concrete embodiment of "avoid prompt engineering as the primary source of intelligence": the intelligence is in the *shape* of these formulas and how the orchestrator (Phase 3) uses them, not in generating them.

`knowledge_gaps` and `connection_density` are deliberately **not stored columns** — both need a graph traversal that's only correct at query time (storing them risks staleness the moment a new edge or another concept's state changes). Computed on demand; caching is a pure performance optimization revisited only if it's measured to matter.

---

## Phase 2 — Knowledge State

Ten states, one orthogonal flag:

```
unknown → seen → recognized → recallable → understood → connected → mastered → teachable
                                  ↓ (retrievability decays below threshold, from any of recognized..teachable)
                               forgotten → recovered → (re-enters recallable, must re-earn understood/connected/mastered)

(orthogonal, any state) + unresolved misconception on this concept → misconceived flag
```

| Transition | Condition | Deterministic? |
|---|---|---|
| unknown → seen | a content_item has been served | yes |
| seen → recognized | first correct recall-type response | yes |
| recognized → recallable | ≥2 correct recall-type responses AND retrievability ≥ 0.7 | yes |
| recallable → understood | `mental_model_maturity` ≥ 0.5 (succeeded beyond pure recall) | yes |
| understood → connected | succeeded on a `connection` content_type AND ≥1 edge to another `understood+` concept | yes |
| connected → mastered | `transfer_ability` ≥ 0.6 AND `stability` ≥ 30 days | yes |
| mastered → teachable | succeeds on an "explain it back" prompt | **deferred** — needs the free-text grading path (Step1 roadmap V1), not built yet |
| any of {recognized..mastered} → forgotten | `retrievability` < 0.3 | yes |
| forgotten → recovered | next response is correct | yes — recovered re-enters at `recallable`, not back at its prior peak; relearning must re-demonstrate understanding, not just recall, matching how forgetting actually degrades transfer before it degrades recognition |

All of this is threshold logic over Phase 1's fields — no LLM involvement, matching the doc's instruction not to reach for AI where deterministic rules suffice.

---

## Phase 3 — Learning Orchestrator

The orchestrator is a **pipeline of deterministic filters ending in one scored decision** — never a single "ask the model what to do next" call.

```
1. Candidate generation (deterministic):
   due reviews (FSRS due_at <= now) ∪ knowledge_gaps ∪ Connection Discovery output (§5)
   ∪ Curiosity Engine output (§6) ∪ active Curriculum items (§9)
2. Hard-constraint filter (deterministic):
   quiet hours, daily cap already hit, eligibility gates (e.g. Challenge requires
   knowledge_state >= connected), cognitive_load too high for this content_type
3. Scoring (§4, deterministic, config-driven weights) ranks what's left
4. Diversity tie-break (deterministic): don't repeat last-N concept/content_type
5. ONLY NOW: if the winning candidate's content isn't cached, invoke the Content
   Generation Agent (Step2 §4) to actually generate it.
```

Steps 1–4 make **zero LLM calls**. The only AI involvement in "what happens next" is upstream and structural: the Connection Discovery Agent (§5) and Curiosity Engine (§6) each produce *candidates* that re-enter step 1 — they never bypass the deterministic scoring loop. This is the direct answer to "use AI only when semantic reasoning is required."

`mood` and `calendar` context fields are specified in the interface (`OrchestratorContext.mood: str | None`, `.calendar_busy: bool | None`) but have no producer yet — V2+, no reliable deterministic signal exists without a real integration.

---

## Phase 4 — Educational Scoring Function

```
score(concept, content_type) =
    w1 · novelty(concept, content_type)              # 1 if never served this pair, decays with repeat exposure
  + w2 · (1 - mastery(concept)) · graph_centrality(concept)   # expected_learning_gain: biggest gain where understanding is low but foundational
  + w3 · connection_potential(concept)               # count of 1-hop understood+ neighbors not yet in "connected" state with concept
  − w4 · |target_difficulty − current_difficulty|    # difficulty match — penalizes both too-easy AND too-hard
  + w5 · (1 - retrievability(concept))                # retention_benefit — forgetting risk
  + w6 · (transfer_ability_target − transfer_ability(concept))  # transfer_benefit — reward closing the gap specifically
  + w7 · motivation(concept)                          # recent positive-reaction rate on this concept
  + w8 · curiosity_affinity(concept, content_type)    # Step2 §6 surprise_score matching against Phase 1's curiosity signal
  − w9 · cognitive_load_penalty                       # global term, same for all candidates this pass
  + w10 · time_fit(content_type, time_available)      # matches content length to the attention window
```

`mastery_gate` (e.g. Challenge requires `knowledge_state >= connected`) is **not a scoring term** — it's a hard eligibility filter applied in step 2 of the orchestrator. Treating an invalid combination ("explain it back" on an `unknown` concept) as merely low-scoring rather than ineligible would let a bad enough day's scores serve it anyway; some combinations are simply invalid.

**Tradeoffs, named explicitly:** novelty competes with retention_benefit for the same notification slots (Step2's `novelty_budget` cap resolves this, unchanged); a huge `expected_learning_gain` candidate can still lose if `cognitive_load_penalty` + a large difficulty mismatch make it a bad fit *right now* — the system defers rather than force-feeds; `connection_potential` alone would over-index on already-well-connected concepts, which is exactly what the novelty budget guards against.

---

## Phase 5 — Connection Discovery Engine

Not a continuous black-box search — a **two-stage batch job**, run after each ingestion completes (never inside the Step3 ingestion pipeline itself — that pipeline is unchanged) and periodically thereafter over the whole graph:

**Stage 1 (deterministic, cheap):** for every pair of concepts with no existing edge, from *different* source documents, compute embedding cosine similarity (same embedding infra as concept dedup, Step2/3). Pairs in a **moderate similarity band** (0.55–0.85 — lower than the 0.87 dedup-merge threshold, since these should be similar-but-distinct, not duplicates) become candidates. Pure nearest-neighbor scan, no LLM cost.

**Stage 2 (semantic judgment, capped to top-K candidates per run):** a new **Connection Discovery Agent** (same pattern as Step2's Content Generation Agent) asks: "Do these share a genuine, non-obvious connection worth teaching explicitly?" → structured output `{is_genuine: bool, connection_type: str, description: str, confidence: float}`. Only confirmed, above-threshold pairs get persisted — as a `sibling` edge (reusing Step1's existing 5-type enum; no ontology change).

**Worked example, matching the source doc:** Linear Algebra uploaded day 1 → concepts "Eigenvectors", "Projections". ML uploaded day 21 → "PCA", "Least Squares", each embedding-close to the earlier pair, cross-document, no edge yet → Stage 1 flags the pair → Stage 2 confirms → `sibling` edge persisted → the edge instantly makes a `connection` content_item eligible in the orchestrator, and its high `connection_potential` score (§4) likely wins a notification slot soon after → the student sees "PCA and least squares both rely on eigenvectors and projections" as a proactive insight, exactly as specified.

---

## Phase 6 — Curiosity Engine

Reuses the existing Content Generation Agent (Step2 §4) in a specialized mode — **not a new agent** — generating `curiosity`/`historical_note` content_items carrying a `surprise_score` (already speced in Step2 §6).

**Eligibility, not force-serving:** a periodic batch job samples concepts already in `understood+` state (curiosity content about something not yet understood would confuse, not delight) and generates at most one curiosity-type item per concept per week. These enter the orchestrator's candidate pool exactly like anything else (§3) and win slots via `curiosity_affinity` (§4) only when the student's recent `curiosity` signal (Phase 1) is actually high.

Of the doc's eight requested flavors, **four ship now** (interesting facts, historical anecdotes, surprising implications, counterintuitive results) since they map directly onto existing content types. **Research questions, future topics, open problems, and career connections are V2 scope** — they need the `research_topic`/`industry_application` node types Step2's roadmap defers to Milestone 10; a stated cut, not an oversight.

---

## Phase 7 — Notification Engine

Every type, fully specified — never a bare "you have cards due":

| Type | Purpose | Timing | Priority | Ideal/day | Max/day | Conditions |
|---|---|---|---|---|---|---|
| Question (recall) | reinforce retention | FSRS due | medium | 2–4 | 6 | `knowledge_state ≥ recallable` |
| Insight | deepen a foundational concept | idle moments | medium-high | 1–2 | 3 | `knowledge_state ≥ understood` |
| Connection | link two concepts, esp. cross-document | right after Connection Discovery confirms one | high (time-sensitive) | opportunistic | 2 | both concepts `understood+`, edge exists |
| Challenge | push transfer ability | mastery high, fatigue low | medium | 0–1 | 2 | `knowledge_state ≥ connected`, low cognitive_load |
| Analogy | build intuition for a stuck concept | low `mental_model_maturity` despite attempts | medium | 0–1 | 2 | `knowledge_state ∈ {recognized, recallable}` |
| Reminder | forgetting risk on a once-strong concept | retrievability just crossed the decay threshold | high (urgent) | as needed | 3 | was `mastered+`, now decaying |
| Visualization prompt | reinforce geometric intuition | repeated analogy misses | low | 0–1/week | 1 | V2 — needs `visualization` node type |
| Curiosity | intrinsic motivation | idle/evening | low | 1 | 2 | `knowledge_state ≥ understood`, from §6 |
| Reflection | consolidate a session | session end | low | 1 | 1 | a study session just ended |
| Real-world application | motivation via relevance | anytime | low-medium | 0–1 | 2 | concept has an `application` edge |
| Research insight | — | — | — | — | — | V2 — needs `research_topic` node type |

"Never like a reminder app" is enforced structurally, not by tone alone: every payload is required to name the specific concept and reference the specific reason (Phase 10) — a generic "5 cards due" payload simply isn't representable in this schema.

---

## Phase 8 — Long-Term Memory

Not new infrastructure — **discipline plus two small additions** on top of what already exists (`review_logs` is never deleted; `misconceptions.resolved_at`; `content_items.content_type`):

- *"What's easy"* / *"what needed multiple explanations"* — answerable today via `review_logs` aggregation; `explanation_attempts` (Phase 1) makes the second one O(1) to query instead of a full log scan.
- *"Which analogies worked"* — join `review_logs` → `content_items` → outcome; answerable with SQL, no LLM.
- *"Which misconceptions persist"* — `misconceptions` rows with `resolved_at` still null after N days/re-occurrences.
- *"Which explanation style works best"* — exactly `preferred_learning_style` (Phase 1); Long-Term Memory is the persistence/aggregation layer, Phase 1's field is the current snapshot.
- *"How learning changed over months"* — the one genuinely new piece: a `learning_snapshots` table (`user_id`, `taken_at`, `mastery_avg`, `concepts_mastered_count`, ...), written by the existing weekly-digest batch job (Step1 §3.6) — enables trend queries without re-scanning the full event log.

The point that matters architecturally: these signals must be **fed back as context** into the Content Generation Agent's prompts (e.g. "this student has needed 3 explanation styles for X before") — logged-but-unused history isn't long-term memory, it's just a log.

---

## Phase 9 — Personal Curriculum

A curriculum is a **named, persisted sequence** (`curriculum_plans`, `curriculum_items`: concept, target `knowledge_state`, target date) — not a new content type.

**Generation, split by what actually needs semantic judgment vs. what's graph algorithm:**
1. LLM interprets an unstructured goal ("prepare me for my ML interview in 3 weeks") → a target concept set. *One* semantic call per plan, not repeated.
2. Deterministic backward traversal from the target set via `prerequisite` edges → full dependency chain.
3. Filter out already-`mastered` concepts.
4. Topological sort the remainder.
5. Allocate across the days until the target date — evenly by default, tightened or loosened by `learning_velocity` (Phase 1).

Exam prep, interview prep, and research prep are the **same algorithm** with a different goal-interpretation prompt and target-set heuristic — not separate subsystems. A semester plan is the same pipeline seeded from an uploaded syllabus instead of free text.

The orchestrator (§3) treats an imminent `curriculum_item` as an additional high-weight candidate source.

---

## Phase 10 — Explainability

Because the scoring function (§4) is an explicit, named weighted sum — not a black box — explainability is **free by construction**: it's serialization, not new inference.

- **Tier 1 (always on, no LLM):** the winning candidate's score breakdown is stored as a structured `reason` trace (new `notifications_queue.reason` JSON column) at decision time — e.g. `{"top_factor": "connection_potential", "concept": "Logistic Regression", "related_concept": "Poisson", "relation": "generalizes", "knowledge_state": "mastered"}`. This is the literal decision trace, not a rationalization after the fact.
- **Tier 2 ("why am I seeing this?" tap):** the trace is rendered to prose via **plain string templating keyed by `top_factor`** first — most combinations read fine templated, since the trace already carries all the semantic content. An LLM paraphrase is reserved only for combinations where the template reads awkwardly, never the default path — matching "avoid prompt engineering as the primary source of intelligence."

This is the direct payoff of Phase 3's design choice: rejecting a black-box "AI decides" orchestrator is what makes explainability nearly free instead of requiring a whole separate reasoning pass.

---

## Phase 11 — Implementation Plan

**Status update (post FINAL_STEP_PRODUCT_EXPERIENCE.md):** M3's actual scope became the
Connection Discovery Engine per `STEP4_MILESTONE3_CONNECTION_DISCOVERY_ENGINE.md`, which
superseded this table's original "Learning Orchestrator + Notification wiring" plan for M3 — the
orchestrator itself shipped as part of M2's implementation instead. Notification wiring (M3's
original scope) and explainability (M4) both ended up shipping under FINAL_STEP's Parts 4/5/10,
once a Teacher Agent capable of generating real content existed to wire them to. Kept here
un-rewritten (rather than silently edited) so the history of how the plan actually diverged from
its first draft stays visible — a Part 10 review principle: fix inconsistency by *annotating*
what changed and why, not by quietly rewriting the record.

| # | Milestone | Inputs | Outputs | Tests | Acceptance | Complexity | Depends on | Status |
|---|---|---|---|---|---|---|---|---|
| **M1** | Student Model + Knowledge State (§1–2) | a review response event | updated `review_state` (FSRS + composites + `knowledge_state`), `review_logs` row, `POST /reviews` | simulate a response sequence; assert FSRS evolution, state transitions incl. decay→forgotten and recovery | scripted N-review sequence produces exact expected `knowledge_state`/`mastery` trajectory | medium | Step1/3 schema only | **Done** |
| M2 | Educational Scoring Function + candidate generation + Learning Orchestrator (§3–4) | student model state, due reviews, knowledge_gaps | ranked scored candidates, `GET /learning/next` | per-component unit tests + hand-computed combined ranking | deterministic ranking matches by hand for a fixed fixture | medium | M1 | **Done** (absorbed the orchestrator from the original M3 slot) |
| M3 | Connection Discovery Engine (§5), per its own dedicated spec doc | full graph + cached embeddings | new cross-document `sibling`-style `connection_opportunities` rows | fixture 2-doc graph at known similarity → correct candidates → (fake LLM) correct edge | reproduces the PCA/eigenvectors example on fixture data | medium | M1 | **Done** |
| M4 | Explainability + Notification wiring (§7, §10) | winning candidate + score breakdown | `notifications_queue.reason`, `POST /notifications/generate`, `/interact` | end-to-end with LLM mocked, incl. a regression test for a real "wrong factor picked" bug found in Part 10 review | correct single candidate selected, right content_type queued, correct dominant factor named | medium-high | M2 | **Done** (via FINAL_STEP Parts 4/5, not this doc's original M3/M4 split) |
| M6 | Curiosity Engine V1 (§6) | concepts in `understood+` | curiosity/historical_note `content_items` w/ `surprise_score` | only eligible concepts get content; rate-limit respected | 1/week/concept cap holds | low-medium | M1, existing Content Generation Agent | Not started |
| M7 | Long-Term Memory persistence (§8) | ongoing `review_logs` | `explanation_attempts` (already in M1), `learning_snapshots` table + weekly job | simulate multi-week activity → assert snapshot trend | snapshot values match hand-computed aggregates | low | M1 | Not started |
| M8 | Personal Curriculum (§9) | free-text goal or syllabus doc | `curriculum_plans`/`curriculum_items`, new orchestrator candidates | fixture graph + goal → assert topo order + pacing | matches a hand-traced dependency chain | medium-high | M1, M2 | Not started |

Per the source doc's implementation rule: **only M1 is built now**, fully tested, leaving the system in a working state before M2 begins.
