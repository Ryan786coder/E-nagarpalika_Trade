import frappe
from frappe import _
from erpnext.accounts.utils import get_fiscal_year

def demand_details_trade_id11(trade_id):
    demand_details = frappe.get_list(
        'Trade Demand',
        filters={"trade_license": trade_id},
        fields=[
            "demand_type",
            "demand_amount",
            "cleared",
            "assessment_year"
        ]
    )
    demand_amounts = {
        "F": "item_fees",  	# Item Fees
        "G": "service_charge",  	# Service Charge
        "FF":"form_fees", 	# Form Fees
        "P": "penalty_arrear",   	#Penalty Arrear
        "PV":"penalty",		#penalty 
        "IF": "infrastructure_fees"		#Infrastructure Fees	
    }
    assessment_year_wise_values = {}
    combined_demand_details = []
    for demand in demand_details:
        year = demand["assessment_year"]
        demand_type = demand["demand_type"]
        field = demand_amounts.get(demand_type)

        if not field:
            continue  # skip unknown types

        if year not in assessment_year_wise_values:
            assessment_year_wise_values[year] = {
                "item_fees": 0.0,
                "service_charge": 0.0,
                "form_fees": 0.0,
                "penalty": 0.0,
                "arrear_amount": 0.0,
                "advance_amount": 0.0,
                "total_paid": 0.0,
                "grand_total": 0.0,
                "assessment_year": year
            }
        amount = demand["demand_amount"]
        assessment_year_wise_values[year][field] += amount
        assessment_year_wise_values[year]["grand_total"] += amount
        
        if demand["cleared"] and field in ["item_fees", "service_charge", "form_fees", "penalty","penalty_arrear"]:
            assessment_year_wise_values[year]["total_paid"] += amount

    combined_demand_details = sorted(
        list(assessment_year_wise_values.values()),
        key=lambda x: int(x["assessment_year"].split("-")[0])
    )
    return combined_demand_details


def demand_details_trade_id(trade_id):
    # 1. Fetch demand data
    demand_details = frappe.get_all(
        'Trade Demand',
        filters={
            "deleted": 0
        },
        or_filters=[
            ["trade_license", "=", trade_id],
            ["reference_document", "=", frappe.db.get_value("Trade License Master",trade_id,"application_no")]
        ],
        fields=[
            "demand_type",
            "demand_amount",
            "cleared",
            "assessment_year"
        ]
    )

    # 2. Fetch trade collection per assessment year
    collection_entries = frappe.get_all(
        'Trade Collection',
        filters={"registration_no": trade_id,"deleted":0,"collection_modified":0,"collection_status":"Completed"},
        fields=["name","assessment_year", "total_paid","advance_amount"]
    )


    # 3. Prepare collection mapping per year
    collection_map = {}
    advance_map = {}
    for entry in collection_entries:
        year = entry["assessment_year"]
        amount = entry["total_paid"] or 0.0
        advance_map[year] = advance_map.get(year, 0.0) + (entry.get("advance_amount") or 0.0)
        collection_map[year] = collection_map.get(year, 0.0) + amount

    # 4. Demand Type Mapping
    demand_amounts = {
        "F": "item_fees",
        "G": "service_charge",
        "FF": "form_fees",
        "P": "penalty_arrear",
        "PV": "penalty",
        "IF": "infrastructure_fees"
    }

    # 5. Process demand into year-wise structure
    all_years = set()
    all_years.update([d["assessment_year"] for d in demand_details])
    all_years.update(collection_map.keys())

    assessment_year_wise_values = {}
    for year in all_years:
        assessment_year_wise_values[year] = {
            "item_fees": 0.0,
            "service_charge": 0.0,
            "form_fees": 0.0,
            "penalty": 0.0,
            "infrastructure_fees":0.0,
            "penalty_arrear": 0.0,
            "arrear_amount": 0.0,
            "advance_amount": 0.0,
            "total_paid": collection_map.get(year, 0.0),
            "grand_total": 0.0,
            "assessment_year": year
        }

    for demand in demand_details:
        year = demand["assessment_year"]
        demand_type = demand["demand_type"]
        field = demand_amounts.get(demand_type)

        if not field:
            continue
        if year not in assessment_year_wise_values:
            assessment_year_wise_values[year] = {
                "item_fees": 0.0,
                "service_charge": 0.0,
                "form_fees": 0.0,
                "penalty": 0.0,
                "infrastructure_fees":0.0,
                "penalty_arrear": 0.0,
                "arrear_amount": 0.0,
                "advance_amount": 0.0,
                "total_paid": 0.0,  # will be overwritten
                "grand_total": 0.0,
                "assessment_year": year
            }

        amount = demand["demand_amount"]
        assessment_year_wise_values[year][field] += amount
        assessment_year_wise_values[year]["grand_total"] += amount
    # 6. Overwrite total_paid from collection_map
    for year in assessment_year_wise_values:
        assessment_year_wise_values[year]["total_paid"] = collection_map.get(year, 0.0)
        assessment_year_wise_values[year]["advance_amount"] += advance_map.get(year, 0.0)
    sorted_years = sorted(
        [y for y in assessment_year_wise_values.keys() if y and "-" in y and y.split("-")[0].strip().isdigit()],
        key=lambda y: int(y.split("-")[0])
    )

    for idx, year in enumerate(sorted_years[:-1]):  # skip last year (no next year to carry into)
        current = assessment_year_wise_values[year]
        next_year = sorted_years[idx + 1]
        unpaid = current["grand_total"] - current["total_paid"]
        current["balance_due"] = unpaid

        if unpaid > 0:
            assessment_year_wise_values[next_year]["arrear_amount"] += unpaid
            assessment_year_wise_values[next_year]["grand_total"] += unpaid
        elif unpaid < 0:
            # Carry forward advance (negative unpaid means overpaid)
            assessment_year_wise_values[next_year]["advance_amount"] += abs(unpaid)
            assessment_year_wise_values[next_year]["grand_total"] -= abs(unpaid)

    # 7. Convert to list and sort
    combined_demand_details = [assessment_year_wise_values[year] for year in sorted_years]
    for entry in combined_demand_details:
        entry["penalty"] = entry.get("penalty", 0.0) + entry.get("penalty_arrear", 0.0)
        entry.pop("penalty_arrear", None)
    return combined_demand_details

def check_for_pending_demands(registration_no=None):
    if not registration_no:
        frappe.throw("Trade License ID missing")
    # from trade_license.utils.common import get_trade_demand_amount_for_clearing
    trade_application = frappe.db.get_value("Trade License Master", registration_no, "application_no")
    application_demand_amount = 0
    registration_demand_amount = 0

    if trade_application:
        result = frappe.get_list(
            "Trade Demand",
            filters={
                "reference_document": ["in", [trade_application]],
                "demand_modified": 0,
                "deleted":0,
                "cleared":0
            },
            fields=["sum(demand_amount) as demand_amount"]
        )
        if result and result[0].get("demand_amount") is not None:
            application_demand_amount = result[0]["demand_amount"]

    if registration_no:
        result = frappe.get_list(
            "Trade Demand",
            filters={
                "trade_license": ["in", [registration_no]],
                "demand_modified": 0,
                "deleted":0,
                "cleared":0
            },
            fields=["sum(demand_amount) as demand_amount"]
        )
        if result and result[0].get("demand_amount") is not None:
            registration_demand_amount = result[0]["demand_amount"]

    total_demand_amount = (application_demand_amount or 0) + (registration_demand_amount or 0)
    return True if total_demand_amount >  0 else False