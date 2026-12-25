"""Describe a fixed Claude/GPT sample without inferring population accuracy.

This reporter only reads recorded judgments. It does not invoke a model, apply an
annotation or modify the source customer population.
"""

from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Mapping
import csv
from datetime import UTC, datetime
import json
from pathlib import Path

from .dual_review import reconcile_assessments

PROVIDERS = ("claude", "gpt")
FAILURE_KINDS = {
    "quota_or_rate_limit": "Quota or rate limit",
    "capacity": "Insufficient model capacity",
    "timeout": "Timeout",
    "rejected_output": "Output failed validation",
    "other": "Other",
}
STRATA = {
    "unknown_use": "Unknown building use",
    "missing_units": "Missing unit count",
    "large_units": "High unit count",
    "large_nsi_units": "Stress test for high NSI unit counts",
    "extreme_units": "Extreme unit count",
    "sentinel": "Designated challenge case",
    "co_op_city": "Co-op City challenge case",
}


def _json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


def _write_csv(path, rows, columns=None):
    if columns is None:
        columns = list(dict.fromkeys(key for row in rows for key in row))
    with Path(path).open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _latest_results(results, identities):
    latest, ignored = {}, 0
    for result in results:
        key = (result.get("case_id"), result.get("provider"))
        if key[0] not in identities or key[1] not in PROVIDERS:
            ignored += 1
            continue
        latest[key] = result
    return latest, ignored


def _rejected_proposal(result):
    """Expose a failed provider's proposal for inspection, never for adoption."""
    error_type = result.get("error_type")
    path = result.get("record_path")
    if not path:
        return None, error_type
    try:
        receipt = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None, error_type
    if not isinstance(receipt, Mapping):
        return None, error_type
    error_type = receipt.get("error_type", error_type)
    cli_result = receipt.get("cli_result", {})
    if isinstance(cli_result, Mapping) and isinstance(cli_result.get("structured_output"), Mapping):
        return cli_result["structured_output"], error_type
    for event in reversed(receipt.get("events", [])):
        item = event.get("item", {})
        if item.get("type") != "agent_message":
            continue
        try:
            output = json.loads(item.get("text", ""))
        except (TypeError, ValueError):
            continue
        if isinstance(output, Mapping):
            return output, error_type
    return None, error_type


def _failure_kind(error, error_type=None):
    message = str(error or "").lower().replace("_", " ").replace("-", " ")
    compact = message.replace(" ", "")
    if any(
        token in compact
        for token in ("outofextrausage", "hitlimit", "quota", "ratelimit", "usagelimit")
    ):
        return "quota_or_rate_limit"
    if "atcapacity" in compact:
        return "capacity"
    if (
        "timedout" in compact
        or "timeoutexpired" in str(error_type or "").lower()
        or "timeout" in compact
    ):
        return "timeout"
    validation = (
        "unit estimate",
        "unit interval",
        "model imputed",
        "uncertainty range",
        "units low",
        "units high",
        "web extracted",
        "web evidence",
        "building scope",
        "structured",
        "annotation",
        "entity id",
        "supporting evidence",
        "required fields",
        "json",
        "invalid",
        "public web",
    )
    if any(token in message for token in validation):
        return "rejected_output"
    return "other"


def _case_row(case, latest):
    judgments, provider_rows = {}, {}
    row = {
        "case_id": case["case_id"],
        "city": case["city"],
        "stratum": case["stratum"],
        "selection_kind": case.get("selection_kind", "not_recorded"),
        "task": case["task"],
        "entity_id": case["entity_id"],
        "longitude": case.get("longitude"),
        "latitude": case.get("latitude"),
        "units_raw_nsi": next(
            (
                case.get(key)
                for key in ("units_raw_nsi", "raw_resunits", "raw_units_max")
                if case.get(key) is not None
            ),
            None,
        ),
        "raw_units_max": case.get("raw_units_max"),
        "baseline_units": case.get("baseline_units"),
        "baseline_residential_use": case.get("baseline_residential_use"),
        "nsi_count": case.get("nsi_count"),
        "nsi_fd_ids_json": _json(case.get("nsi_fd_ids", [])),
        "area_m2": case.get("area_m2"),
        "case_json": _json(case),
    }
    for name in PROVIDERS:
        result = latest.get((case["case_id"], name))
        reply = result.get("reply", {}) if result else {}
        output = reply.get("output", {})
        status = result.get("status", "failed") if result else "missing"
        if status == "success" and isinstance(output, Mapping):
            if output.get("entity_id") == case["entity_id"]:
                judgments[name] = output
            else:
                status = "invalid_entity"
        elif status == "success":
            status = "invalid_output"
        rejected, failed_error_type = (
            _rejected_proposal(result) if status == "failed" else (None, None)
        )
        provider_rows[name] = (status, output if isinstance(output, Mapping) else {}, reply)
        details = {
            "status": status,
            "model": reply.get("model", result.get("model") if result else None),
            "use": output.get("ai_inferred_use") if isinstance(output, Mapping) else None,
            "units": output.get("units") if isinstance(output, Mapping) else None,
            "units_low": output.get("units_low") if isinstance(output, Mapping) else None,
            "units_high": output.get("units_high") if isinstance(output, Mapping) else None,
            "recommended_units": output.get("recommended_units")
            if isinstance(output, Mapping)
            else None,
            "units_scope": output.get("units_scope") if isinstance(output, Mapping) else None,
            "units_method": output.get("units_method") if isinstance(output, Mapping) else None,
            "review_required": output.get("review_required")
            if isinstance(output, Mapping)
            else None,
            "reason": output.get("reason") if isinstance(output, Mapping) else None,
            "issues_json": _json(output.get("issues", [])) if isinstance(output, Mapping) else "[]",
            "evidence_json": _json(output.get("evidence", []))
            if isinstance(output, Mapping)
            else "[]",
            "output_json": _json(output),
            "request_id": reply.get("request_id"),
            "request_path": reply.get("record_path", result.get("record_path") if result else None),
            "error": result.get("error") if result else None,
            "failed_raw_output_json": _json(rejected) if rejected is not None else None,
            "failed_error_type": failed_error_type,
            "failure_kind": _failure_kind(result.get("error"), failed_error_type)
            if status == "failed"
            else None,
        }
        row.update({name + "_" + key: value for key, value in details.items()})
    reconciliation = reconcile_assessments(case["task"], judgments)
    incomplete = set(reconciliation.get("incomplete_providers", []))
    for name in incomplete:
        if row[name + "_status"] == "success":
            row[name + "_status"] = "invalid_output"
    assessment = reconciliation.get("assessment") or {}
    row.update(
        paired_completed=reconciliation["status"] != "incomplete",
        reconciliation_status=reconciliation["status"],
        disagreement=reconciliation["status"] == "disagreement",
        needs_human_review=bool(reconciliation["needs_human_review"]),
        unresolved=reconciliation["status"] == "unresolved",
        assessment_json=_json(assessment),
        missing_provider_count=sum(row[name + "_status"] == "missing" for name in PROVIDERS),
        failed_provider_count=sum(row[name + "_status"] == "failed" for name in PROVIDERS),
        invalid_provider_count=sum(
            str(row[name + "_status"]).startswith("invalid") for name in PROVIDERS
        ),
        any_provider_review_flag=any(
            output.get("review_required") is True for _, output, _ in provider_rows.values()
        ),
        relative_count_difference=None,
        interval_overlap=None,
        review_decision_disagreement=None,
    )
    if case["task"] == "unit_review" and row["paired_completed"]:
        row["review_decision_disagreement"] = (
            row["claude_review_required"] != row["gpt_review_required"]
        )
    if case["task"] == "unit_impute" and row["paired_completed"]:
        counts = [row[name + "_units"] for name in PROVIDERS]
        if all(value is not None for value in counts):
            row["relative_count_difference"] = 2 * abs(counts[0] - counts[1]) / sum(counts)
        bounds = [
            row[name + bound] for name in PROVIDERS for bound in ("_units_low", "_units_high")
        ]
        if all(value is not None for value in bounds):
            row["interval_overlap"] = max(bounds[0], bounds[2]) <= min(bounds[1], bounds[3])
    return row, {"case_id": case["case_id"], **reconciliation}


def _aggregate(rows, dimensions=()):
    groups = {}
    for row in rows:
        key = tuple(row[name] for name in dimensions)
        groups.setdefault(key, []).append(row)
    if not dimensions and not rows:
        groups[()] = []
    aggregates = []
    for key, group in groups.items():
        paired = sum(row["paired_completed"] for row in group)
        disagreement = sum(row["disagreement"] for row in group)
        human = [row for row in group if row["needs_human_review"]]
        unit_review_paired = sum(
            row["task"] == "unit_review" and row["paired_completed"] for row in group
        )
        decision_disagreements = sum(row["review_decision_disagreement"] is True for row in group)
        item = dict(zip(dimensions, key))
        item.update(
            sample_cases=len(group),
            sample_locations=len({(row["city"], row["entity_id"]) for row in group}),
            paired_completed=paired,
            incomplete=len(group) - paired,
            agreed=sum(row["reconciliation_status"] == "agreed" for row in group),
            disagreement_count=disagreement,
            disagreement_rate=disagreement / paired if paired else None,
            human_review_count=len(human),
            human_review_locations=len({(row["city"], row["entity_id"]) for row in human}),
            human_review_rate=sum(row["needs_human_review"] for row in group) / paired
            if paired
            else None,
            unresolved_count=sum(row["unresolved"] for row in group),
            provider_failure_cases=sum(row["failed_provider_count"] > 0 for row in group),
            missing_provider_cases=sum(row["missing_provider_count"] > 0 for row in group),
            invalid_output_cases=sum(row["invalid_provider_count"] > 0 for row in group),
            unit_review_paired=unit_review_paired,
            review_decision_disagreement_count=decision_disagreements,
            review_decision_disagreement_rate=decision_disagreements / unit_review_paired
            if unit_review_paired
            else None,
        )
        for provider in PROVIDERS:
            for field in ("use", "units_scope", "units_method"):
                counts = Counter(
                    str(row[provider + "_" + field])
                    for row in group
                    if row[provider + "_status"] == "success"
                    and row[provider + "_" + field] is not None
                )
                item[provider + "_" + field + "_counts_json"] = _json(dict(counts))
            item[provider + "_review_flags"] = sum(
                row[provider + "_review_required"] is True for row in group
            )
        aggregates.append(item)
    return aggregates


def _attempt_history(cases, results, rows):
    lookup = {case["case_id"]: case for case in cases}
    final = {row["case_id"]: row for row in rows}
    failures, failed_by_provider, failed_by_kind, attempts = [], Counter(), Counter(), Counter()
    for index, result in enumerate(results, start=1):
        identity, provider = result.get("case_id"), result.get("provider")
        if identity not in lookup or provider not in PROVIDERS:
            continue
        attempts[identity, provider] += 1
        if result.get("status") != "failed":
            continue
        case, current = lookup[identity], final[identity]
        rejected, error_type = _rejected_proposal(result)
        failure_kind = _failure_kind(result.get("error"), error_type)
        failed_by_provider[provider] += 1
        failed_by_kind[failure_kind] += 1
        failures.append(
            {
                "history_index": index,
                "provider_attempt_number": attempts[identity, provider],
                "case_id": identity,
                "city": case["city"],
                "stratum": case["stratum"],
                "task": case["task"],
                "entity_id": case["entity_id"],
                "provider": provider,
                "error": result.get("error"),
                "failed_error_type": error_type,
                "failure_kind": failure_kind,
                "failed_raw_output_json": _json(rejected) if rejected is not None else None,
                "record_path": result.get("record_path"),
                "completed_at_utc": result.get("completed_at_utc"),
                "final_provider_status": current[provider + "_status"],
                "final_paired_completed": current["paired_completed"],
                "result_json": _json(result),
            }
        )
    recovered = {row["case_id"] for row in failures if row["final_paired_completed"]}
    return {
        "failed_attempts_total": len(failures),
        "failed_attempts_by_provider": {name: failed_by_provider[name] for name in PROVIDERS},
        "failed_attempts_by_kind": {name: failed_by_kind[name] for name in FAILURE_KINDS},
        "recovered_failed_cases": len(recovered),
        "recovered_case_definition": "sample cases with a historical failed attempt and final valid paired results",
    }, failures


def _provider_aggregate(rows, dimensions=()):
    groups = {}
    for row in rows:
        groups.setdefault(tuple(row[key] for key in dimensions), []).append(row)
    summaries = []
    for key, group in groups.items():
        for name in PROVIDERS:
            valid = [row for row in group if row[name + "_status"] == "success"]
            item = {
                **dict(zip(dimensions, key)),
                "provider": name,
                "selected_cases": len(group),
                "valid_outputs": len(valid),
                "final_failed_outputs": sum(row[name + "_status"] == "failed" for row in group),
                "missing_outputs": sum(row[name + "_status"] == "missing" for row in group),
                "invalid_outputs": sum(
                    str(row[name + "_status"]).startswith("invalid") for row in group
                ),
            }
            for task in ("residential_use", "unit_impute", "unit_review"):
                item[task + "_selected"] = sum(row["task"] == task for row in group)
                item[task + "_valid"] = sum(row["task"] == task for row in valid)
            for use in ("residential", "nonresidential", "mixed", "unknown"):
                item["use_" + use] = sum(
                    row[name + "_use"] == use for row in valid if row["task"] == "residential_use"
                )
            reviews = [row for row in valid if row["task"] == "unit_review"]
            imputed = [row for row in valid if row["task"] == "unit_impute"]
            item["unit_review_flagged"] = sum(
                row[name + "_review_required"] is True for row in reviews
            )
            item["unit_review_not_flagged"] = sum(
                row[name + "_review_required"] is False for row in reviews
            )
            item["unit_impute_count_supplied"] = sum(
                row[name + "_units"] is not None for row in imputed
            )
            item["unit_impute_unresolved"] = sum(row[name + "_units"] is None for row in imputed)
            for method in ("web_extracted", "model_imputed", "unresolved"):
                item["unit_impute_method_" + method] = sum(
                    row[name + "_units_method"] == method for row in imputed
                )
            for task, subset in (("unit_review", reviews), ("unit_impute", imputed)):
                for scope in ("building", "complex", "unresolved"):
                    item[task + "_scope_" + scope] = sum(
                        row[name + "_units_scope"] == scope for row in subset
                    )
            for kind in FAILURE_KINDS:
                item["final_failed_" + kind] = sum(
                    row[name + "_failure_kind"] == kind for row in group
                )
            summaries.append(item)
    return summaries


def _percent(value):
    return "—" if value is None else f"{100 * value:.1f}%"


def _cell(value):
    return str(value if value is not None else "—").replace("|", "\\|").replace("\n", " ")


def _verdict(row, provider):
    status = row[provider + "_status"]
    if status != "success":
        if row[provider + "_failed_raw_output_json"]:
            rejected = json.loads(row[provider + "_failed_raw_output_json"])
            proposal = rejected.get("units", rejected.get("recommended_units"))
            if proposal is not None:
                proposal = f"original estimate of {proposal} units"
            else:
                proposal = "original classification of " + str(rejected.get("ai_inferred_use", "undetermined"))
            kinds = list(
                dict.fromkeys(
                    str(item.get("kind", "unlabeled"))
                    for item in rejected.get("evidence", [])
                    if isinstance(item, Mapping)
                )
            )
            return " · ".join(
                str(x)
                for x in [
                    "Invalid response",
                    proposal,
                    rejected.get("units_method"),
                    "evidence types " + ", ".join(kinds) if kinds else None,
                    str(row[provider + "_error"] or row[provider + "_failed_error_type"] or "")[
                        :100
                    ],
                ]
                if x
            )
        if status == "failed" and row[provider + "_error"]:
            return "Failed · " + str(row[provider + "_error"])[:100]
        return status
    if row["task"] == "residential_use":
        return row[provider + "_use"] or "unknown"
    if row["task"] == "unit_review":
        count = row[provider + "_recommended_units"]
        label = "Review required" if row[provider + "_review_required"] else "No review required"
        return f"{label} · recommended count {count if count is not None else 'unspecified'} · {row[provider + '_units_scope']}"
    return f"{row[provider + '_units'] if row[provider + '_units'] is not None else 'undetermined'} · {row[provider + '_units_scope']} · {row[provider + '_units_method']}"


def _markdown(summary, rows):
    total = summary["overall"]
    history = summary["attempt_history"]
    blocked = {
        name: sum(row[name + "_failure_kind"] == "quota_or_rate_limit" for row in rows)
        for name in PROVIDERS
    }
    partial = total["incomplete"] > 0
    operational_note = ". ".join(
        f"Cases blocked by quota or rate limits for `{name}` ({count})"
        for name, count in blocked.items()
        if count
    )
    partial_note = f"The fixed sample is incomplete ({summary['underlying_provider_status']}). "
    if operational_note:
        partial_note += operational_note + ". Quota limits alone tell us nothing about how difficult these buildings are to assess from the available sources. "
    partial_note += "These partial results do not support conclusions across all 11 cities."
    lines = [
        "# Claude and GPT sample review across 11 cities" + (" (partial results)" if partial else ""),
        "",
        "The user paused this review (stopped_by_user). This report uses existing assessments only. No further model calls will be made."
        if summary.get("execution_status") == "stopped_by_user"
        else "",
        "",
        partial_note if partial else "Both models returned valid results for the full fixed sample.",
        "",
        f"**Fixed sample** · Cases {total['sample_cases']} · Locations {total['sample_locations']} · "
        f"Valid pairs {total['paired_completed']} · "
        f"Disagreements {total['disagreement_count']} ({_percent(total['disagreement_rate'])}) · "
        f"Cases for human review {total['human_review_count']} · Locations for human review {total['human_review_locations']}",
        f"**Failed attempts** {history['failed_attempts_total']} "
        f"({history['failed_attempts_by_provider']['claude']} for Claude and "
        f"{history['failed_attempts_by_provider']['gpt']} for GPT). "
        f"Cases with valid results from both models after a retry totaled {history['recovered_failed_cases']}. "
        "The log retains failed attempts after successful retries.",
        "Failed attempts by category — "
        + ", ".join(
            f"{FAILURE_KINDS[kind]} ({count})"
            for kind, count in history["failed_attempts_by_kind"].items()
        )
        + ". Failed attempts can include formatting or service errors regardless of the underlying assessment.",
        "A rejected response may contain an initial estimate with invalid fields or evidence types. The report stores its JSON and error category separately "
        "and excludes it from valid assessments and reconciliation.",
        "",
        "The disagreement rate divides the number of disagreements by the number of cases with two valid responses. "
        "Execution failures, missing replies and invalid outputs are counted separately. Cases where neither model can decide remain unresolved. "
        "Even when the models agree, a case goes to human review if both request it. Review and disagreement counts can therefore differ.",
        "",
        "These figures describe a fixed, stratified sample that deliberately includes outliers and challenge cases. Pooled rates cannot estimate the population error rate, "
        "residential share or total review workload across the 11 cities. Model agreement does not establish a verified use or a true unit count.",
        "For imputed unit counts, `relative_count_difference` equals the absolute difference between the Claude and GPT estimates divided by their mean. "
        "`interval_overlap` indicates whether their closed intervals intersect. Missing values or intervals leave the corresponding measure blank. "
        "Both measures are descriptive and leave agreement and scope decisions unchanged.",
        "",
        "## Results by model",
        "",
        "The table counts each model's valid responses independently, even when the other model has yet to respond. "
        "R/N/M/U stand for residential, nonresidential, mixed and unknown use. Reported counts retain their source and building or complex scope and still require independent verification. "
        "Missing replies are excluded from unknown use.",
        "",
        "| Model | Selected | Valid responses | Use R/N/M/U | Imputed / undetermined | Unit review yes / no | Current failures |",
        "|---|---:|---:|---|---|---|---:|",
    ]
    for item in summary["by_provider"]:
        lines.append(
            "| "
            + " | ".join(
                _cell(value)
                for value in [
                    item["provider"],
                    item["selected_cases"],
                    item["valid_outputs"],
                    "/".join(
                        str(item["use_" + label])
                        for label in ("residential", "nonresidential", "mixed", "unknown")
                    ),
                    f"{item['unit_impute_count_supplied']}/{item['unit_impute_unresolved']}",
                    f"{item['unit_review_flagged']}/{item['unit_review_not_flagged']}",
                    item["final_failed_outputs"],
                ]
            )
            + " |"
        )
    lines.extend(
        [
            "",
            "See [city_provider_summary.csv](city_provider_summary.csv) for results by model and city "
            "and [stratum_provider_summary.csv](stratum_provider_summary.csv) for results by model and stratum. "
            "[provider_summary.csv](provider_summary.csv) also lists imputation methods, unit count scope and final failure reasons.",
            "",
            "## Results by city",
            "",
            "| City | Cases | Valid pairs | Disagreements | Disagreement rate | Human review | Unresolved | Incomplete |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for item in summary["by_city"]:
        lines.append(
            "| "
            + " | ".join(
                _cell(x)
                for x in [
                    item["city"],
                    item["sample_cases"],
                    item["paired_completed"],
                    item["disagreement_count"],
                    _percent(item["disagreement_rate"]),
                    item["human_review_count"],
                    item["unresolved_count"],
                    item["incomplete"],
                ]
            )
            + " |"
        )
    lines.extend(
        [
            "",
            "## Results by stratum",
            "",
            "| Stratum | Cases | Valid pairs | Disagreements | Disagreement rate | Human review | Unresolved | Incomplete |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for item in summary["by_stratum"]:
        lines.append(
            "| "
            + " | ".join(
                _cell(x)
                for x in [
                    STRATA.get(item["stratum"], item["stratum"]),
                    item["sample_cases"],
                    item["paired_completed"],
                    item["disagreement_count"],
                    _percent(item["disagreement_rate"]),
                    item["human_review_count"],
                    item["unresolved_count"],
                    item["incomplete"],
                ]
            )
            + " |"
        )
    lines.extend(
        [
            "",
            f"Valid pairs for unit count review totaled {total['unit_review_paired']}. "
            f"Disagreements on `review_required` totaled {total['review_decision_disagreement_count']} "
            f"(rate among valid `unit_review` pairs, {_percent(total['review_decision_disagreement_rate'])}). "
            "For high unit counts, strict disagreement also covers conflicting counts or scopes. If both models request review "
            "but one selects `complex` and the other `unresolved`, the case contributes 1 to strict disagreement and 0 to review decision disagreement.",
            "",
            "## Case assessments",
            "",
            "| Case | City | Stratum | Claude | GPT | Reconciliation | Human review |",
            "|---|---|---|---|---|---|---|",
        ]
    )
    for row in rows:
        lines.append(
            "| "
            + " | ".join(
                _cell(x)
                for x in [
                    row["case_id"],
                    row["city"],
                    STRATA.get(row["stratum"], row["stratum"]),
                    _verdict(row, "claude"),
                    _verdict(row, "gpt"),
                    row["reconciliation_status"],
                    "Yes" if row["needs_human_review"] else "No",
                ]
            )
            + " |"
        )
    lines.extend(
        [
            "",
            "[cases.csv](cases.csv) contains the reasoning, original unit counts, evidence, model names and request paths. "
            "[human_review.csv](human_review.csv) lists cases flagged for human review. "
            "[unresolved_cases.csv](unresolved_cases.csv) covers cases neither model resolved and cases missing a valid response. "
            "[city_stratum_summary.csv](city_stratum_summary.csv) breaks down each city by stratum. "
            "[failed_attempts.csv](failed_attempts.csv) preserves every failed attempt and the path to its original record, "
            "regardless of the final outcome.",
            "",
        ]
    )
    return "\n".join(lines)


def summarize(cases, results, output_dir, *, execution_status=None):
    """Write one reproducible report from fixed cases and recorded result envelopes.

    A resumed runner can append results; the last record for a case/provider is
    its current result. No stale former success hides a later failed attempt.
    ``case_id`` identifies one task on one building, so location counts are also
    reported when multiple tasks refer to the same building.
    """
    cases = list(cases)
    results = list(results)
    identities = [case["case_id"] for case in cases]
    if len(identities) != len(set(identities)):
        raise ValueError("Sample case_id values must be unique")
    latest, ignored = _latest_results(results, set(identities))
    rows, reconciliations = [], []
    for case in cases:
        row, reconciliation = _case_row(case, latest)
        rows.append(row)
        reconciliations.append(reconciliation)
    history, failures = _attempt_history(cases, results, rows)
    summary = {
        "schema": "evrptw_dual_sample_report_v1",
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "required_providers": list(PROVIDERS),
        "disagreement_denominator": "paired valid completed sample items",
        "population_inference": False,
        "ai_agreement_is_human_verification": False,
        "overall": _aggregate(rows)[0],
        "by_city": _aggregate(rows, ("city",)),
        "by_stratum": _aggregate(rows, ("stratum",)),
        "by_city_stratum": _aggregate(rows, ("city", "stratum")),
        "by_selection_kind": _aggregate(rows, ("selection_kind",)),
        "ignored_result_records": ignored,
        "attempt_history": history,
        "execution_status": execution_status,
        "by_provider": _provider_aggregate(rows),
        "by_city_provider": _provider_aggregate(rows, ("city",)),
        "by_stratum_provider": _provider_aggregate(rows, ("stratum",)),
    }
    underlying_status = (
        "partial_provider_blocked"
        if any(
            row[name + "_failure_kind"] == "quota_or_rate_limit"
            for row in rows
            for name in PROVIDERS
        )
        else "partial_incomplete"
        if summary["overall"]["incomplete"]
        else "complete"
    )
    summary["underlying_provider_status"] = underlying_status
    summary["status"] = (
        "partial_available"
        if execution_status == "stopped_by_user" and underlying_status != "complete"
        else underlying_status
    )
    target = Path(output_dir)
    target.mkdir(parents=True, exist_ok=True)
    columns = list(rows[0]) if rows else ["case_id", "city", "stratum", "task", "entity_id"]
    _write_csv(target / "cases.csv", rows, columns)
    _write_csv(
        target / "human_review.csv", [row for row in rows if row["needs_human_review"]], columns
    )
    _write_csv(
        target / "unresolved_cases.csv",
        [row for row in rows if row["unresolved"] or not row["paired_completed"]],
        columns,
    )
    _write_csv(
        target / "failed_attempts.csv",
        failures,
        [
            "history_index",
            "provider_attempt_number",
            "case_id",
            "city",
            "stratum",
            "task",
            "entity_id",
            "provider",
            "error",
            "failed_error_type",
            "failure_kind",
            "failed_raw_output_json",
            "record_path",
            "completed_at_utc",
            "final_provider_status",
            "final_paired_completed",
            "result_json",
        ],
    )
    for name, key in [
        ("city_summary.csv", "by_city"),
        ("stratum_summary.csv", "by_stratum"),
        ("city_stratum_summary.csv", "by_city_stratum"),
        ("selection_summary.csv", "by_selection_kind"),
        ("provider_summary.csv", "by_provider"),
        ("city_provider_summary.csv", "by_city_provider"),
        ("stratum_provider_summary.csv", "by_stratum_provider"),
    ]:
        _write_csv(target / name, summary[key])
    with (target / "reconciliations.jsonl").open("w") as stream:
        for item in reconciliations:
            stream.write(_json(item) + "\n")
    (target / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    (target / "REPORT.md").write_text(_markdown(summary, rows))
    return summary


def _load(path, key):
    text = Path(path).read_text()
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    return value[key] if isinstance(value, dict) else value


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    result = summarize(_load(args.manifest, "cases"), _load(args.results, "results"), args.output)
    print(json.dumps(result["overall"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
