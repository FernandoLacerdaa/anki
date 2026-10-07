"""Engagement: signals about the student's study *habit*, kept apart from what they know.

Deliberately outside `app/pipeline/`. Everything in the pipeline decides or generates teaching, and is
scoped to one Study Space. A streak is neither: it is account-wide (did you study today, anywhere?)
and it must never influence what gets taught — a long streak is not evidence of understanding, and
letting it nudge the orchestrator would teach to the habit instead of the subject. NEW_STRUCTURE.MD
§8 allows genuinely global signals if they are justified and kept separate; this package is how
they stay separate.
"""
