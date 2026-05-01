import frappe
from frappe.utils import flt
from frappe import _
from frappe.utils.pdf import get_pdf
from datetime import datetime
from frappe.utils.xlsxutils import make_xlsx
from frappe.query_builder import DocType
from pypika.terms import Case
from pypika.functions import Sum, Coalesce
import frappe
from erpnext.accounts.utils import get_fiscal_year
from frappe.utils import today
from frappe.query_builder import functions as fn
from frappe.query_builder.functions import Count
from functools import reduce
from frappe.query_builder import DocType
from pypika.terms import CustomFunction



@frappe.whitelist()
def search_report(
    from_date, 
    to_date,
    for_pdf=False,
    for_excel=False,
):
    fiscal_years = get_fiscal_year(today(), as_dict=True)
    assessment_year = fiscal_years.get("name")
    credit = DocType("Trade Collection")
    Demand = DocType("Trade Demand")
    SewMaster = DocType("Trade License Master")
    
    fiscal_years = get_fiscal_year(today(), as_dict=True)
    assessment_year = fiscal_years.get("name")
    
    
    # Dynamic filters
    credit_conditions = []
    demand_conditions = []
    sewerage_conditions = []
    cash_desk_conditions = []
    
    if from_date and to_date:
        credit_conditions.append(
            (credit.posting_date.between(from_date, to_date))
        )
        credit_conditions.append(credit.deleted == 0)
        
        demand_conditions.append(
            (Demand.posting_date.between(from_date, to_date))
        )
        demand_conditions.append(Demand.deleted == 0)
        
        
     
    cash_desk_collections = get_collection(credit, credit_conditions, cash_desk_conditions, from_date, to_date, assessment_year)
    demands = get_demands(Demand, demand_conditions, from_date, to_date, assessment_year)
    connections = get_connection_count(SewMaster, sewerage_conditions)
    
    # Prepare summary
    summary_data = {}
    
    # Aggregate connections by ULB
    for conn in connections:
        key = conn.get('ulb', '-')
        if key not in summary_data:
            summary_data[key] = {
                "zone": conn.get("zone", "-"),
                "ulb": conn.get("ulb", "-"),
                "total_connection": 0,
                "demand": 0.0,
                "current_year_demand": 0.0,
                "arrear_year_demand": 0.0,
                "collection": 0.0,
                "current_year_collection": 0.0,
                "arrear_year_collection": 0.0,
            }
        summary_data[key]["total_connection"] += conn.get("total_connection", 0)

    # Aggregate demands by ULB
    for demand in demands:
        key = demand.get('ulb', '-')
        if key not in summary_data:
            summary_data[key] = {
                "zone": demand.get("zone", "-"),
                "ulb": demand.get("ulb", "-"),
                "total_connection": 0,
                "demand": 0.0,
                "current_year_demand": 0.0,
                "arrear_year_demand": 0.0,
                "collection": 0.0,
                "current_year_collection": 0.0,
                "arrear_year_collection": 0.0,
            }
        summary_data[key]["demand"] += demand.get("demand", 0.0)
        summary_data[key]["current_year_demand"] += demand.get("current_year_demand", 0.0)
        summary_data[key]["arrear_year_demand"] += demand.get("arrear_year_demand", 0.0)

    # Aggregate collections by ULB
    for collection in cash_desk_collections:
        key = collection.get('ulb', '-')
        if key not in summary_data:
            summary_data[key] = {
                "zone": collection.get("zone", "-"),
                "ulb": collection.get("ulb", "-"),
                "total_connection": 0,
                "demand": 0.0,
                "current_year_demand": 0.0,
                "arrear_year_demand": 0.0,
                "collection": 0.0,
                "current_year_collection": 0.0,
                "arrear_year_collection": 0.0,
            }
        summary_data[key]["collection"] += collection.get("collection", 0.0)
        summary_data[key]["current_year_collection"] += collection.get("current_year_collection", 0.0)
        summary_data[key]["arrear_year_collection"] += collection.get("arrear_year_collection", 0.0)
    
    # Prepare final result
    summary_results = []
    total_demand = total_collection = total_connections = total_current_year_demand = (
        total_arrear_year_demand
    ) = total_current_year_collection = total_arrear_year_collection = 0
    
    for row in summary_data.values():
        demand_val = row.get("demand", 0)
        current_year_demand = row.get("current_year_demand", 0)
        arrear_year_demand = row.get("arrear_year_demand", 0)
        collection_val = row.get("collection", 0)
        current_year_collection = row.get("current_year_collection", 0)
        arrear_year_collection = row.get("arrear_year_collection", 0)
        connection_val = row.get("total_connection", 0)
        percentage = (collection_val / demand_val * 100) if demand_val else 0
        total_demand += demand_val
        total_current_year_demand += current_year_demand
        total_arrear_year_demand += arrear_year_demand
        total_collection += collection_val
        total_current_year_collection += current_year_collection
        total_arrear_year_collection += arrear_year_collection
        total_connections += connection_val
        ulb_name = frappe.get_value("ULB", row["ulb"], "ulb_name") or row["ulb"]
   
        
        summary_results.append(
            {
                "zone": row["zone"],
                "ulb_code": row["ulb"],
                "ulb": ulb_name,
                "total_connection": connection_val,
                "demand": demand_val,
                "current_year_demand": current_year_demand,
                "arrear_year_demand": arrear_year_demand,
                "collection": collection_val,
                "current_year_collection": current_year_collection,
                "arrear_year_collection": arrear_year_collection,
                "percentage": percentage,
            }
        )
    
    total_row = {
        "ulb_code": "Total",
        "ulb": "",
        "total_connection": total_connections,
        "current_year_demand": total_current_year_demand,
        "arrear_year_demand": total_arrear_year_demand,
        "demand": total_demand,
        "collection": total_collection,
        "current_year_collection": total_current_year_collection,
        "arrear_year_collection": total_arrear_year_collection,
        "percentage": (
            (total_collection / total_demand * 100) if total_demand else 0
        ),
    }

    # Sort by ulb name
    summary_results.sort(key=lambda x: x.get("ulb", ""))
    
    # Append total row at the end
    summary_results.append(total_row)

    if for_excel:
        return generate_excel(
            summary_results, "Demand Vs Collection Summary", "collection_summary"
        )

    if for_pdf:
        return generate_pdf(
            summary_results,
            assessment_year,
            from_date,
            to_date,
            "Trade Demand Vs Collection Summary",
            "collection_summary",
        )

    return {
        "summary": summary_results,
    }



def get_collection(Credit, credit_conditions, cash_desk_conditions, from_date, to_date, assessment_year):
    
    credit_conditions_filtered = credit_conditions + [Credit.posting_date.between(from_date, to_date)]
    
    TradeLicense = frappe.qb.DocType("Trade License Master")
    TradeCollection = frappe.qb.DocType("Trade Collection")
    
    subquery = (
        frappe.qb.from_(TradeLicense)
        .select(TradeLicense.name)
    )
    
    credit_query = (
        frappe.qb.from_(Credit)
        .select(
            fn.Sum(
                Case()
                .when(Credit.assessment_year == assessment_year, Credit.total_paid)
                .else_(0)
            ).as_("current_year_collection"),
            fn.Sum(
                Case()
                .when(Credit.assessment_year != assessment_year, Credit.total_paid)
                .else_(0)
            ).as_("arrear_year_collection"),
            Credit.assessment_year,
            fn.Sum(Credit.total_paid).as_("collection"),
            fn.Coalesce(Credit.zone, "-").as_("zone"),
            fn.Coalesce(Credit.ulb, "-").as_("ulb"),
            fn.Coalesce(Credit.ward, "-").as_("ward"),
        )
        .where(reduce(lambda a, b: a & b, credit_conditions_filtered))
        .where(TradeCollection.registration_no.isin(subquery))
        .groupby(Credit.ulb)
    ).run(as_dict=True)
    
    
    
    fiscal_years = get_fiscal_year(today(), as_dict=True)
    assessment_year = fiscal_years.get("name")
   
    

    # Assuming these are imported or defined elsewhere:
    # CashDesk, get_fiscal_year, custom cash_desk_conditions, CustomFunction

    # Get current assessment year string (like '2024-25')
    fiscal_years = get_fiscal_year(today(), as_dict=True)
    assessment_year = fiscal_years.get("name")

    # Build assessment year dynamically from creation date
    assessment_year_case = Case() \
        .when(
            fn.Function("MONTH", Credit.posting_date) >= 4,
            fn.Function(
                "CONCAT",
                fn.Function("YEAR", Credit.posting_date),
                "-",
                fn.Function("RIGHT", fn.Function("YEAR", Credit.posting_date) + 1, 2)
            )
        ) \
        .else_(
            fn.Function(
                "CONCAT",
                fn.Function("YEAR", Credit.posting_date) - 1,
                "-",
                fn.Function("RIGHT", fn.Function("YEAR", Credit.posting_date), 2)
            )
        )



    
    # Combine results - depends on how you want to aggregate or merge them
    combined = credit_query 
    
    return combined



def get_demands(Demand, demand_conditions, from_date, to_date, assessment_year):
    demand_query = (
        frappe.qb.from_(Demand)
        .select(
            fn.Sum(
                Case()
                .when(Demand.assessment_year == assessment_year, Demand.demand_amount)
                .else_(0)
            ).as_("current_year_demand"),
            fn.Sum(
                Case()
                .when(Demand.assessment_year != assessment_year, Demand.demand_amount)
                .else_(0)
            ).as_("arrear_year_demand"),
            Demand.assessment_year,
            fn.Sum(Demand.demand_amount).as_("demand"),
            fn.Coalesce(Demand.zone, "-").as_("zone"),
            fn.Coalesce(Demand.ulb, "-").as_("ulb"),  # Add ulb
            fn.Coalesce(Demand.ward, "-").as_("ward"),
        )
        .where(reduce(lambda a, b: a & b, demand_conditions))
        .groupby(Demand.ulb)  # Group by ulb 
    )
    return demand_query.run(as_dict=True)



def get_connection_count(SewMaster, sewerage_conditions):
    if sewerage_conditions:
        # Only use reduce if there are conditions in the list
        where_clause = reduce(lambda a, b: a & b, sewerage_conditions)
        connection_query = (
            frappe.qb.from_(SewMaster)
            .select(
                Count(SewMaster.name).as_("total_connection"),
                fn.Coalesce(SewMaster.ulb, "-").as_("ulb"),   # Add ulb
                Coalesce(SewMaster.ward, "-").as_("ward"),
            )
            .where(where_clause)  # Apply the where clause only if there are conditions
            .groupby(SewMaster.ulb)  # Group by ulb 
        )
    else:
        # If no conditions, just select without where
        connection_query = (
            frappe.qb.from_(SewMaster)
            .select(
                Count(SewMaster.name).as_("total_connection"),
                fn.Coalesce(SewMaster.ulb, "-").as_("ulb"),   # Add ulb
                Coalesce(SewMaster.ward, "-").as_("ward"),
            )
            .groupby(SewMaster.ulb)  # Group by ulb 
        )

    return connection_query.run(as_dict=True)




@frappe.whitelist()
def get_ward_wise_transactions(
    page=1, page_size=20, for_excel=False, for_pdf=False, **filters
):
    from frappe.query_builder import DocType
    from pypika.terms import CustomFunction

    page = int(page)
    page_size = int(page_size)
    start = 0 if for_excel or for_pdf else (page - 1) * page_size

    fiscal_years = get_fiscal_year(today(), as_dict=True)
    assessment_year = fiscal_years.get("name")

    SewerageTax = DocType("Trade Cash Desk")

    query = (
        frappe.qb.from_(SewerageTax)
        .select(
            SewerageTax.name,
            SewerageTax.ulb,
            SewerageTax.ward_id,
            SewerageTax.ward,
            SewerageTax.zone,
            SewerageTax.creation,
            SewerageTax.total_payable,
            SewerageTax.payment_received,
            SewerageTax.partial_payment,
            SewerageTax.cash,
            SewerageTax.cheque,
            SewerageTax.pos,
            SewerageTax.upi,
            SewerageTax.owner,
            SewerageTax.payment_status,
        )
        .where(SewerageTax.bill_canceled == 0)
        .where(SewerageTax.payment_status == "Completed")
        .where(SewerageTax.ulb == filters["ulb_no"])
    )


    from_date = filters.get("from_date")
    to_date = filters.get("to_date")

    if from_date and to_date:
        query = query.where(SewerageTax.creation.between(from_date, to_date))
    elif from_date:
        query = query.where(SewerageTax.creation >= from_date)
    elif to_date:
        query = query.where(SewerageTax.creation <= to_date)

    if not (for_excel or for_pdf):
        query = query.limit(page_size).offset(start)

    records = frappe.db.sql(query.get_sql(), as_dict=True)

    # Post-processing
    collection_type_map = {
        "cash": "Cash",
        "cheque": "Cheque",
        "pos": "POS",
        "upi": "UPI",
    }

    for record in records:
        record["creation"] = record["creation"].strftime("%d-%m-%Y")

        if record["partial_payment"]:
            record["total_payable"] = record["payment_received"]

        if record["cheque"]:
            status = frappe.db.get_value(
                "Sewerage Cheque Payment",
                {"source_id": record["name"]},
                "status"
            )
            if status == "Pending":
                record["payment_status"] = "Pending Waiting for Approval"
            elif status == "Rejected":
                record["payment_status"] = "Rejected"
            else:
                record["payment_status"] = "Completed"
        else:
            record["payment_status"] = "Completed"

        record["collection_type"] = next(
            (v for k, v in collection_type_map.items() if record.get(k) == 1), None
        )

    total_results = len(records)

    if for_excel:
        return generate_excel(records, "Sewerage ULB Wise Transactions", "ward_transactions")

    if for_pdf:
        return generate_pdf(
            records,
            assessment_year,
            from_date,
            to_date,
            "Trade ULB Wise Transactions",
            "ward_transactions",
        )

    return {"results": records, "total_results": min(total_results, 500)}


def generate_excel(results, report_title, type_of_report):
    data = []

    if results and type_of_report == "collection_summary":
        headers = [
            _("ULB"),
            #_("Total Connection"),
            #_("Current Year Demand"),
            #_("Arrear Year Demand"),
            _("Total Demand"),
            #_("Current Year Collection"),
            #_("Arrear Year Collection"),
            _("Total Collection"),
            #_("Percentage"),
        ]
        for result in results:
            data.append(
                [
                    result.get("ulb"),
                    #result.get("total_connection"),
                    #result.get("current_year_demand"),
                    #result.get("arrear_year_demand"),
                    result.get("demand"),
                    #result.get("current_year_collection"),
                    #result.get("arrear_year_collection"),
                    result.get("collection"),
                    #result.get("percentage"),
                ]
            )
    elif results and type_of_report == "ward_transactions":
        headers = [
            _("ULB"),
            _("Transaction ID"),
            _("Ward"),
            _("Zone"),
            _("Total Payable"),
            _("Collection Type"),
            _("Payment Status"),
            _("Collected_By"),
            _("Collected On"),
        ]
        for result in results:
            data.append(
                [
                    result.get("ulb"),
                    result.get("name"),
                    result.get("ward"),
                    result.get("zone"),
                    result.get("total_payable"),
                    result.get("collection_type"),
                    result.get("payment_status"),
                    result.get("owner"),
                    result.get("creation"),
                ]
            )

    xlsx_file = make_xlsx(
        [headers] + data, report_title or _("Trade Demand Vs Collection Report")
    )
    frappe.local.response.filename = "DemandVsCollection.xlsx"
    frappe.local.response.filecontent = xlsx_file.getvalue()
    frappe.local.response.type = "download"
    return frappe.local.response


def generate_pdf(results, assessment_year, from_date, to_date, report_title, title):
    html_content = frappe.render_template(
        "trade_license/templates/pdf_template/state_demand_collect_report.html",
        {
            "transactions": results,
            "assessment_year": assessment_year,
            "from_date": from_date,
            "to_date": to_date,
            "title": title,
            "report_title": report_title,
        },
    )

    pdf = get_pdf(html_content, {"orientation": "Landscape"})
    frappe.local.response.filename = f"{report_title}.pdf"
    frappe.local.response.filecontent = pdf
    frappe.local.response.type = "download"
    return frappe.local.response
