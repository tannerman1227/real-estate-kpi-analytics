"""One entry point for the warehouse, the checks, the agent, and the exports."""

from __future__ import annotations

import argparse
import json

from rekpi.paths import OUTPUTS


def _build_connection():
    from rekpi.generate import generate
    from rekpi.warehouse import build

    generate()
    return build()


def run_all() -> dict:
    from rekpi.agent import build_review_queue, run_eval, write_sample_answers
    from rekpi.analysis import run_analysis
    from rekpi.metrics import load_catalog, write_dictionary, write_source_to_target
    from rekpi.mockups import render_mockups
    from rekpi.powerbi_project import export_powerbi
    from rekpi.quality import run_checks, write_release_report, write_uat_checklist

    con = _build_connection()
    write_dictionary(load_catalog())
    write_source_to_target()
    write_uat_checklist()
    checks = run_checks(con)
    write_release_report(checks)
    failed = [check["id"] for check in checks if not check["passed"]]
    if failed:
        raise SystemExit(f"Data-quality checks failed: {', '.join(failed)}")
    analysis = run_analysis(con)
    from rekpi.readme_assets import render_readme_assets

    render_readme_assets(con, checks)
    export_powerbi(con)
    render_mockups(con)
    queue = build_review_queue(con)
    evaluation = run_eval(con)
    write_sample_answers(con)
    headline = analysis["headline"]
    headline["quality_passed"] = len(checks)
    headline["quality_total"] = len(checks)
    headline["eval_passed"] = evaluation["passed"]
    headline["eval_n"] = evaluation["n"]
    headline["review_items"] = len(queue)
    headline["phrases"].append(
        f"The governed-agent evaluation passed {evaluation['passed']} of {evaluation['n']} scripted questions."
    )
    headline["phrases"].append(
        f"{len(checks)} of {len(checks)} data-quality checks passed, including the home-revenue bridge and the budget-scale rejection."
    )
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    (OUTPUTS / "headline.json").write_text(json.dumps(headline, indent=2) + "\n")
    con.close()
    return {"checks": len(checks), "eval": evaluation, "review_items": len(queue)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="rekpi", description="Mesquite Range governed KPI warehouse")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("run-all", help="Rebuild extracts, warehouse, docs, Power BI project, and the eval")
    sub.add_parser("generate", help="Write synthetic source extracts")
    sub.add_parser("build", help="Load extracts and run the SQL warehouse")
    sub.add_parser("validate", help="Run data-quality checks and write the release report")
    ask = sub.add_parser("ask", help="Ask the governed agent one question")
    ask.add_argument("question")
    ask.add_argument("--role", default="executive", choices=["executive", "finance_partner", "homebuilding_director", "leasing_manager", "marketing_analyst"])
    sub.add_parser("eval", help="Score the scripted question set")
    review = sub.add_parser("review", help="Record a human decision on a queued alert")
    review.add_argument("--id", required=True)
    review.add_argument("--decision", required=True, choices=["approve", "reject"])
    review.add_argument("--reviewer", required=True)
    args = parser.parse_args(argv)

    if args.command == "run-all":
        result = run_all()
        print(json.dumps({"checks": result["checks"], "eval_passed": result["eval"]["passed"], "eval_n": result["eval"]["n"], "review_items": result["review_items"]}, indent=2))
        return 0
    if args.command == "generate":
        from rekpi.generate import generate

        print(json.dumps(generate()["defects"], indent=2))
        return 0
    if args.command == "build":
        from rekpi.warehouse import build

        build().close()
        print("warehouse built")
        return 0
    if args.command == "validate":
        from rekpi.quality import run_checks, write_release_report
        from rekpi.warehouse import connect

        con = connect()
        checks = run_checks(con)
        write_release_report(checks)
        con.close()
        failed = [check["id"] for check in checks if not check["passed"]]
        print(f"{sum(c['passed'] for c in checks)}/{len(checks)} passed")
        return 1 if failed else 0
    if args.command == "ask":
        from rekpi.agent import answer_question
        from rekpi.warehouse import connect

        con = connect()
        payload = answer_question(con, args.question, args.role)
        con.close()
        print(json.dumps(payload, indent=2, default=str))
        return 0
    if args.command == "eval":
        from rekpi.agent import run_eval
        from rekpi.analysis import build_anomalies
        from rekpi.warehouse import connect

        con = connect()
        build_anomalies(con)
        summary = run_eval(con)
        con.close()
        print(json.dumps({"passed": summary["passed"], "n": summary["n"], "accuracy": summary["accuracy"]}, indent=2))
        return 0 if summary["passed"] == summary["n"] else 1
    if args.command == "review":
        from rekpi.agent import review_item

        item = review_item(args.id, args.decision, args.reviewer)
        print(json.dumps({"alert_id": item["alert_id"], "status": item["status"]}, indent=2))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
