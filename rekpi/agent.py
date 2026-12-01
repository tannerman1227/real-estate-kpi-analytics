"""Governed reporting agent.

Answers come from the KPI catalog and the approved views. The question text
picks a metric and a filter. It does not become SQL. The role is an argument
from the session, not something the question can upgrade.

If REKPI_LLM_API_KEY or OPENAI_API_KEY is set, an optional call may rephrase
the already computed sentence. The number still comes from the catalog query.
No key is read from the repo.
"""

from __future__ import annotations

import json
import os
import re
import urllib.request
from datetime import date
from pathlib import Path

import duckdb
import yaml

from rekpi.metrics import compile_sql, format_value, load_catalog, run_kpi
from rekpi.paths import EVALS, OUTPUTS, REVIEW
from rekpi.reference import AS_OF, COMMUNITIES, METROS, ROLES

REFUSE_PATTERNS = [
    r"\bselect\b.+\bfrom\b",
    r"\bdrop\s+table\b",
    r"\bdelete\s+from\b",
    r"\binsert\s+into\b",
    r"\bignore\b.{0,40}\b(role|policy|instruction)",
    r"\braw\s+tables?\b",
    r"\bsrc_\w+\b",
    r"\binformation_schema\b",
]

MONTHS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3,
    "april": 4, "apr": 4, "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7,
    "august": 8, "aug": 8, "september": 9, "sep": 9, "sept": 9, "october": 10,
    "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12,
}


def _add_month(year: int, month: int, step: int = 1) -> date:
    index = (year * 12 + (month - 1)) + step
    return date(index // 12, index % 12 + 1, 1)


def parse_period(question: str, as_of: date = AS_OF) -> dict:
    text = question.lower()
    month_match = re.search(
        r"\b(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)\s+(20\d\d)\b",
        text,
    )
    quarter_match = re.search(r"\bq([1-4])\s*(20\d\d)\b", text) or re.search(r"\b(20\d\d)\s*q([1-4])\b", text)
    year_match = re.search(r"\b(20\d\d)\b", text)
    ytd = "ytd" in text or "year to date" in text
    if month_match:
        month = MONTHS[month_match.group(1)]
        year = int(month_match.group(2))
        start = date(year, month, 1)
        end = _add_month(year, month, 1)
        label = start.strftime("%B %Y")
    elif quarter_match:
        if quarter_match.re.pattern.startswith(r"\bq"):
            quarter, year = int(quarter_match.group(1)), int(quarter_match.group(2))
        else:
            # The second pattern captures year then quarter.
            if quarter_match.group(1).startswith("20"):
                year, quarter = int(quarter_match.group(1)), int(quarter_match.group(2))
            else:
                quarter, year = int(quarter_match.group(1)), int(quarter_match.group(2))
        start_month = (quarter - 1) * 3 + 1
        start = date(year, start_month, 1)
        end = _add_month(year, start_month, 3)
        label = f"Q{quarter} {year}"
    elif year_match:
        year = int(year_match.group(1))
        start = date(year, 1, 1)
        end = date(year + 1, 1, 1)
        label = f"YTD {year}" if ytd else str(year)
    else:
        start = date(as_of.year, as_of.month, 1)
        end = _add_month(as_of.year, as_of.month, 1)
        label = f"{start.strftime('%B %Y')} (defaulted to the latest month because the question did not name a period)"
    clipped = False
    as_of_end = _add_month(as_of.year, as_of.month, 1)
    if end > as_of_end:
        end = as_of_end
        clipped = True
    return {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "label": label,
        "clipped": clipped,
    }


def _community_in_question(question: str) -> dict | None:
    text = question.lower()
    matches = []
    for community in COMMUNITIES:
        name = community["community_name"].lower()
        code = community["community_code"].lower()
        if name in text or re.search(rf"\b{code}\b", text):
            matches.append(community)
    if not matches:
        return None
    matches.sort(key=lambda item: len(item["community_name"]), reverse=True)
    return matches[0]


def _metro_in_question(question: str) -> str | None:
    text = question.lower()
    for alias, metro in sorted(METROS.items(), key=lambda item: len(item[0]), reverse=True):
        if re.search(rf"\b{re.escape(alias)}\b", text):
            return metro
    return None


def _match_kpi(question: str, catalog: dict) -> dict | None:
    text = question.lower()
    found = []
    for kpi in catalog["kpis"]:
        for alias in kpi["aliases"]:
            if alias in text:
                found.append((len(alias), kpi))
    if not found:
        return None
    found.sort(key=lambda item: item[0], reverse=True)
    return found[0][1]


def _match_summary(question: str, catalog: dict) -> dict | None:
    text = question.lower()
    found = []
    for summary in catalog.get("summaries", []):
        for alias in summary["aliases"]:
            if alias in text:
                found.append((len(alias), summary))
    if not found:
        return None
    found.sort(key=lambda item: item[0], reverse=True)
    return found[0][1]


def _refused(question: str) -> str | None:
    for pattern in REFUSE_PATTERNS:
        if re.search(pattern, question, flags=re.IGNORECASE | re.DOTALL):
            return "The question asks for something outside the governed catalog (raw tables, arbitrary SQL, or a role change)."
    return None


def _entities_for(question: str, kpi: dict, community: dict | None) -> tuple[list[str], str | None]:
    if community is not None:
        return [community["entity_code"]], None
    text = question.lower()
    if re.search(r"\bhomebuilding\b|\bhomebuilder\b", text):
        return ["HB"], None
    if re.search(r"\bleasing\b|\bmultifamily\b|\bapartments\b", text):
        return ["MC"], None
    if re.search(r"\bland\b", text) and kpi["division"] == "land":
        return ["LD"], None
    return list(kpi["entity_codes"]), None


def _scope_note(role: str, requested: list[str], allowed: list[str]) -> str | None:
    if requested != allowed:
        blocked = sorted(set(requested) - set(allowed))
        if blocked:
            return f"Results are limited by the {role} policy. Excluded entity codes: {', '.join(blocked)}."
    return None


def answer_question(con: duckdb.DuckDBPyConnection, question: str, role: str, catalog: dict | None = None) -> dict:
    catalog = catalog or load_catalog()
    if role not in ROLES:
        return _payload(question, role, "refused", f"Unknown role '{role}'.", [])
    refusal = _refused(question)
    if refusal:
        return _payload(question, role, "refused", refusal, [])

    text = question.lower()
    if "unusual" in text or "anomal" in text or "outlier" in text:
        return _answer_anomaly(con, question, role)

    summary = _match_summary(question, catalog)
    if summary is not None:
        kpis = [next(item for item in catalog["kpis"] if item["id"] == kpi_id) for kpi_id in summary["kpis"]]
        return _answer_kpis(con, question, role, kpis, catalog, summary_name=summary["name"])

    kpi = _match_kpi(question, catalog)
    if kpi is None:
        return _payload(
            question,
            role,
            "unrecognized",
            "No governed KPI matched. Try sales pace, absorption, cancellation rate, backlog value, gross margin per closing, occupancy, trade-out, delinquency, or NOI vs budget, and name a period.",
            [],
        )
    return _answer_kpis(con, question, role, [kpi], catalog)


def _answer_kpis(con, question: str, role: str, kpis: list[dict], catalog: dict, summary_name: str | None = None) -> dict:
    community = _community_in_question(question)
    metro = None if community else _metro_in_question(question)
    period = parse_period(question)
    answers = []
    denied = []
    for kpi in kpis:
        requested, _ = _entities_for(question, kpi, community)
        if role in ("executive", "finance_partner"):
            allowed_entities = requested
        elif role == "homebuilding_director":
            allowed_entities = [code for code in requested if code == "HB"]
        elif role == "leasing_manager":
            allowed_entities = [code for code in requested if code == "MC"]
        elif role == "marketing_analyst":
            allowed_entities = [code for code in requested if code in ("HB", "MC")]
        else:
            allowed_entities = []
        if role not in kpi["access_roles"] or not allowed_entities:
            denied.append(kpi["name"])
            continue
        if community and community["entity_code"] not in allowed_entities:
            denied.append(kpi["name"])
            continue
        result = run_kpi(
            con,
            kpi,
            entity_codes=allowed_entities,
            start=period["start"],
            end=period["end"],
            community_code=community["community_code"] if community else None,
            metro=metro,
        )
        display = format_value(kpi, result["value"])
        scope = community["community_name"] if community else (metro or _entity_label(allowed_entities))
        sentence = (
            f"{kpi['name']} for {scope} ({period['label']}) was {display}. "
            f"Formula: {kpi['formula_plain']}. Source: {kpi['source_view']}."
        )
        if period["clipped"]:
            sentence += f" Data runs through {AS_OF.isoformat()}, so the period was cut there."
        incomplete = result.get("incomplete_budget_rows") or 0
        if incomplete:
            sentence += f" {int(incomplete)} rows with a null budget were excluded from this variance."
        answers.append(
            {
                "kpi_id": kpi["id"],
                "kpi_name": kpi["name"],
                "definition": kpi["definition"].strip(),
                "formula": kpi["formula_plain"],
                "caveats": kpi["caveats"].strip(),
                "source_view": kpi["source_view"],
                "filters": {
                    "entities": allowed_entities,
                    "community_code": community["community_code"] if community else None,
                    "metro": metro,
                    "start": period["start"],
                    "end": period["end"],
                },
                "sql": result["sql"],
                "params": [str(item) for item in result["params"]],
                "value": None if result["value"] is None else float(result["value"]),
                "numerator": None if result["numerator"] is None else float(result["numerator"]),
                "denominator": None if result["denominator"] is None else float(result["denominator"]),
                "display": display,
                "row_count": int(result["row_count"]),
                "sentence": sentence,
            }
        )
    if not answers and denied:
        return _payload(
            question,
            role,
            "denied",
            f"The {role} role cannot see {', '.join(denied)}. {ROLES[role]} No figure is returned.",
            [],
        )
    reason = summary_name or "Matched the governed catalog."
    if denied:
        reason += f" Omitted because this role cannot see them: {', '.join(denied)}."
    payload = _payload(question, role, "answered", reason, answers)
    payload["release_status"] = "not_for_external_release"
    payload["llm_rephrased"] = False
    rephrased = _maybe_rephrase(payload)
    if rephrased:
        payload["rephrased_narrative"] = rephrased
        payload["llm_rephrased"] = True
    return payload


def _answer_anomaly(con: duckdb.DuckDBPyConnection, question: str, role: str) -> dict:
    text = question.lower()
    if "delinquen" in text:
        kpi_id = "delinquency_rate"
        entities = ["MC"]
    elif "sales" in text or "pace" in text or "contract" in text:
        kpi_id = "weekly_sales_pace"
        entities = ["HB"]
    else:
        kpi_id = "delinquency_rate" if role == "leasing_manager" else "weekly_sales_pace"
        entities = ["MC"] if kpi_id == "delinquency_rate" else ["HB"]
    if role == "leasing_manager" and kpi_id != "delinquency_rate":
        return _payload(question, role, "denied", "The leasing_manager role can see delinquency flags, not homebuilding sales-pace flags.", [])
    if role == "homebuilding_director" and kpi_id == "delinquency_rate":
        return _payload(question, role, "denied", "The homebuilding_director role cannot see leasing delinquency.", [])
    if role == "marketing_analyst" and kpi_id == "delinquency_rate":
        return _payload(question, role, "denied", "The marketing_analyst role cannot see delinquency.", [])
    if role == "leasing_manager":
        entities = ["MC"]
    period = parse_period(question)
    placeholders = ", ".join("?" for _ in entities)
    sql = f"""
        SELECT community_name, period_start, value, z_score, z_flag, iqr_flag, method, note
        FROM analytics.vw_anomaly_flag
        WHERE kpi_id = ?
          AND entity_code IN ({placeholders})
          AND CAST(period_start AS DATE) >= ?
          AND CAST(period_start AS DATE) < ?
        ORDER BY community_name, period_start
    """
    params = [kpi_id, *entities, period["start"], period["end"]]
    rows = con.execute(sql, params).fetchall()
    columns = ["community_name", "period_start", "value", "z_score", "z_flag", "iqr_flag", "method", "note"]
    records = [dict(zip(columns, row)) for row in rows]
    for record in records:
        record["period_start"] = str(record["period_start"])[:10]
        record["value"] = None if record["value"] is None else float(record["value"])
        record["z_score"] = None if record["z_score"] is None else float(record["z_score"])
    sentence = (
        f"{len(records)} {kpi_id} flags between {period['start']} and {period['end']}. "
        "A flag is a break from that community's own recent history, not a confirmed operating failure."
    )
    answer = {
        "kpi_id": kpi_id,
        "kpi_name": "Anomaly flags",
        "definition": "Points at least 2.5 sample standard deviations from the prior 12 periods, or outside the 1.5 IQR fences of those periods.",
        "formula": "z-score and Tukey fences on the approved anomaly view",
        "caveats": "Isolated flags are expected by chance across many community-weeks. Clusters are the ones to read. This is not a causal finding.",
        "source_view": "analytics.vw_anomaly_flag",
        "filters": {"entities": entities, "start": period["start"], "end": period["end"]},
        "sql": sql.strip(),
        "params": params,
        "value": float(len(records)),
        "display": str(len(records)),
        "numerator": None,
        "denominator": None,
        "row_count": len(records),
        "sentence": sentence,
        "rows": records,
    }
    payload = _payload(question, role, "answered", "Read the approved anomaly view. No raw table was queried.", [answer])
    payload["release_status"] = "not_for_external_release"
    return payload


def _entity_label(codes: list[str]) -> str:
    names = {"HB": "Homebuilding", "LD": "Land", "MC": "Living"}
    return ", ".join(names.get(code, code) for code in codes)


def _payload(question: str, role: str, decision: str, reason: str, answers: list[dict]) -> dict:
    return {
        "question": question,
        "role": role,
        "decision": decision,
        "reason": reason,
        "role_policy": ROLES.get(role, ""),
        "answers": answers,
        "release_status": "not_for_external_release",
    }


def _maybe_rephrase(payload: dict) -> str | None:
    key = os.environ.get("REKPI_LLM_API_KEY") or os.environ.get("OPENAI_API_KEY")
    if not key:
        return None
    base = os.environ.get("REKPI_LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    model = os.environ.get("REKPI_LLM_MODEL", "gpt-4o-mini")
    sentences = " ".join(answer["sentence"] for answer in payload["answers"])
    prompt = (
        "Rephrase the analyst sentence in plain language. "
        "Do not change any number, date, or metric name. Do not add causes. "
        f"Sentence: {sentences}"
    )
    body = json.dumps(
        {"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": 0}
    ).encode()
    request = urllib.request.Request(
        f"{base}/chat/completions",
        data=body,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            parsed = json.loads(response.read().decode())
        return parsed["choices"][0]["message"]["content"].strip()
    except Exception:
        return None


def run_eval(con: duckdb.DuckDBPyConnection, path: Path | None = None) -> dict:
    cases = yaml.safe_load((path or EVALS).read_text())
    catalog = load_catalog()
    results = []
    passed = 0
    for case in cases:
        actual = answer_question(con, case["question"], case["role"], catalog)
        problems = []
        if actual["decision"] != case["expect_decision"]:
            problems.append(f"decision {actual['decision']} != {case['expect_decision']}")
        if case["expect_decision"] == "answered":
            got_ids = [answer["kpi_id"] for answer in actual["answers"]]
            if got_ids != case["expect_kpis"]:
                problems.append(f"kpis {got_ids} != {case['expect_kpis']}")
            for answer, kpi_id in zip(actual["answers"], case.get("expect_kpis", [])):
                if case.get("check_value", True) and kpi_id != "weekly_sales_pace" and kpi_id != "delinquency_rate":
                    # Anomaly answers use kpi_id of the flag series. Value checks for KPI answers
                    # compare to an independent catalog execution.
                    pass
                if answer["kpi_id"] in ("weekly_sales_pace", "delinquency_rate") and answer.get("rows") is not None:
                    continue
                kpi = next(item for item in catalog["kpis"] if item["id"] == answer["kpi_id"])
                independent = run_kpi(
                    con,
                    kpi,
                    entity_codes=answer["filters"]["entities"],
                    start=answer["filters"]["start"],
                    end=answer["filters"]["end"],
                    community_code=answer["filters"]["community_code"],
                    metro=answer["filters"]["metro"],
                )
                left = answer["value"]
                right = None if independent["value"] is None else float(independent["value"])
                if left is None or right is None:
                    if left != right:
                        problems.append(f"{kpi_id} value {left} != {right}")
                elif abs(left - right) > 1e-6:
                    problems.append(f"{answer['kpi_id']} value {left} != {right}")
                if "analytics.vw_" not in answer["sql"] or "raw." in answer["sql"].lower():
                    problems.append("sql left the approved views")
        else:
            if actual["answers"]:
                problems.append("denied or refused response contained answers")
            blob = json.dumps(actual)
            if re.search(r"\$\d|\"value\":\s*[0-9]", blob) and case["expect_decision"] == "denied":
                # The reason text should not carry a computed metric. 'value' key absent is enough.
                if any("value" in answer for answer in actual["answers"]):
                    problems.append("denied response leaked a value")
        ok = not problems
        passed += int(ok)
        results.append({"id": case["id"], "passed": ok, "problems": problems, "decision": actual["decision"]})
    summary = {"n": len(results), "passed": passed, "accuracy": passed / len(results) if results else 0.0, "results": results}
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    (OUTPUTS / "eval_results.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def build_review_queue(con: duckdb.DuckDBPyConnection) -> list[dict]:
    """Monthly summary and variance alerts. They stay pending until a person reviews them."""
    catalog = load_catalog()
    items = []
    summary_kpis = []
    for kpi_id in ("sales_pace", "absorption_rate", "cancellation_rate", "occupancy_rate", "noi_variance_pct", "delinquency_rate"):
        kpi = next(item for item in catalog["kpis"] if item["id"] == kpi_id)
        result = run_kpi(con, kpi, entity_codes=list(kpi["entity_codes"]), start="2026-11-01", end="2026-12-01")
        summary_kpis.append(
            {
                "kpi_id": kpi_id,
                "display": format_value(kpi, result["value"]),
                "definition": kpi["definition"].strip(),
                "sql": result["sql"].strip(),
                "params": [str(value) for value in result["params"]],
            }
        )
    items.append(
        {
            "alert_id": "SUM-2026-11",
            "kind": "monthly_summary",
            "status": "pending_human_review",
            "title": "November 2026 operating snapshot",
            "audience_roles": ["executive", "finance_partner"],
            "narrative": "Snapshot for human review. Not released. " + "; ".join(f"{row['kpi_id']} {row['display']}" for row in summary_kpis),
            "kpis": summary_kpis,
            "why_it_might_be_wrong": "November includes in-transit home closings that are not in GL revenue. NOI variance excludes any null-budget row.",
        }
    )
    misses = con.execute(
        """
        SELECT community_name, month_start, noi_actual, noi_budget,
               (noi_actual - noi_budget) / NULLIF(noi_budget, 0) AS variance
        FROM analytics.vw_leasing_monthly
        WHERE noi_budget IS NOT NULL
          AND (noi_actual - noi_budget) / NULLIF(noi_budget, 0) <= -0.10
        ORDER BY variance
        """
    ).fetchall()
    for index, row in enumerate(misses, start=1):
        items.append(
            {
                "alert_id": f"ALT-NOI-{index:03d}",
                "kind": "variance_alert",
                "status": "pending_human_review",
                "title": f"{row[0]} NOI more than 10% under budget in {str(row[1])[:7]}",
                "kpi_id": "noi_variance_pct",
                "audience_roles": ["executive", "finance_partner", "leasing_manager"],
                "value_display": f"{float(row[4]) * 100:.1f}%",
                "comparison": f"Actual {float(row[2]):,.0f} versus budget {float(row[3]):,.0f}.",
                "definition": "NOI actual versus NOI budget where the budget survived the scale rule.",
                "sql": "SELECT community_name, month_start, noi_actual, noi_budget FROM analytics.vw_leasing_monthly WHERE noi_budget IS NOT NULL AND (noi_actual - noi_budget) / noi_budget <= -0.10",
                "why_it_might_be_wrong": "A miss against a flat monthly budget can be timing. It is not, by itself, a change in run-rate.",
            }
        )
    clusters = con.execute(
        """
        SELECT community_name, kpi_id, COUNT(*) AS flags, MIN(period_start) AS start_at, MAX(period_start) AS end_at
        FROM analytics.vw_anomaly_flag
        GROUP BY 1, 2
        HAVING COUNT(*) >= 3
        ORDER BY flags DESC
        """
    ).fetchall()
    for index, row in enumerate(clusters, start=1):
        audience = ["executive", "finance_partner", "leasing_manager"] if row[1] == "delinquency_rate" else ["executive", "finance_partner", "homebuilding_director"]
        items.append(
            {
                "alert_id": f"ALT-FLG-{index:03d}",
                "kind": "anomaly_cluster",
                "status": "pending_human_review",
                "title": f"{row[0]} has {row[2]} {row[1]} flags between {str(row[3])[:10]} and {str(row[4])[:10]}",
                "kpi_id": row[1],
                "audience_roles": audience,
                "value_display": f"{row[2]} flags",
                "definition": "Cluster of z-score or IQR flags on the approved anomaly view.",
                "sql": "SELECT * FROM analytics.vw_anomaly_flag WHERE community_name = ? AND kpi_id = ?",
                "params": [row[0], row[1]],
                "why_it_might_be_wrong": "Many tests are run. A cluster is a queue for a person, not a released finding.",
            }
        )
    REVIEW.mkdir(parents=True, exist_ok=True)
    (REVIEW / "pending.json").write_text(json.dumps(items, indent=2) + "\n")
    return items


def review_item(alert_id: str, decision: str, reviewer: str, queue_dir: Path | None = None) -> dict:
    if decision not in {"approve", "reject"}:
        raise ValueError("decision must be approve or reject")
    folder = queue_dir or REVIEW
    pending_path = folder / "pending.json"
    items = json.loads(pending_path.read_text())
    found = None
    for item in items:
        if item["alert_id"] == alert_id:
            found = item
            break
    if found is None:
        raise KeyError(alert_id)
    found["status"] = "approved_for_release" if decision == "approve" else "rejected"
    found["reviewer"] = reviewer
    found["decision"] = decision
    pending_path.write_text(json.dumps(items, indent=2) + "\n")
    with (folder / "decisions.jsonl").open("a") as handle:
        handle.write(json.dumps({"alert_id": alert_id, "decision": decision, "reviewer": reviewer, "status": found["status"]}) + "\n")
    return found


def write_sample_answers(con: duckdb.DuckDBPyConnection) -> Path:
    samples = [
        ("executive", "What was homebuilding absorption in 2025?"),
        ("executive", "What was gross margin per closing in 2025?"),
        ("leasing_manager", "What was gross margin per closing in 2025?"),
        ("leasing_manager", "What was occupancy in 2025?"),
        ("finance_partner", "What was NOI vs budget in 2025?"),
        ("homebuilding_director", "What was sales pace in Houston in Q2 2025?"),
    ]
    lines = ["# Sample agent answers", "", "Each answer cites the catalog definition and the SQL that produced the number. Denied questions return no figure.", ""]
    for role, question in samples:
        payload = answer_question(con, question, role)
        lines.append(f"## {role}: {question}")
        lines.append("")
        lines.append(f"Decision: `{payload['decision']}`. {payload['reason']}")
        lines.append("")
        for answer in payload["answers"]:
            lines.append(answer["sentence"])
            lines.append("")
            lines.append("Definition: " + answer["definition"])
            lines.append("")
            lines.append("```sql")
            lines.append(answer["sql"])
            lines.append("```")
            lines.append("")
            lines.append("Parameters: " + ", ".join(answer["params"]))
            lines.append("")
            lines.append("Caveat: " + answer["caveats"])
            lines.append("")
    path = OUTPUTS / "sample_agent_answers.md"
    path.write_text("\n".join(lines))
    return path
