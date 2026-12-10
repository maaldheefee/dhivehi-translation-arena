---
id: TASK-7
title: Show legacy ELO alongside Glicko-2 on the leaderboard
status: Done
assignee:
  - '@dev'
created_date: '2026-12-10T15:06:00Z'
updated_date: '2026-12-10T15:11:00Z'
labels:
  - ready-for-agent
dependencies: []
references:
  - docs/elo-improvement-plan.md
  - app/services/stats_service.py
priority: medium
type: enhancement
ordinal: 6000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
docs/elo-improvement-plan.md (Phase 4 dashboard metrics) still lists 'Show legacy ELO alongside Glicko-2 for comparison'. The ModelELO.elo_rating column now holds the Glicko-2 rating, while legacy_elo_rating keeps the frozen pre-Glicko ELO that init_db.py backfilled at migration (and that rebuild_ratings_from_comparisons() seeds from). The stats leaderboard shows only the live Glicko rating, so rating drift since the migration is invisible. Surface the preserved baseline next to the live rating, and hide it for models that never had one.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 calculate_model_scores() exposes legacy_elo_rating per model: the ModelELO.legacy_elo_rating value when present, otherwise None (also None when the model has no ModelELO row)
- [x] #2 calculate_model_scores() exposes legacy_elo_delta = elo_rating - legacy_elo_rating when a baseline exists, otherwise None; the value is never produced for a None baseline
- [x] #3 templates/stats.html renders the legacy value and delta under the Glicko badge only when legacy_elo_rating is not None, using en and dv i18n labels whose tooltip states the value is the frozen pre-Glicko baseline
- [x] #4 Tests cover a model with a baseline, a model with a NULL baseline, and a model with no ModelELO row, plus the stats template contract; uv run pytest passes
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Expose the preserved pre-Glicko baseline from calculate_model_scores(): legacy_elo_rating plus the drift against the live Glicko rating, None when the model has no baseline.
2. Render the baseline under the Glicko badge in templates/stats.html only when it exists, with en and dv labels and a tooltip that names it as the frozen pre-Glicko value.
3. Add the .legacy-elo style next to the existing .rd-badge rule.
4. Cover the populated/NULL/no-record cases plus the template and i18n contract in a new tests/test_stats_legacy_elo.py.
5. Tick the Phase 4 checklist item in docs/elo-improvement-plan.md and add a CHANGELOG entry.
6. Run uv run pytest and uv run ruff check/format on the changed files.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
calculate_model_scores() now reads legacy_elo_rating from the ModelELO row and derives legacy_elo_delta = elo_rating - legacy_elo_rating. Both are None when the model has no rating record or the row has no preserved baseline, so models added after the migration never render a stale number.

templates/stats.html prints the baseline under the Glicko badge only when legacy_elo_rating is not none, as 'Legacy ELO: 1512 (+88)' with a tooltip naming it the frozen pre-Glicko value. Labels added to both en and dv dictionaries; .legacy-elo style sits next to the existing .rd-badge rule.

Verification:
- uv run pytest -q -> 111 passed, 2 warnings (106 baseline + 5 new in tests/test_stats_legacy_elo.py).
- uv run ruff check / ruff format --check on the changed Python files -> All checks passed; files already formatted.
- End-to-end render: created the app against a scratch SQLite DB, seeded one model with legacy 1512.0 and Glicko 1600.0 plus one model with no baseline, logged in, GET /stats/ -> 200 and exactly 1 legacy-elo line: 'ކުރީގެ އީލޯ: 1512 (+88)'. The NULL-baseline model rendered no line.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The /stats leaderboard now shows each model's legacy pre-Glicko ELO baseline and its drift from the live Glicko-2 rating. Values come from ModelELO.legacy_elo_rating; models without a preserved baseline (no rating row, or a NULL baseline) hide the line instead of showing a default.

Verified: uv run pytest -q -> 111 passed (106 baseline + 5 new); ruff check/format clean on the changed files; seeded /stats/ render returned 200 with one legacy-elo line for the model that has a baseline and none for the model that does not.

Risk: read-only display change, no schema or data migration. The baseline is frozen at migration time, so the drift grows with the model's Glicko movement and does not represent a live standard-ELO rating.
<!-- SECTION:FINAL_SUMMARY:END -->
