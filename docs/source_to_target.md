# Source to target

Synthetic extracts for Mesquite Range Partners. The control files in `data/control` are computed from the clean simulation before defects are written into `data/raw`.

| Source | Grain | Target | Rule | Defect the rule is there to catch |
| --- | --- | --- | --- | --- |
| `src_contract` | contract_id grain after dedup on extract_ts | `staging.contract_accepted` | Latest row per contract_id. Incentive stored as a positive reduction. Status taken from dates, not the free-text label. | Quarantine unmapped community and cancel-after-close. Duplicates removed. |
| `src_lot_release` | community + release date | `staging.lot_release` | Codes conformed through the crosswalk. | Releases add to lots offered in the release month. |
| `src_rent_snapshot` | property + month | `staging.rent_snapshot` | Dedup after the crosswalk, latest extract_ts wins. | The earlier Sagewood June 2025 occupancy is dropped. |
| `src_lease_event` | lease event | `staging.lease_event` | Prior and new rent, new lease or renewal. | Trade-out uses both event types. |
| `src_delinquency` | property + month | `staging.delinquency` | Balance and billed rent. | Tied to the rent snapshot on property and month. |
| `src_lead_week` | community + week + channel | `mart.fact_lead_week` | Week starts on Monday. Partial week of 2026-11-30 is not generated. | Rolled to month on the week-start date for conversion KPIs. |
| `src_land_month` | project + month | `mart.fact_land_month` | Deliveries, cost, intercompany revenue. | Not a monthly tie to homebuilding releases. |
| `src_gl_actual` | entity + community + account + month | `mart.fact_gl_month` | Home closings use the day-27 cutoff. Leasing actuals equal the rent snapshot. | Orphan contracts are not posted. |
| `src_gl_budget` | entity + community + account + month | `staging.gl_budget` | Scale rule nulls a budget under 2% of the typical budget. | Knox Street 4300 in 2025-04 is nulled, not imputed. |
| `seeds/community.csv` | conformed community | `mart.dim_community` | Shared by homebuilding, land, and living. | Opening lots are the 2024-01-01 stock. |
| `seeds/*_crosswalk.csv` | source code | `staging joins` | Stewarded map from messy codes to entity, community, and status. | Match is case-insensitive and unique on the uppercased code. |
| `staging.contract_accepted + releases` | community-month | `mart.fact_homebuilding_month` | Inventory, sales, closings, backlog, margin, cycle time. | Must match data/control/homebuilding_month.csv. |
| `mart facts + dims` | conformed | `analytics.vw_*` | The only relations the agent can query. | Documented in the KPI catalog. |

## Home closing revenue bridge

Event-dated closing revenue and GL account 4100 differ only by the cutoff rule.

- Closings dated the 27th through month-end are recognized in the next GL month.
- November 2026 dollars that roll into December are in transit. December books are not in the extract.
- Quarantined contracts (unmapped community, cancel date after close date) are in neither the fact nor the GL.
- `analytics.vw_home_gl_bridge` is the tie-out. `gl_revenue` must equal `event_revenue - shifted_out_revenue + shifted_in_revenue`.

## What is conformed

Entity, community, and date are conformed dimensions. Homebuilding, land, and living facts all join to them. Account 4210 is marked `consolidation = intercompany` so a consolidated revenue total can exclude it.
