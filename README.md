# Stale Task Closure Notice Generator

A self-contained, deterministic Python reducer that classifies accepted network tasks into closure categories and emits reviewer-ready handoff notices as a single JSON object.

No external dependencies.

## Usage

```bash
python3 stale_task_closure_reducer.py
```

Outputs deterministic JSON to stdout.

## How It Works

The reducer applies a fixed precedence chain to each task:

| Priority | Decision | Trigger |
|----------|----------|---------|
| 1 | `unknown-owner-escalation` | Owner cannot be identified |
| 2 | `authorization-freeze` | Owner has lost authorization |
| 3 | `scope-reclaim` | Owner is overloaded and task is stale |
| 4 | `progress-proof-request` | Task is stale but has partial progress |
| 5 | `owner-nudge` | Task is stale with no progress |
| 6 | `keep-active` | Task is healthy |

Each classified task produces a notice record containing task ID, anonymized owner, decision, reason code, recommended reviewer action, and priority rank. Notices are sorted into a prioritized queue for reviewers to work through top-to-bottom.

## Output Fields

| Field | Description |
|-------|-------------|
| `total_task_cases` | Total tasks processed |
| `closure_decision_counts` | Count per decision category |
| `stale_notice_count` | Tasks requiring reviewer action |
| `reclaim_packet_count` | Scope reclaims |
| `unknown_owner_count` | Unknown-owner escalations |
| `auth_freeze_count` | Authorization freezes |
| `owner_nudge_count` | Owner nudges |
| `prioritized_closure_notice_queue` | Sorted list of all notice records |

## Validation

The reducer includes a built-in validation gate that verifies output completeness before emitting JSON. It checks for required fields, minimum task and owner counts, and full scenario coverage. If any invariant fails, it prints errors to stderr and exits with code 1.

## Configuration

Thresholds are defined as constants at the top of the file:

- `STALE_AGE_DAYS` — age in days beyond which a task is considered stale (default: 14)
- `OVERLOAD_THRESHOLD` — active task count beyond which an owner is considered overloaded (default: 3)

## Fixtures

Embedded sanitized fixtures provide 14 task cases across 7 anonymized owners, covering all six decision categories. All owner identifiers are pseudonyms — no real task data or personal information is included.
