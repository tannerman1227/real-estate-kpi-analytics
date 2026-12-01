"""Synthetic source extracts for Mesquite Range Partners.

The generator builds a clean operating history, writes the control totals from
that history, then writes source files that are messy on purpose: duplicate
contract versions, mixed entity and community codes, mixed date formats, an
unmapped community, impossible cancel/close pairs, and one budget amount
stored in thousands.

Seed is fixed. Two runs produce the same files.
"""

from __future__ import annotations

import json
from calendar import monthrange
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from rekpi.paths import CONTROL, RAW, SEEDS
from rekpi.reference import (
    ACCOUNTS,
    AS_OF,
    BASE_PRICE,
    BUDGET_SCALE_DEFECT,
    CANCEL_AFTER_CLOSE_CONTRACTS,
    CHANNELS,
    COMMUNITIES,
    COMMUNITY_ALIASES,
    COMPANY,
    ENTITIES,
    ENTITY_ALIASES,
    GL_CUTOFF_DAY,
    MONTH_END,
    MONTH_START,
    ORPHAN_COMMUNITY,
    ORPHAN_CONTRACTS,
    PACE,
    PARTIAL_WEEK_END,
    PLANS,
    SEASON,
    SEED,
    STATUS_ALIASES,
    community_crosswalk_rows,
    entity_crosswalk_rows,
    status_crosswalk_rows,
)


def month_iter(start: date, end: date):
    year, month = start.year, start.month
    while (year, month) <= (end.year, end.month):
        yield date(year, month, 1)
        month += 1
        if month == 13:
            month = 1
            year += 1


def month_end(month_start: date) -> date:
    return date(month_start.year, month_start.month, monthrange(month_start.year, month_start.month)[1])


def add_months(month_start: date, n: int) -> date:
    year = month_start.year + (month_start.month - 1 + n) // 12
    month = (month_start.month - 1 + n) % 12 + 1
    return date(year, month, 1)


def money(value: float) -> float:
    return round(float(value) + 1e-9, 2)


def write_frame(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    out = df.copy()
    for column in out.columns:
        if pd.api.types.is_float_dtype(out[column]):
            out[column] = out[column].map(lambda v: "" if pd.isna(v) else f"{v:.2f}")
        elif pd.api.types.is_integer_dtype(out[column]):
            out[column] = out[column].map(lambda v: "" if pd.isna(v) else str(int(v)))
        else:
            out[column] = out[column].map(lambda v: "" if pd.isna(v) else str(v))
    out.to_csv(path, index=False, lineterminator="\n")


def write_seeds() -> None:
    SEEDS.mkdir(parents=True, exist_ok=True)
    write_frame(pd.DataFrame(entity_crosswalk_rows()), SEEDS / "entity_crosswalk.csv")
    write_frame(pd.DataFrame(community_crosswalk_rows()), SEEDS / "community_crosswalk.csv")
    write_frame(pd.DataFrame(status_crosswalk_rows()), SEEDS / "status_crosswalk.csv")
    write_frame(pd.DataFrame(ACCOUNTS), SEEDS / "account.csv")
    write_frame(pd.DataFrame(ENTITIES), SEEDS / "entity.csv")
    community_seed = []
    for row in COMMUNITIES:
        community_seed.append(
            {
                "community_code": row["community_code"],
                "community_name": row["community_name"],
                "entity_code": row["entity_code"],
                "metro": row["metro"],
                "city": row["city"],
                "asset_class": row["asset_class"],
                "opening_lots_available": row["opening_lots_available"],
                "lot_capacity": row["lot_capacity"],
                "unit_count": row["unit_count"],
                "opening_as_of": "2024-01-01",
            }
        )
    write_frame(pd.DataFrame(community_seed), SEEDS / "community.csv")
    write_frame(pd.DataFrame({"channel_name": CHANNELS}), SEEDS / "channel.csv")
    write_frame(pd.DataFrame(PLANS), SEEDS / "plan.csv")


def pace_for(community: dict, month: date) -> float:
    base = PACE[community["metro"]]
    if community["community_code"] == "HILLCR":
        base = 2.3
    year_factor = {2024: 1.00, 2025: 0.84, 2026: 0.97}[month.year]
    if community["metro"] == "Houston" and month.year == 2025:
        year_factor *= 0.88
    return base * year_factor * SEASON[month.month]


def cancel_probability(community: dict, month: date) -> float:
    probability = 0.11 if month.year == 2025 else 0.09
    if community["community_code"] == "MISVER" and (month.year, month.month) in {(2025, 3), (2025, 4), (2025, 5)}:
        return 0.45
    return probability


def simulate_homebuilding(rng: np.random.Generator):
    contracts = []
    releases = []
    monthly = []
    seq = 1
    for community in COMMUNITIES:
        if community["asset_class"] != "Single Family":
            continue
        available = int(community["opening_lots_available"])
        released_cum = 0
        history = []
        for month in month_iter(MONTH_START, MONTH_END):
            bom = available
            room = int(community["lot_capacity"]) - int(community["opening_lots_available"]) - released_cum
            lots_released = 0
            if month.month in (1, 4, 7, 10) and room > 0:
                lots_released = int(min(room, community["quarterly_release"]))
                released_cum += lots_released
                available += lots_released
                releases.append(
                    {
                        "community_code": community["community_code"],
                        "entity_code": community["entity_code"],
                        "release_date": date(month.year, month.month, 8),
                        "lots_released": lots_released,
                    }
                )
            target = int(rng.poisson(pace_for(community, month)))
            created = []
            while len(created) < target and available > 0:
                day = int(rng.integers(1, 25))
                contract_date = date(month.year, month.month, day)
                plan = PLANS[int(rng.integers(0, len(PLANS)))]
                year_price = {2024: 1.00, 2025: 0.98, 2026: 1.035}[month.year]
                base_price = money(BASE_PRICE[community["metro"]] * plan["price_mult"] * year_price)
                premium_choices = np.array([0, 5000, 7500, 12000, 15000])
                lot_premium = money(float(rng.choice(premium_choices)))
                incentive_rate = {2024: 0.025, 2025: 0.048, 2026: 0.031}[month.year]
                incentive = money(base_price * incentive_rate * float(rng.uniform(0.65, 1.35)))
                contract_price = money(base_price + lot_premium - incentive)
                lot_cost = money(base_price * 0.195)
                build_rate = {2024: 0.570, 2025: 0.605, 2026: 0.582}[month.year]
                build_cost = money(base_price * build_rate * float(rng.uniform(0.97, 1.03)))
                will_cancel = float(rng.random()) < cancel_probability(community, month)
                start_delay = int(rng.integers(18, 46))
                if will_cancel:
                    cancel_delay = int(rng.integers(14, 70))
                    cancel_date = contract_date + timedelta(days=cancel_delay)
                    close_date = None
                    start_date = contract_date + timedelta(days=start_delay)
                    if start_date >= cancel_date:
                        start_date = None
                else:
                    cancel_date = None
                    cycle = int(np.clip(rng.normal({2024: 142, 2025: 168, 2026: 150}[month.year], 16), 96, 230))
                    close_date = contract_date + timedelta(days=cycle)
                    start_date = contract_date + timedelta(days=start_delay)
                created.append(
                    {
                        "contract_id": f"HB-{community['community_code']}-{seq:05d}",
                        "community_code": community["community_code"],
                        "entity_code": "HB",
                        "metro": community["metro"],
                        "plan_name": plan["plan_name"],
                        "lot_number": f"{community['community_code']}-L{seq:04d}",
                        "contract_date": contract_date,
                        "start_date": start_date,
                        "cancel_date": cancel_date,
                        "close_date": close_date,
                        "base_price": base_price,
                        "lot_premium": lot_premium,
                        "incentive": incentive,
                        "contract_price": contract_price,
                        "lot_cost": lot_cost,
                        "build_cost": build_cost,
                        "salesperson_id": f"SP-{int(rng.integers(1, 13)):02d}",
                        "lead_id": f"LD-{seq:06d}",
                    }
                )
                seq += 1
                available -= 1
            # Cancellations return the lot at month end, so they are not
            # available to sell again until the next month.
            cancels_now = [
                c
                for c in history + created
                if c["cancel_date"] is not None
                and c["cancel_date"].year == month.year
                and c["cancel_date"].month == month.month
            ]
            available += len(cancels_now)
            history.extend(created)
            end = month_end(month)
            backlog = [
                c
                for c in history
                if c["contract_date"] <= end
                and (c["cancel_date"] is None or c["cancel_date"] > end)
                and (c["close_date"] is None or c["close_date"] > end)
            ]
            closings = [c for c in history if c["close_date"] is not None and c["close_date"].year == month.year and c["close_date"].month == month.month]
            starts = [c for c in history if c["start_date"] is not None and c["start_date"].year == month.year and c["start_date"].month == month.month]
            closing_revenue = money(sum(c["contract_price"] for c in closings))
            closing_cost = money(sum(c["lot_cost"] + c["build_cost"] for c in closings))
            monthly.append(
                {
                    "community_code": community["community_code"],
                    "entity_code": "HB",
                    "month_start": month.isoformat(),
                    "lots_available_bom": bom,
                    "lots_released": lots_released,
                    "gross_contracts": len(created),
                    "cancellations": len(cancels_now),
                    "net_contracts": len(created) - len(cancels_now),
                    "closings": len(closings),
                    "starts": len(starts),
                    "closing_revenue": closing_revenue,
                    "closing_cost": closing_cost,
                    "gross_margin_amount": money(closing_revenue - closing_cost),
                    "cycle_time_days_sum": int(sum((c["close_date"] - c["contract_date"]).days for c in closings)),
                    "backlog_homes_eom": len(backlog),
                    "backlog_value_eom": money(sum(c["contract_price"] for c in backlog)),
                    "lots_available_eom": available,
                }
            )
            contracts.extend(created)
    return contracts, releases, monthly


def gl_recognize_month(close_date: date) -> date:
    if close_date.day >= GL_CUTOFF_DAY:
        return add_months(date(close_date.year, close_date.month, 1), 1)
    return date(close_date.year, close_date.month, 1)


def build_home_gl(contracts: list[dict]):
    """Event-dated closings versus GL, with the day-27 cutoff made explicit."""
    actual_rows = []
    bridge = []
    by_gl = {}
    by_event = {}
    shifted_out = {}
    for contract in contracts:
        if contract["close_date"] is None:
            continue
        event_month = date(contract["close_date"].year, contract["close_date"].month, 1)
        if event_month > MONTH_END:
            continue
        revenue = contract["contract_price"]
        cost = money(contract["lot_cost"] + contract["build_cost"])
        by_event.setdefault(event_month, {"revenue": 0.0, "cost": 0.0})
        by_event[event_month]["revenue"] = money(by_event[event_month]["revenue"] + revenue)
        by_event[event_month]["cost"] = money(by_event[event_month]["cost"] + cost)
        recognized = gl_recognize_month(contract["close_date"])
        if recognized != event_month:
            shifted_out.setdefault(event_month, {"revenue": 0.0, "cost": 0.0})
            shifted_out[event_month]["revenue"] = money(shifted_out[event_month]["revenue"] + revenue)
            shifted_out[event_month]["cost"] = money(shifted_out[event_month]["cost"] + cost)
        if recognized <= MONTH_END:
            key = (contract["community_code"], recognized)
            bucket = by_gl.setdefault(key, {"revenue": 0.0, "cost": 0.0})
            bucket["revenue"] = money(bucket["revenue"] + revenue)
            bucket["cost"] = money(bucket["cost"] + cost)
            actual_rows.append(
                {
                    "entity_code": "HB",
                    "community_code": contract["community_code"],
                    "account_code": "4100",
                    "month_start": recognized,
                    "amount": revenue,
                }
            )
            actual_rows.append(
                {
                    "entity_code": "HB",
                    "community_code": contract["community_code"],
                    "account_code": "5100",
                    "month_start": recognized,
                    "amount": cost,
                }
            )
    # Collapse the line-level list. Building it contract-by-contract then
    # aggregating keeps the bridge identical to the postings.
    gl = (
        pd.DataFrame(actual_rows)
        .groupby(["entity_code", "community_code", "account_code", "month_start"], as_index=False)["amount"]
        .sum()
    )
    gl["amount"] = gl["amount"].map(money)
    for month in month_iter(MONTH_START, MONTH_END):
        event_rev = by_event.get(month, {"revenue": 0.0})["revenue"]
        event_cost = by_event.get(month, {"cost": 0.0})["cost"]
        out_rev = shifted_out.get(month, {"revenue": 0.0})["revenue"]
        out_cost = shifted_out.get(month, {"cost": 0.0})["cost"]
        inbound_month = add_months(month, -1)
        in_rev = shifted_out.get(inbound_month, {"revenue": 0.0})["revenue"] if inbound_month >= MONTH_START else 0.0
        in_cost = shifted_out.get(inbound_month, {"cost": 0.0})["cost"] if inbound_month >= MONTH_START else 0.0
        recognized = gl_recognize_month(date(month.year, month.month, GL_CUTOFF_DAY))
        in_transit_rev = out_rev if recognized > MONTH_END else 0.0
        in_transit_cost = out_cost if recognized > MONTH_END else 0.0
        gl_rev = money(event_rev - out_rev + in_rev)
        gl_cost = money(event_cost - out_cost + in_cost)
        bridge.append(
            {
                "month_start": month.isoformat(),
                "event_revenue": money(event_rev),
                "event_cost": money(event_cost),
                "shifted_out_revenue": money(out_rev),
                "shifted_out_cost": money(out_cost),
                "shifted_in_revenue": money(in_rev),
                "shifted_in_cost": money(in_cost),
                "in_transit_revenue": money(in_transit_rev),
                "in_transit_cost": money(in_transit_cost),
                "gl_revenue": gl_rev,
                "gl_cost": gl_cost,
            }
        )
    budget_rows = []
    for community in COMMUNITIES:
        if community["asset_class"] != "Single Family":
            continue
        for month in month_iter(MONTH_START, MONTH_END):
            plan_factor = {2024: 1.00, 2025: 1.02, 2026: 0.98}[month.year]
            plan_price = BASE_PRICE[community["metro"]] * {2024: 1.00, 2025: 1.01, 2026: 1.03}[month.year]
            plan_closings = PACE[community["metro"]] * SEASON[month.month] * plan_factor * 0.86
            if community["community_code"] == "HILLCR":
                plan_closings = 2.1 * SEASON[month.month] * plan_factor
            revenue = money(plan_closings * plan_price)
            cost = money(revenue * 0.78)
            budget_rows.append({"entity_code": "HB", "community_code": community["community_code"], "account_code": "4100", "month_start": month, "amount": revenue})
            budget_rows.append({"entity_code": "HB", "community_code": community["community_code"], "account_code": "5100", "month_start": month, "amount": cost})
            marketing = money(42000 * SEASON[month.month])
            budget_rows.append({"entity_code": "HB", "community_code": community["community_code"], "account_code": "6200", "month_start": month, "amount": marketing})
    return gl, pd.DataFrame(budget_rows), pd.DataFrame(bridge)


def simulate_leasing(rng: np.random.Generator):
    snapshots = []
    events = []
    delinquency = []
    gl_actual = []
    gl_budget = []
    for community in COMMUNITIES:
        if community["entity_code"] != "MC":
            continue
        occupancy = 0.95 if community["asset_class"] == "Multifamily" else 0.93
        for month in month_iter(MONTH_START, MONTH_END):
            occupancy = float(np.clip(occupancy + rng.normal(0, 0.007), 0.87, 0.985))
            if community["community_code"] == "KNOXLF" and date(2025, 8, 1) <= month <= date(2025, 12, 1):
                occupancy = float(np.clip(0.855 + rng.normal(0, 0.008), 0.83, 0.89))
            units = int(community["unit_count"])
            occupied = int(round(units * occupancy))
            occupied = min(units, max(0, occupied))
            growth = {2024: 1.00, 2025: 1.03, 2026: 1.062}[month.year]
            rent = money(community["base_rent"] * growth)
            billed = money(occupied * rent)
            other_income = money(billed * (0.035 if community["asset_class"] == "Multifamily" else 0.02))
            fixed = money(units * rent * (0.20 if community["asset_class"] == "Multifamily" else 0.12))
            variable = money(billed * 0.15)
            opex = money(fixed + variable)
            noi = money(billed + other_income - opex)
            snapshots.append(
                {
                    "community_code": community["community_code"],
                    "entity_code": "MC",
                    "month_start": month,
                    "units_total": units,
                    "units_occupied": occupied,
                    "in_place_rent_per_unit": rent,
                    "billed_rent": billed,
                    "other_income": other_income,
                    "operating_expense": opex,
                    "noi_actual": noi,
                }
            )
            rate = float(np.clip(0.018 + rng.normal(0, 0.003), 0.006, 0.035))
            if community["community_code"] == "KNOXLF" and date(2025, 8, 1) <= month <= date(2026, 1, 1):
                rate = float(np.clip(0.068 + rng.normal(0, 0.004), 0.05, 0.09))
            delinquent = money(billed * rate)
            delinquency.append(
                {
                    "community_code": community["community_code"],
                    "entity_code": "MC",
                    "month_start": month,
                    "billed_rent": billed,
                    "delinquent_balance": delinquent,
                    "delinquent_units": int(round(occupied * min(rate * 3, 0.25))),
                }
            )
            trade = 1.045
            if community["community_code"] == "DOMYRD" and date(2026, 1, 1) <= month <= date(2026, 6, 1):
                trade = 0.97
            if community["asset_class"] == "Retail":
                trade = 1.02
            n_new = int(rng.poisson(units * (0.012 if community["asset_class"] == "Retail" else 0.032)))
            n_renew = int(rng.poisson(units * (0.01 if community["asset_class"] == "Retail" else 0.022)))
            for _ in range(n_new + n_renew):
                prior = rent
                new_rent = money(prior * trade * float(rng.uniform(0.99, 1.01)))
                events.append(
                    {
                        "community_code": community["community_code"],
                        "entity_code": "MC",
                        "event_date": date(month.year, month.month, int(rng.integers(1, 27))),
                        "event_type": "new_lease" if len([e for e in events[-n_new - n_renew :] if e["event_type"] == "new_lease"]) < n_new else "renewal",
                        "prior_rent": prior,
                        "new_rent": new_rent,
                    }
                )
            # The event_type assignment above is order-dependent in a fiddly way.
            # Rebuild the types explicitly for the rows just added.
            just = events[-(n_new + n_renew) :] if (n_new + n_renew) else []
            for index, event in enumerate(just):
                event["event_type"] = "new_lease" if index < n_new else "renewal"
            bud_occ_units = int(round(units * 0.95))
            bud_rent = money(community["base_rent"] * {2024: 1.0, 2025: 1.03, 2026: 1.0609}[month.year])
            bud_billed = money(bud_occ_units * bud_rent)
            bud_other = money(bud_billed * (0.035 if community["asset_class"] == "Multifamily" else 0.02))
            bud_opex = money(bud_billed * 0.37)
            for account, amount in (("4300", bud_billed), ("4400", bud_other), ("6100", bud_opex)):
                gl_budget.append(
                    {
                        "entity_code": "MC",
                        "community_code": community["community_code"],
                        "account_code": account,
                        "month_start": month,
                        "amount": amount,
                    }
                )
            for account, amount in (("4300", billed), ("4400", other_income), ("6100", opex)):
                gl_actual.append(
                    {
                        "entity_code": "MC",
                        "community_code": community["community_code"],
                        "account_code": account,
                        "month_start": month,
                        "amount": amount,
                    }
                )
            interest = money(units * 95)
            gl_actual.append({"entity_code": "MC", "community_code": community["community_code"], "account_code": "7100", "month_start": month, "amount": interest})
            gl_budget.append({"entity_code": "MC", "community_code": community["community_code"], "account_code": "7100", "month_start": month, "amount": interest})
    trade_month = (
        pd.DataFrame(events)
        .assign(month_start=lambda frame: frame["event_date"].map(lambda d: date(d.year, d.month, 1)))
        .groupby(["community_code", "month_start"], as_index=False)
        .agg(
            tradeout_events=("new_rent", "size"),
            tradeout_prior_rent=("prior_rent", "sum"),
            tradeout_new_rent=("new_rent", "sum"),
        )
    )
    trade_month["tradeout_prior_rent"] = trade_month["tradeout_prior_rent"].map(money)
    trade_month["tradeout_new_rent"] = trade_month["tradeout_new_rent"].map(money)
    trade_month["tradeout_delta"] = (trade_month["tradeout_new_rent"] - trade_month["tradeout_prior_rent"]).map(money)
    snap = pd.DataFrame(snapshots).merge(trade_month, on=["community_code", "month_start"], how="left")
    for column in ("tradeout_events", "tradeout_prior_rent", "tradeout_new_rent", "tradeout_delta"):
        snap[column] = snap[column].fillna(0)
    snap["tradeout_events"] = snap["tradeout_events"].astype(int)
    return snap, pd.DataFrame(events), pd.DataFrame(delinquency), pd.DataFrame(gl_actual), pd.DataFrame(gl_budget)


def simulate_land(rng: np.random.Generator):
    rows = []
    actual = []
    budget = []
    for community in COMMUNITIES:
        if community["entity_code"] != "LD":
            continue
        acres = {"WALTRC": 640, "HAYTRC": 480, "COLTRC": 510, "BEXTRC": 390}[community["community_code"]]
        entitled = acres * 0.72
        for month in month_iter(MONTH_START, MONTH_END):
            lots = 0
            if month.month in (3, 6, 9, 12):
                lots = int(community["lot_delivery"] * float(rng.uniform(0.85, 1.15)))
            cost = money(lots * community["cost_per_lot"] + community["monthly_burn"] * float(rng.uniform(0.9, 1.1)))
            transferred = lots  # delivered lots are transferred to the builder the same quarter-end month
            ic_revenue = money(transferred * community["transfer_price"])
            rows.append(
                {
                    "community_code": community["community_code"],
                    "entity_code": "LD",
                    "month_start": month,
                    "acres_owned": acres,
                    "acres_entitled": round(entitled, 2),
                    "lots_delivered": lots,
                    "lots_transferred": transferred,
                    "development_cost": cost,
                    "intercompany_revenue": ic_revenue,
                }
            )
            actual.append({"entity_code": "LD", "community_code": community["community_code"], "account_code": "5210", "month_start": month, "amount": cost})
            actual.append({"entity_code": "LD", "community_code": community["community_code"], "account_code": "4210", "month_start": month, "amount": ic_revenue})
            smooth_lots = community["lot_delivery"] * 4 / 12
            bud_cost = money(smooth_lots * community["cost_per_lot"] + community["monthly_burn"])
            bud_ic = money(smooth_lots * community["transfer_price"])
            budget.append({"entity_code": "LD", "community_code": community["community_code"], "account_code": "5210", "month_start": month, "amount": bud_cost})
            budget.append({"entity_code": "LD", "community_code": community["community_code"], "account_code": "4210", "month_start": month, "amount": bud_ic})
    return pd.DataFrame(rows), pd.DataFrame(actual), pd.DataFrame(budget)


def simulate_leads(rng: np.random.Generator, contracts: list[dict]):
    weekly_contracts: dict[tuple, int] = {}
    for contract in contracts:
        week = contract["contract_date"] - timedelta(days=contract["contract_date"].weekday())
        if week > PARTIAL_WEEK_END:
            continue
        key = (contract["community_code"], week)
        weekly_contracts[key] = weekly_contracts.get(key, 0) + 1
    rows = []
    week = date(2024, 1, 1)
    while week <= PARTIAL_WEEK_END:
        for community in COMMUNITIES:
            if community["entity_code"] != "HB":
                continue
            gross = weekly_contracts.get((community["community_code"], week), 0)
            leads = int(gross * float(rng.uniform(9, 14)) + rng.poisson(5))
            traffic = int(round(leads * float(rng.uniform(0.38, 0.55))))
            if community["community_code"] == "WSBURY" and date(2026, 3, 1) <= week <= date(2026, 3, 31):
                leads = int(round(leads * 1.8 + 18))
                traffic = int(round(traffic * 2.6 + 12))
            shares = np.array([0.42, 0.24, 0.22, 0.12])
            counts = rng.multinomial(leads, shares) if leads else np.zeros(4, dtype=int)
            traffic_counts = rng.multinomial(traffic, shares) if traffic else np.zeros(4, dtype=int)
            for channel, lead_n, traffic_n in zip(CHANNELS, counts, traffic_counts):
                rows.append(
                    {
                        "community_code": community["community_code"],
                        "entity_code": "HB",
                        "week_start": week,
                        "channel": channel,
                        "leads": int(lead_n),
                        "traffic": int(traffic_n),
                    }
                )
        week += timedelta(days=7)
    return pd.DataFrame(rows)


def format_date(rng: np.random.Generator, value: date | None) -> str:
    if value is None:
        return ""
    roll = float(rng.random())
    if roll < 0.7:
        return value.isoformat()
    if roll < 0.9:
        return f"{value.month:02d}/{value.day:02d}/{value.year:04d}"
    return f"{value.year:04d}{value.month:02d}{value.day:02d}"


def pick_alias(rng: np.random.Generator, mapping: dict, code: str) -> str:
    choices = mapping[code]
    return str(rng.choice(np.array(choices)))


def status_label(rng: np.random.Generator, contract: dict) -> str:
    if contract["cancel_date"] is not None:
        key = "cancelled"
    elif contract["close_date"] is not None and contract["close_date"] <= AS_OF:
        key = "closed"
    else:
        key = "backlog"
    choices = STATUS_ALIASES[key]
    return str(rng.choice(np.array(choices)))


def mess_contracts(rng: np.random.Generator, contracts: list[dict]):
    rows = []
    row_id = 1
    correction_ids = set()
    # 8% receive an earlier, wrong version. The later row is the truth.
    for contract in contracts:
        if float(rng.random()) < 0.08:
            correction_ids.add(contract["contract_id"])
    exact_dup_ids = set()
    for contract in contracts:
        if float(rng.random()) < 0.03:
            exact_dup_ids.add(contract["contract_id"])

    def emit(contract, extract_ts, incentive, status, batch):
        nonlocal row_id
        rows.append(
            {
                "source_row_id": row_id,
                "extract_batch_id": batch,
                "extract_ts": extract_ts,
                "contract_id": contract["contract_id"],
                "entity_code_raw": pick_alias(rng, ENTITY_ALIASES, contract["entity_code"]),
                "community_code_raw": pick_alias(rng, COMMUNITY_ALIASES, contract["community_code"]),
                "lot_number": contract["lot_number"],
                "plan_name": contract["plan_name"],
                "contract_date_raw": format_date(rng, contract["contract_date"]),
                "start_date_raw": format_date(rng, contract["start_date"]),
                "cancel_date_raw": format_date(rng, contract["cancel_date"]),
                "close_date_raw": format_date(rng, contract["close_date"]),
                "status_raw": status,
                "base_price": contract["base_price"],
                "lot_premium": contract["lot_premium"],
                "incentive_amount": incentive if float(rng.random()) < 0.5 else -incentive,
                "incentive_convention": "POSITIVE_DISCOUNT" if incentive >= 0 else "SIGNED",
                "lot_cost": contract["lot_cost"],
                "build_cost": contract["build_cost"],
                "salesperson_id": contract["salesperson_id"],
                "lead_id": contract["lead_id"],
            }
        )
        # Convention follows the sign actually written.
        rows[-1]["incentive_convention"] = "SIGNED" if rows[-1]["incentive_amount"] < 0 else "POSITIVE_DISCOUNT"
        row_id += 1

    late_ids = {c["contract_id"] for c in contracts if c["contract_date"] < date(2025, 6, 1) and float(rng.random()) < 0.02}

    for contract in contracts:
        truth_incentive = contract["incentive"]
        if contract["contract_id"] in correction_ids:
            emit(
                contract,
                "2026-11-15T06:00:00",
                money(truth_incentive + 500),
                status_label(rng, contract),
                "BATCH-2026-11-15",
            )
        batch = "BATCH-LATE-2026-03" if contract["contract_id"] in late_ids else "BATCH-2026-12-01"
        emit(contract, "2026-12-01T06:00:00", truth_incentive, status_label(rng, contract), batch)
        if contract["contract_id"] in exact_dup_ids:
            emit(contract, "2026-12-01T06:00:00", truth_incentive, rows[-1]["status_raw"], batch)

    # Unmapped community. These stay out of the control totals and the GL.
    for index in range(ORPHAN_CONTRACTS):
        contract_date = date(2025, (index % 9) + 1, 10)
        rows.append(
            {
                "source_row_id": row_id,
                "extract_batch_id": "BATCH-2026-12-01",
                "extract_ts": "2026-12-01T06:00:00",
                "contract_id": f"HB-ORPHAN-{index + 1:03d}",
                "entity_code_raw": "HB",
                "community_code_raw": ORPHAN_COMMUNITY,
                "lot_number": f"ZZ-L{index + 1:03d}",
                "plan_name": "Blanco",
                "contract_date_raw": contract_date.isoformat(),
                "start_date_raw": "",
                "cancel_date_raw": "",
                "close_date_raw": (contract_date + timedelta(days=140)).isoformat(),
                "status_raw": "Closed",
                "base_price": 400000,
                "lot_premium": 0,
                "incentive_amount": 8000,
                "incentive_convention": "POSITIVE_DISCOUNT",
                "lot_cost": 78000,
                "build_cost": 230000,
                "salesperson_id": "SP-01",
                "lead_id": f"LD-ORPH-{index + 1:03d}",
            }
        )
        row_id += 1

    # Cancel date after close date. Quarantined. Not in controls.
    for index in range(CANCEL_AFTER_CLOSE_CONTRACTS):
        contract_date = date(2025, 5, 4 + index)
        close_date = contract_date + timedelta(days=120)
        rows.append(
            {
                "source_row_id": row_id,
                "extract_batch_id": "BATCH-2026-12-01",
                "extract_ts": "2026-12-01T06:00:00",
                "contract_id": f"HB-BADLIFE-{index + 1:03d}",
                "entity_code_raw": "MRP-HB",
                "community_code_raw": "OAKCRK",
                "lot_number": f"BAD-L{index + 1:03d}",
                "plan_name": "Ada",
                "contract_date_raw": contract_date.isoformat(),
                "start_date_raw": (contract_date + timedelta(days=20)).isoformat(),
                "cancel_date_raw": (close_date + timedelta(days=15)).isoformat(),
                "close_date_raw": close_date.isoformat(),
                "status_raw": "Closed",
                "base_price": 390000,
                "lot_premium": 5000,
                "incentive_amount": 10000,
                "incentive_convention": "POSITIVE_DISCOUNT",
                "lot_cost": 76000,
                "build_cost": 220000,
                "salesperson_id": "SP-02",
                "lead_id": f"LD-BAD-{index + 1:03d}",
            }
        )
        row_id += 1

    stats = {
        "accepted_contracts": len(contracts),
        "earlier_wrong_versions": len(correction_ids),
        "exact_duplicate_rows": len(exact_dup_ids),
        "orphan_contracts": ORPHAN_CONTRACTS,
        "cancel_after_close_contracts": CANCEL_AFTER_CLOSE_CONTRACTS,
        "late_batch_contracts": len(late_ids),
        "source_rows": len(rows),
    }
    return pd.DataFrame(rows), stats


def _date_col(frame: pd.DataFrame, column: str) -> pd.Series:
    return frame[column].map(lambda v: v.isoformat() if isinstance(v, date) else v)


def generate(root_raw: Path | None = None, root_control: Path | None = None) -> dict:
    rng = np.random.default_rng(SEED)
    write_seeds()
    raw = root_raw or RAW
    control = root_control or CONTROL
    raw.mkdir(parents=True, exist_ok=True)
    control.mkdir(parents=True, exist_ok=True)

    contracts, releases, monthly = simulate_homebuilding(rng)
    contract_extract, defect_stats = mess_contracts(rng, contracts)
    gl_home, budget_home, bridge = build_home_gl(contracts)
    leasing_snap, lease_events, delinquency, gl_mc, budget_mc = simulate_leasing(rng)
    land, gl_land, budget_land = simulate_land(rng)
    leads = simulate_leads(rng, contracts)

    # Marketing GL is a simple posting so the chart of accounts is populated.
    # It is not reconciled to an invoice ledger.
    lead_month = leads.copy()
    lead_month["month_start"] = lead_month["week_start"].map(lambda d: date(d.year, d.month, 1))
    marketing = (
        lead_month.groupby(["community_code", "month_start"], as_index=False)[["leads", "traffic"]]
        .sum()
    )
    marketing_gl = []
    for record in marketing.to_dict(orient="records"):
        marketing_gl.append(
            {
                "entity_code": "HB",
                "community_code": record["community_code"],
                "account_code": "6200",
                "month_start": record["month_start"],
                "amount": money(record["leads"] * 75 + record["traffic"] * 40),
            }
        )

    gl_actual = pd.concat([gl_home, gl_mc, gl_land, pd.DataFrame(marketing_gl)], ignore_index=True)
    gl_budget = pd.concat([budget_home, budget_mc, budget_land], ignore_index=True)

    # Apply the known scale defect on a copy of the budget extract only.
    budget_extract = gl_budget.copy()
    defect_mask = (
        (budget_extract["community_code"] == BUDGET_SCALE_DEFECT["community_code"])
        & (budget_extract["account_code"] == BUDGET_SCALE_DEFECT["account_code"])
        & (budget_extract["month_start"].map(lambda d: d.isoformat()) == BUDGET_SCALE_DEFECT["month"])
    )
    if int(defect_mask.sum()) != 1:
        raise RuntimeError("Budget scale defect did not match exactly one budget row.")
    true_budget_amount = money(float(budget_extract.loc[defect_mask, "amount"].iloc[0]))
    budget_extract.loc[defect_mask, "amount"] = money(true_budget_amount / 1000.0)

    release_extract = pd.DataFrame(releases)
    rng_dates = np.random.default_rng(SEED + 1)

    def mess_entity_community(frame: pd.DataFrame) -> pd.DataFrame:
        out = frame.copy()
        out["entity_code_raw"] = [pick_alias(rng_dates, ENTITY_ALIASES, code) for code in out["entity_code"]]
        out["community_code_raw"] = [pick_alias(rng_dates, COMMUNITY_ALIASES, code) for code in out["community_code"]]
        return out

    releases_out = mess_entity_community(release_extract)
    releases_out.insert(0, "source_row_id", np.arange(1, len(releases_out) + 1))
    releases_out["release_date_raw"] = [format_date(rng_dates, d) for d in releases_out["release_date"]]
    releases_out["extract_batch_id"] = "BATCH-2026-12-01"
    releases_out = releases_out[
        ["source_row_id", "extract_batch_id", "entity_code_raw", "community_code_raw", "release_date_raw", "lots_released"]
    ]

    def add_ids(frame: pd.DataFrame, date_columns: list[str]) -> pd.DataFrame:
        out = mess_entity_community(frame)
        out.insert(0, "source_row_id", np.arange(1, len(out) + 1))
        out["extract_batch_id"] = "BATCH-2026-12-01"
        out["extract_ts"] = "2026-12-01T06:00:00"
        for column in date_columns:
            raw_name = column if column.endswith("_raw") else f"{column}_raw" if not column.endswith("month_start") else "month_start_raw"
            if column == "month_start":
                out["month_start_raw"] = [format_date(rng_dates, d) for d in out[column]]
            elif column == "event_date":
                out["event_date_raw"] = [format_date(rng_dates, d) for d in out[column]]
            elif column == "week_start":
                out["week_start_raw"] = [format_date(rng_dates, d) for d in out[column]]
        return out

    snap_out = add_ids(leasing_snap.drop(columns=[c for c in leasing_snap.columns if c.startswith("tradeout") or c == "noi_actual"]), ["month_start"])
    # One earlier, wrong occupancy snapshot. Dedup must keep the later truth.
    bad = snap_out[snap_out["community_code"] == "SAGEWD"].copy()
    bad = bad[bad["month_start"].map(lambda d: isinstance(d, date) and d == date(2025, 6, 1))]
    bad_row = bad.iloc[0].copy()
    bad_row["source_row_id"] = int(snap_out["source_row_id"].max()) + 1
    bad_row["extract_ts"] = "2026-11-01T06:00:00"
    bad_row["units_occupied"] = max(0, int(bad_row["units_occupied"]) - 40)
    snap_out = pd.concat([snap_out, pd.DataFrame([bad_row])], ignore_index=True)

    events_out = add_ids(lease_events, ["event_date"])
    delinq_out = add_ids(delinquency, ["month_start"])
    leads_out = add_ids(leads, ["week_start"])
    land_out = add_ids(land, ["month_start"])

    def gl_out(frame: pd.DataFrame) -> pd.DataFrame:
        out = add_ids(frame, ["month_start"])
        keep = [
            "source_row_id",
            "extract_batch_id",
            "extract_ts",
            "entity_code_raw",
            "community_code_raw",
            "account_code",
            "month_start_raw",
            "amount",
        ]
        return out[keep]

    actual_out = gl_out(gl_actual)
    budget_out = gl_out(budget_extract)

    # Drop helper date objects before writing source files.
    def source_ready(frame: pd.DataFrame, drop: list[str]) -> pd.DataFrame:
        return frame.drop(columns=[c for c in drop if c in frame.columns])

    snap_write = source_ready(
        snap_out,
        ["community_code", "entity_code", "month_start"],
    )
    events_write = source_ready(events_out, ["community_code", "entity_code", "event_date"])
    delinq_write = source_ready(delinq_out, ["community_code", "entity_code", "month_start"])
    leads_write = source_ready(leads_out, ["community_code", "entity_code", "week_start"])
    land_write = source_ready(land_out, ["community_code", "entity_code", "month_start"])

    write_frame(contract_extract, raw / "src_contract.csv")
    write_frame(releases_out, raw / "src_lot_release.csv")
    write_frame(snap_write, raw / "src_rent_snapshot.csv")
    write_frame(events_write, raw / "src_lease_event.csv")
    write_frame(delinq_write, raw / "src_delinquency.csv")
    write_frame(leads_write, raw / "src_lead_week.csv")
    write_frame(land_write, raw / "src_land_month.csv")
    write_frame(actual_out, raw / "src_gl_actual.csv")
    write_frame(budget_out, raw / "src_gl_budget.csv")

    control_month = pd.DataFrame(monthly)
    write_frame(control_month, control / "homebuilding_month.csv")
    write_frame(bridge, control / "home_gl_bridge.csv")
    leasing_control = leasing_snap.merge(
        delinquency[["community_code", "month_start", "delinquent_balance", "delinquent_units"]],
        on=["community_code", "month_start"],
        how="left",
    )
    leasing_control["month_start"] = leasing_control["month_start"].map(lambda d: d.isoformat())
    write_frame(leasing_control, control / "leasing_month.csv")
    land_control = land.copy()
    land_control["month_start"] = land_control["month_start"].map(lambda d: d.isoformat())
    write_frame(land_control, control / "land_month.csv")
    # True budget, before the scale defect, is the control. The mart should
    # match it except the defective cell, which is nulled rather than repaired.
    budget_control = gl_budget.copy()
    budget_control["month_start"] = budget_control["month_start"].map(lambda d: d.isoformat())
    write_frame(budget_control, control / "gl_budget_true.csv")
    actual_control = gl_actual.copy()
    actual_control["month_start"] = actual_control["month_start"].map(lambda d: d.isoformat())
    write_frame(actual_control, control / "gl_actual.csv")

    batch_rows = []
    for path in sorted(raw.glob("src_*.csv")):
        # Count data rows, not the header.
        with path.open() as handle:
            rows_n = sum(1 for _ in handle) - 1
        batch_rows.append({"table_name": path.stem, "row_count": rows_n, "extract_batch_id": "BATCH-2026-12-01"})
    write_frame(pd.DataFrame(batch_rows), raw / "src_batch_control.csv")

    manifest = {
        "company": COMPANY,
        "seed": SEED,
        "as_of": AS_OF.isoformat(),
        "gl_cutoff_day": GL_CUTOFF_DAY,
        "defects": defect_stats,
        "budget_scale_defect": {**BUDGET_SCALE_DEFECT, "true_amount": true_budget_amount, "stored_amount": money(true_budget_amount / 1000.0)},
        "rent_snapshot_bad_earlier_row": {"community_code": "SAGEWD", "month_start": "2025-06-01", "units_occupied_delta": -40},
        "batch_control": batch_rows,
        "notes": [
            "Control totals are computed from the clean simulation, before source-file defects.",
            "The contract extract keeps the clean version as the latest extract_ts.",
            "December 2026 GL is not in the extract. Closings on or after the cutoff in November 2026 are in transit.",
        ],
    }
    (raw / "_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (control / "_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


if __name__ == "__main__":
    print(json.dumps(generate(), indent=2))
