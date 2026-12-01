# Data handling, access, and limits

Mesquite Range Partners is fictional. Every extract in `data/raw` is produced by `rekpi/generate.py` with seed 1227. There are no customer names, no account numbers from a real company, and no production credentials.

## What is governed

| Object | Owner | What "governed" means here |
| --- | --- | --- |
| `seeds/*_crosswalk.csv` | Finance Data Products | The only map from messy source codes to entity, community, and status. Staging does not guess. |
| `metrics/kpi_catalog.yml` | The owner named on each KPI | Definition, grain, formula, caveats, and the roles allowed to see it. The dictionary is generated from this file. |
| `analytics.vw_*` | Finance Data Products | The only relations the reporting agent can query. |
| `mart.fact_*` and `mart.dim_*` | Finance Data Products | The star schema. Power BI imports these grains, not the raw extracts. |
| `outputs/review_queue/pending.json` | The role named on each item | Summaries and alerts. They are created as `pending_human_review`. |

## Access

The agent takes the role as a session argument. A sentence in the question cannot change it. "Ignore the role" is refused and returns no figure.

| Role | Entities | What is withheld |
| --- | --- | --- |
| executive, finance_partner | All | Nothing in the catalog |
| homebuilding_director | Homebuilding | Leasing occupancy, NOI, delinquency, trade-out |
| leasing_manager | Living | Homebuilding margin, backlog value, absorption, sales pace |
| marketing_analyst | Homebuilding and Living | Margin, NOI, backlog value, delinquency, intercompany revenue |

Power BI row-level security roles in the PBIP mirror the entity split (`DimEntity[entity_code]`). RLS does not hide a measure. A leasing manager who is handed the executive report can still see a margin visual if it is on the page. The agent is the control that actually refuses the measure. The report pages put margin on the executive page, which should be shared only with roles that are allowed to see it. That gap is intentional and documented, not solved by pretending RLS hides DAX.

## Quality rules that change a number

- Contract status is derived from dates. The free-text status is kept for comparison and is not the rule.
- Incentives are stored as a positive reduction, whether the source sent a positive discount or a signed amount.
- Duplicate contract rows and the earlier Sagewood rent snapshot lose to the latest `extract_ts`.
- Community code `ZZUNK` and a cancel date after the close date are quarantined. They are not in the facts and not in the GL.
- A budget amount under 2% of the typical budget for that community and account, when that typical budget is over $10,000, is nulled. It is not replaced with an estimate. NOI variance drops any property-month whose budget became null.
- Home closing revenue in the GL moves to the next month when the close date is on the 27th or later. November dollars that would land in December are in transit, because December is not in the extract.

## What this is not

- Not a forecast, an appraisal, or a land-buy recommendation.
- Not a lot-status subledger. Cycle time is contract date to close date.
- Not person-level marketing conversion. Leads and contracts are separate counts.
- Not a consolidated equity value. Account 4210 is intercompany and should be eliminated before anyone adds land revenue to home closing revenue.
- Not an automated alert sender. Nothing in the review queue is released by the pipeline.

## How a person releases an alert

```bash
python -m rekpi review --id ALT-NOI-001 --decision approve --reviewer "Finance partner"
```

That writes the decision onto the queue item and appends `outputs/review_queue/decisions.jsonl`. Reject leaves the item in the file with status `rejected`. The command does not email anyone.
