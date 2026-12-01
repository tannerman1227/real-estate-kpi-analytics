"""Static reference data for the fictional company and the warehouse rules.

Mesquite Range Partners is invented. None of these communities, amounts, or
events are a real company's records.
"""

from datetime import date

SEED = 1227
AS_OF = date(2026, 11, 30)
MONTH_START = date(2024, 1, 1)
MONTH_END = date(2026, 11, 1)  # last fact month
# Closings dated on this day of the month or later are recognized in the next
# GL month. November 2026 postings that roll into December are in transit
# because December books are not in the extract.
GL_CUTOFF_DAY = 27
PARTIAL_WEEK_END = date(2026, 11, 23)  # last full Monday-start week

COMPANY = "Mesquite Range Partners"

ENTITIES = [
    {"entity_code": "HB", "entity_name": "Mesquite Range Homebuilding", "division": "Homebuilding"},
    {"entity_code": "LD", "entity_name": "Mesquite Range Land", "division": "Land"},
    {"entity_code": "MC", "entity_name": "Mesquite Range Living", "division": "Multifamily and Commercial"},
]

ENTITY_ALIASES = {
    "HB": ["HB", "MRP-HB", "HOMEBUILDING", "hb"],
    "LD": ["LD", "MRP-LD", "LAND"],
    "MC": ["MC", "MRP-MC", "LIVING", "MULTIFAMILY"],
}

# opening_lots is the unsold released inventory on the morning of 2024-01-01.
# lot_capacity is the total lot program, including lots already released.
COMMUNITIES = [
    {"community_code": "OAKCRK", "community_name": "Oak Creek", "entity_code": "HB", "metro": "Houston", "city": "Katy", "asset_class": "Single Family", "opening_lots_available": 62, "lot_capacity": 220, "unit_count": 0, "quarterly_release": 24, "base_rent": 0},
    {"community_code": "PINHOL", "community_name": "Pine Hollow", "entity_code": "HB", "metro": "Houston", "city": "Cypress", "asset_class": "Single Family", "opening_lots_available": 54, "lot_capacity": 190, "unit_count": 0, "quarterly_release": 20, "base_rent": 0},
    {"community_code": "WSBURY", "community_name": "Westbury Trails", "entity_code": "HB", "metro": "Houston", "city": "Richmond", "asset_class": "Single Family", "opening_lots_available": 70, "lot_capacity": 250, "unit_count": 0, "quarterly_release": 26, "base_rent": 0},
    {"community_code": "MESRDG", "community_name": "Mesa Ridge", "entity_code": "HB", "metro": "Dallas", "city": "McKinney", "asset_class": "Single Family", "opening_lots_available": 48, "lot_capacity": 180, "unit_count": 0, "quarterly_release": 18, "base_rent": 0},
    {"community_code": "CLRFORK", "community_name": "Clearfork Crossing", "entity_code": "HB", "metro": "Dallas", "city": "Fort Worth", "asset_class": "Single Family", "opening_lots_available": 44, "lot_capacity": 160, "unit_count": 0, "quarterly_release": 16, "base_rent": 0},
    {"community_code": "BARTON", "community_name": "Barton Glen", "entity_code": "HB", "metro": "Austin", "city": "Austin", "asset_class": "Single Family", "opening_lots_available": 40, "lot_capacity": 140, "unit_count": 0, "quarterly_release": 14, "base_rent": 0},
    {"community_code": "HILLCR", "community_name": "Hill Country Reserve", "entity_code": "HB", "metro": "Austin", "city": "Dripping Springs", "asset_class": "Single Family", "opening_lots_available": 26, "lot_capacity": 72, "unit_count": 0, "quarterly_release": 8, "base_rent": 0},
    {"community_code": "MISVER", "community_name": "Mission Verde", "entity_code": "HB", "metro": "San Antonio", "city": "San Antonio", "asset_class": "Single Family", "opening_lots_available": 58, "lot_capacity": 200, "unit_count": 0, "quarterly_release": 18, "base_rent": 0},
    {"community_code": "WALTRC", "community_name": "Waller County Tract", "entity_code": "LD", "metro": "Houston", "city": "Waller", "asset_class": "Land", "opening_lots_available": 0, "lot_capacity": 0, "unit_count": 0, "quarterly_release": 0, "base_rent": 0, "lot_delivery": 36, "cost_per_lot": 42000, "monthly_burn": 180000, "transfer_price": 78000},
    {"community_code": "HAYTRC", "community_name": "Hays County Tract", "entity_code": "LD", "metro": "Austin", "city": "Kyle", "asset_class": "Land", "opening_lots_available": 0, "lot_capacity": 0, "unit_count": 0, "quarterly_release": 0, "base_rent": 0, "lot_delivery": 28, "cost_per_lot": 51000, "monthly_burn": 150000, "transfer_price": 92000},
    {"community_code": "COLTRC", "community_name": "Collin County Tract", "entity_code": "LD", "metro": "Dallas", "city": "Anna", "asset_class": "Land", "opening_lots_available": 0, "lot_capacity": 0, "unit_count": 0, "quarterly_release": 0, "base_rent": 0, "lot_delivery": 30, "cost_per_lot": 46000, "monthly_burn": 140000, "transfer_price": 85000},
    {"community_code": "BEXTRC", "community_name": "Bexar County Tract", "entity_code": "LD", "metro": "San Antonio", "city": "New Braunfels", "asset_class": "Land", "opening_lots_available": 0, "lot_capacity": 0, "unit_count": 0, "quarterly_release": 0, "base_rent": 0, "lot_delivery": 24, "cost_per_lot": 39000, "monthly_burn": 110000, "transfer_price": 70000},
    {"community_code": "SAGEWD", "community_name": "Sagewood Apartments", "entity_code": "MC", "metro": "Houston", "city": "Houston", "asset_class": "Multifamily", "opening_lots_available": 0, "lot_capacity": 0, "unit_count": 248, "quarterly_release": 0, "base_rent": 1540},
    {"community_code": "BAYBND", "community_name": "Bayou Bend Flats", "entity_code": "MC", "metro": "Houston", "city": "Houston", "asset_class": "Multifamily", "opening_lots_available": 0, "lot_capacity": 0, "unit_count": 186, "quarterly_release": 0, "base_rent": 1710},
    {"community_code": "KNOXLF", "community_name": "Knox Street Lofts", "entity_code": "MC", "metro": "Dallas", "city": "Dallas", "asset_class": "Multifamily", "opening_lots_available": 0, "lot_capacity": 0, "unit_count": 164, "quarterly_release": 0, "base_rent": 1985},
    {"community_code": "DOMYRD", "community_name": "Domain Yard", "entity_code": "MC", "metro": "Austin", "city": "Austin", "asset_class": "Multifamily", "opening_lots_available": 0, "lot_capacity": 0, "unit_count": 212, "quarterly_release": 0, "base_rent": 1860},
    {"community_code": "PEARL", "community_name": "Pearl District Flats", "entity_code": "MC", "metro": "San Antonio", "city": "San Antonio", "asset_class": "Multifamily", "opening_lots_available": 0, "lot_capacity": 0, "unit_count": 142, "quarterly_release": 0, "base_rent": 1490},
    {"community_code": "WSHOPS", "community_name": "Westheimer Shoppes", "entity_code": "MC", "metro": "Houston", "city": "Houston", "asset_class": "Retail", "opening_lots_available": 0, "lot_capacity": 0, "unit_count": 22, "quarterly_release": 0, "base_rent": 4200},
]

COMMUNITY_ALIASES = {
    "OAKCRK": ["OAKCRK", "OAK-CRK", "oakcrk"],
    "PINHOL": ["PINHOL", "PINE-HOLLOW"],
    "WSBURY": ["WSBURY", "WESTBURY"],
    "MESRDG": ["MESRDG", "MESA-RDG"],
    "CLRFORK": ["CLRFORK", "CLEARFORK"],
    "BARTON": ["BARTON", "BARTON-GLEN"],
    "HILLCR": ["HILLCR", "HILL-CR"],
    "MISVER": ["MISVER", "MISSION-VERDE"],
    "WALTRC": ["WALTRC", "WALLER"],
    "HAYTRC": ["HAYTRC", "HAYS"],
    "COLTRC": ["COLTRC", "COLLIN"],
    "BEXTRC": ["BEXTRC", "BEXAR"],
    "SAGEWD": ["SAGEWD", "SAGEWOOD"],
    "BAYBND": ["BAYBND", "BAYOU-BEND"],
    "KNOXLF": ["KNOXLF", "KNOX"],
    "DOMYRD": ["DOMYRD", "DOMAIN-YARD"],
    "PEARL": ["PEARL", "PEARL-FLATS"],
    "WSHOPS": ["WSHOPS", "WESTHEIMER"],
}

STATUS_ALIASES = {
    "closed": ["Closed", "CLOSED", "C", "Settled"],
    "cancelled": ["Cancelled", "Canceled", "X"],
    "backlog": ["Backlog", "Under Contract", "UC", "Pending"],
}

ACCOUNTS = [
    {"account_code": "4100", "account_name": "Home closing revenue", "statement_line": "Revenue", "sign_for_noi": 0, "consolidation": "external", "kpi_group": "home_revenue"},
    {"account_code": "4210", "account_name": "Intercompany lot transfers", "statement_line": "Revenue", "sign_for_noi": 0, "consolidation": "intercompany", "kpi_group": "intercompany"},
    {"account_code": "4300", "account_name": "Rental revenue", "statement_line": "Revenue", "sign_for_noi": 1, "consolidation": "external", "kpi_group": "noi"},
    {"account_code": "4400", "account_name": "Other property income", "statement_line": "Revenue", "sign_for_noi": 1, "consolidation": "external", "kpi_group": "noi"},
    {"account_code": "5100", "account_name": "Cost of home closings", "statement_line": "COGS", "sign_for_noi": 0, "consolidation": "external", "kpi_group": "home_cogs"},
    {"account_code": "5210", "account_name": "Land development cost", "statement_line": "COGS", "sign_for_noi": 0, "consolidation": "external", "kpi_group": "land_cost"},
    {"account_code": "6100", "account_name": "Property operating expense", "statement_line": "Operating expense", "sign_for_noi": -1, "consolidation": "external", "kpi_group": "noi"},
    {"account_code": "6200", "account_name": "Marketing expense", "statement_line": "Operating expense", "sign_for_noi": 0, "consolidation": "external", "kpi_group": "marketing"},
    {"account_code": "7100", "account_name": "Interest expense", "statement_line": "Below NOI", "sign_for_noi": 0, "consolidation": "external", "kpi_group": "interest"},
]

CHANNELS = ["Online", "Broker", "Onsite", "Referral"]

PLANS = [
    {"plan_name": "Ada", "sqft": 1680, "beds": 3, "price_mult": 0.90},
    {"plan_name": "Blanco", "sqft": 2140, "beds": 3, "price_mult": 1.00},
    {"plan_name": "Comal", "sqft": 2580, "beds": 4, "price_mult": 1.14},
    {"plan_name": "Devine", "sqft": 3120, "beds": 4, "price_mult": 1.30},
]

BASE_PRICE = {"Houston": 415000, "Dallas": 485000, "Austin": 540000, "San Antonio": 370000}
PACE = {"Houston": 4.6, "Dallas": 4.0, "Austin": 3.4, "San Antonio": 3.7}
SEASON = {1: 0.72, 2: 0.84, 3: 1.12, 4: 1.28, 5: 1.34, 6: 1.22, 7: 1.16, 8: 1.08, 9: 0.98, 10: 0.92, 11: 0.78, 12: 0.68}

# The Knox Street rental-revenue budget for this month is stored in thousands
# in the source extract. Staging nulls it instead of imputing a correction.
BUDGET_SCALE_DEFECT = {"community_code": "KNOXLF", "account_code": "4300", "month": "2025-04-01"}

ORPHAN_COMMUNITY = "ZZUNK"
ORPHAN_CONTRACTS = 12
CANCEL_AFTER_CLOSE_CONTRACTS = 2

ROLES = {
    "executive": "All divisions and all governed KPIs.",
    "finance_partner": "All divisions and all governed KPIs, including margin and NOI.",
    "homebuilding_director": "Homebuilding entity only. No leasing NOI, occupancy, delinquency, or trade-out.",
    "leasing_manager": "Multifamily and commercial entity only. No homebuilding margin, backlog, absorption, or sales pace.",
    "marketing_analyst": "Homebuilding and living entities. Funnel and occupancy only. No margin, NOI, backlog value, or delinquency.",
}

METROS = {
    "houston": "Houston",
    "dallas": "Dallas",
    "dfw": "Dallas",
    "austin": "Austin",
    "san antonio": "San Antonio",
}


def _unique_upper(rows: list[dict], key: str) -> list[dict]:
    """One row per case-insensitive source code.

    The staging join matches on UPPER(TRIM(source)). Keeping both ``HB`` and
    ``hb`` would fan every homebuilding row out twice.
    """
    seen = set()
    unique = []
    for row in rows:
        token = row[key].upper().strip()
        if token in seen:
            continue
        seen.add(token)
        updated = dict(row)
        updated[key] = token
        unique.append(updated)
    return unique


def entity_crosswalk_rows():
    rows = []
    for code, aliases in ENTITY_ALIASES.items():
        for alias in aliases:
            rows.append({"source_code": alias, "entity_code": code})
    return _unique_upper(rows, "source_code")


def community_crosswalk_rows():
    rows = []
    for code, aliases in COMMUNITY_ALIASES.items():
        for alias in aliases:
            rows.append({"source_code": alias, "community_code": code})
    return _unique_upper(rows, "source_code")


def status_crosswalk_rows():
    rows = []
    for status, aliases in STATUS_ALIASES.items():
        for alias in aliases:
            rows.append({"source_code": alias, "status_code": status})
    return _unique_upper(rows, "source_code")
