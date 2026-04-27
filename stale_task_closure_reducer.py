#!/usr/bin/env python3
"""
Stale Task Closure Notice Generator
=====================================
Deterministic reducer that classifies accepted network tasks into closure
categories and emits reviewer-ready handoff notices as a single JSON object.

No external dependencies. Run directly: python3 stale_task_closure_reducer.py
"""

import json
import sys

# ---------------------------------------------------------------------------
# Thresholds
# ---------------------------------------------------------------------------
STALE_AGE_DAYS = 14
OVERLOAD_THRESHOLD = 3

# ---------------------------------------------------------------------------
# Decision constants (ordered by precedence)
# ---------------------------------------------------------------------------
DECISION_UNKNOWN_ESCALATION = "unknown-owner-escalation"
DECISION_AUTH_FREEZE = "authorization-freeze"
DECISION_SCOPE_RECLAIM = "scope-reclaim"
DECISION_PROGRESS_PROOF = "progress-proof-request"
DECISION_OWNER_NUDGE = "owner-nudge"
DECISION_KEEP_ACTIVE = "keep-active"

PRIORITY_RANK = {
    DECISION_UNKNOWN_ESCALATION: 1,
    DECISION_AUTH_FREEZE: 2,
    DECISION_SCOPE_RECLAIM: 3,
    DECISION_PROGRESS_PROOF: 4,
    DECISION_OWNER_NUDGE: 5,
    DECISION_KEEP_ACTIVE: 6,
}

REASON_CODES = {
    DECISION_UNKNOWN_ESCALATION: "UNKNOWN_OWNER",
    DECISION_AUTH_FREEZE: "AUTH_DENIED",
    DECISION_SCOPE_RECLAIM: "OVERLOADED_STALE",
    DECISION_PROGRESS_PROOF: "PARTIAL_PROGRESS_STALE",
    DECISION_OWNER_NUDGE: "STALE_NO_PROGRESS",
    DECISION_KEEP_ACTIVE: "HEALTHY_ACTIVE",
}

REVIEWER_ACTIONS = {
    DECISION_UNKNOWN_ESCALATION: "Reassign task or escalate to governance",
    DECISION_AUTH_FREEZE: "Suspend task until owner authorization is restored",
    DECISION_SCOPE_RECLAIM: "Reclaim scope; reassign or reduce to core deliverables",
    DECISION_PROGRESS_PROOF: "Request progress update from owner within 5 business days",
    DECISION_OWNER_NUDGE: "Notify owner; close if no response within 10 business days",
    DECISION_KEEP_ACTIVE: "No action required; continue monitoring",
}

# ---------------------------------------------------------------------------
# Embedded sanitized fixtures — 14 task cases across 7 anonymized owners
# ---------------------------------------------------------------------------
TASK_FIXTURES = [
    {
        "task_id": "TKN-001",
        "owner": "owner-a",
        "age_days": 3,
        "owner_known": True,
        "owner_authorized": True,
        "owner_active_load": 1,
        "mission_criticality": "high",
        "partial_progress": False,
        "status": "in-progress",
    },
    {
        "task_id": "TKN-002",
        "owner": "owner-b",
        "age_days": 30,
        "owner_known": True,
        "owner_authorized": True,
        "owner_active_load": 1,
        "mission_criticality": "medium",
        "partial_progress": False,
        "status": "blocked",
    },
    {
        "task_id": "TKN-003",
        "owner": "owner-b",
        "age_days": 21,
        "owner_known": True,
        "owner_authorized": True,
        "owner_active_load": 1,
        "mission_criticality": "low",
        "partial_progress": False,
        "status": "idle",
    },
    {
        "task_id": "TKN-004",
        "owner": "owner-c",
        "age_days": 18,
        "owner_known": True,
        "owner_authorized": True,
        "owner_active_load": 2,
        "mission_criticality": "high",
        "partial_progress": True,
        "status": "in-progress",
    },
    {
        "task_id": "TKN-005",
        "owner": "owner-c",
        "age_days": 25,
        "owner_known": True,
        "owner_authorized": True,
        "owner_active_load": 2,
        "mission_criticality": "medium",
        "partial_progress": True,
        "status": "in-progress",
    },
    {
        "task_id": "TKN-006",
        "owner": "owner-d",
        "age_days": 40,
        "owner_known": True,
        "owner_authorized": True,
        "owner_active_load": 5,
        "mission_criticality": "high",
        "partial_progress": False,
        "status": "blocked",
    },
    {
        "task_id": "TKN-007",
        "owner": "owner-d",
        "age_days": 22,
        "owner_known": True,
        "owner_authorized": True,
        "owner_active_load": 5,
        "mission_criticality": "medium",
        "partial_progress": False,
        "status": "idle",
    },
    {
        "task_id": "TKN-008",
        "owner": "owner-d",
        "age_days": 60,
        "owner_known": True,
        "owner_authorized": True,
        "owner_active_load": 5,
        "mission_criticality": "low",
        "partial_progress": True,
        "status": "in-progress",
    },
    {
        "task_id": "TKN-009",
        "owner": "owner-e",
        "age_days": 20,
        "owner_known": True,
        "owner_authorized": False,
        "owner_active_load": 2,
        "mission_criticality": "high",
        "partial_progress": False,
        "status": "blocked",
    },
    {
        "task_id": "TKN-010",
        "owner": "owner-e",
        "age_days": 35,
        "owner_known": True,
        "owner_authorized": False,
        "owner_active_load": 2,
        "mission_criticality": "medium",
        "partial_progress": True,
        "status": "in-progress",
    },
    {
        "task_id": "TKN-011",
        "owner": "owner-f",
        "age_days": 45,
        "owner_known": False,
        "owner_authorized": False,
        "owner_active_load": 0,
        "mission_criticality": "medium",
        "partial_progress": False,
        "status": "orphaned",
    },
    {
        "task_id": "TKN-012",
        "owner": "owner-f",
        "age_days": 50,
        "owner_known": False,
        "owner_authorized": False,
        "owner_active_load": 0,
        "mission_criticality": "low",
        "partial_progress": False,
        "status": "orphaned",
    },
    {
        "task_id": "TKN-013",
        "owner": "owner-g",
        "age_days": 5,
        "owner_known": True,
        "owner_authorized": True,
        "owner_active_load": 1,
        "mission_criticality": "medium",
        "partial_progress": False,
        "status": "in-progress",
    },
    {
        "task_id": "TKN-014",
        "owner": "owner-g",
        "age_days": 10,
        "owner_known": True,
        "owner_authorized": True,
        "owner_active_load": 2,
        "mission_criticality": "high",
        "partial_progress": True,
        "status": "in-progress",
    },
]


# ---------------------------------------------------------------------------
# Classification — deterministic precedence chain
# ---------------------------------------------------------------------------
def classify(task: dict) -> str:
    is_stale = task["age_days"] >= STALE_AGE_DAYS
    is_overloaded = task["owner_active_load"] > OVERLOAD_THRESHOLD

    if not task["owner_known"]:
        return DECISION_UNKNOWN_ESCALATION
    if not task["owner_authorized"]:
        return DECISION_AUTH_FREEZE
    if is_overloaded and is_stale:
        return DECISION_SCOPE_RECLAIM
    if task["partial_progress"] and is_stale:
        return DECISION_PROGRESS_PROOF
    if is_stale and not task["partial_progress"]:
        return DECISION_OWNER_NUDGE
    return DECISION_KEEP_ACTIVE


# ---------------------------------------------------------------------------
# Notice record builder
# ---------------------------------------------------------------------------
def build_notice(task: dict, decision: str) -> dict:
    return {
        "task_id": task["task_id"],
        "anonymized_owner": task["owner"],
        "decision": decision,
        "reason_code": REASON_CODES[decision],
        "recommended_reviewer_action": REVIEWER_ACTIONS[decision],
        "priority_rank": PRIORITY_RANK[decision],
    }


# ---------------------------------------------------------------------------
# Reducer
# ---------------------------------------------------------------------------
def reduce(fixtures: list[dict]) -> dict:
    notices = []
    decision_counts = {
        DECISION_UNKNOWN_ESCALATION: 0,
        DECISION_AUTH_FREEZE: 0,
        DECISION_SCOPE_RECLAIM: 0,
        DECISION_PROGRESS_PROOF: 0,
        DECISION_OWNER_NUDGE: 0,
        DECISION_KEEP_ACTIVE: 0,
    }

    for task in fixtures:
        decision = classify(task)
        decision_counts[decision] += 1
        notices.append(build_notice(task, decision))

    prioritized_queue = sorted(notices, key=lambda n: (n["priority_rank"], n["task_id"]))

    return {
        "total_task_cases": len(fixtures),
        "closure_decision_counts": decision_counts,
        "stale_notice_count": sum(
            1 for n in notices if n["decision"] != DECISION_KEEP_ACTIVE
        ),
        "reclaim_packet_count": decision_counts[DECISION_SCOPE_RECLAIM],
        "unknown_owner_count": decision_counts[DECISION_UNKNOWN_ESCALATION],
        "auth_freeze_count": decision_counts[DECISION_AUTH_FREEZE],
        "owner_nudge_count": decision_counts[DECISION_OWNER_NUDGE],
        "prioritized_closure_notice_queue": prioritized_queue,
    }


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------
REQUIRED_TOP_LEVEL_FIELDS = {
    "total_task_cases",
    "closure_decision_counts",
    "stale_notice_count",
    "reclaim_packet_count",
    "unknown_owner_count",
    "auth_freeze_count",
    "owner_nudge_count",
    "prioritized_closure_notice_queue",
}

REQUIRED_SCENARIOS = {
    DECISION_KEEP_ACTIVE,
    DECISION_OWNER_NUDGE,
    DECISION_PROGRESS_PROOF,
    DECISION_SCOPE_RECLAIM,
    DECISION_AUTH_FREEZE,
    DECISION_UNKNOWN_ESCALATION,
}

MIN_TASKS = 12
MIN_OWNERS = 6


def validate(fixtures: list[dict], output: dict) -> None:
    errors = []

    missing_fields = REQUIRED_TOP_LEVEL_FIELDS - set(output.keys())
    if missing_fields:
        errors.append(f"Missing top-level fields: {sorted(missing_fields)}")

    if output["total_task_cases"] < MIN_TASKS:
        errors.append(
            f"Insufficient task cases: {output['total_task_cases']} < {MIN_TASKS}"
        )

    unique_owners = {t["owner"] for t in fixtures}
    if len(unique_owners) < MIN_OWNERS:
        errors.append(
            f"Insufficient owner coverage: {len(unique_owners)} < {MIN_OWNERS}"
        )

    decisions_seen = {n["decision"] for n in output["prioritized_closure_notice_queue"]}
    missing_scenarios = REQUIRED_SCENARIOS - decisions_seen
    if missing_scenarios:
        errors.append(f"Missing required scenarios: {sorted(missing_scenarios)}")

    if errors:
        for e in errors:
            print(f"VALIDATION ERROR: {e}", file=sys.stderr)
        sys.exit(1)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    output = reduce(TASK_FIXTURES)
    validate(TASK_FIXTURES, output)
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
