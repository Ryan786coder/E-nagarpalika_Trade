import frappe
from frappe.utils import flt, cint
from frappe.query_builder import DocType
from frappe.query_builder.functions import Sum
import frappe, json
from frappe.utils.pdf import get_pdf
from frappe import _
from frappe import render_template
from datetime import datetime, timedelta
from sewerage_connection.utils.print_utils import get_logo_base64
from trade_license.utils.common import (
    trade_log_error, get_logo, get_address_from_registration_no, get_address_from_application,certificate_exists,
	generate_certificate_pdf, download_collection_receipt, get_trade_values, create_demand_settlement_record)
from erpnext.accounts.utils import get_fiscal_year
from frappe.utils import format_date
from trade_license.utils.cashdesk_calculation import demand_details_trade_id


@frappe.whitelist()
def get_data_ledger_print(page=1, page_size=10, from_amount=0, to_amount=0, update_all=False, **kwargs):

    page = int(page or 1)
    page_size = int(page_size or 10)
    start = (page - 1) * page_size

    from_amount = float(from_amount or 0)
    to_amount = float(to_amount or 0)

    ulb = kwargs.get("ulb")
    if not ulb:
        frappe.throw(_("Please select ULB before proceeding."))

    applied_filters = preprocess_filters(kwargs)
    applied_filters["ulb"] = ulb
    applied_filters["status"] = ["!=", "Permanent Freeze"]

    # allowed fields to prevent SQL errors
    allowed_filters = [
        "name",
        "ward",
        "zone",
        "firm_name",
        "mobile",
        "owner_name",
        "application_no"
    ]

    conditions = []
    values = {
        "ulb": ulb,
        "start": start,
        "page_size": page_size
    }

    for key, value in applied_filters.items():

        if key == "ulb":
            continue

        if key not in allowed_filters and key != "status":
            continue

        if isinstance(value, list):

            operator = value[0]

            if operator == "in":
                conditions.append(f"tlm.{key} IN %({key})s")
                values[key] = tuple(value[1])

            elif operator == "!=":
                conditions.append(f"tlm.{key} != %({key})s")
                values[key] = value[1]

        else:
            conditions.append(f"tlm.{key} = %({key})s")
            values[key] = value

    where_conditions = " AND ".join(conditions)

    if where_conditions:
        where_conditions = "AND " + where_conditions

    # Balance filtering
    balance_expr = "COALESCE(td.total_demand,0) - COALESCE(tc.total_collection,0)"

    amount_condition = f"{balance_expr} > 0"

    if from_amount and to_amount:
        amount_condition = f"{balance_expr} BETWEEN {from_amount} AND {to_amount}"
    elif from_amount:
        amount_condition = f"{balance_expr} >= {from_amount}"
    elif to_amount:
        amount_condition = f"{balance_expr} <= {to_amount}"

    # Main Query
    query = f"""
        SELECT
            tlm.name,
            tlm.application_no,
            tlm.owner_name,
            tlm.firm_name,
            tlm.application_date,
            tlm.mobile,
            COALESCE(td.total_demand,0) as total_demand,
            COALESCE(tc.total_collection,0) as total_collection,
            COALESCE(td.total_demand,0) - COALESCE(tc.total_collection,0) as balance

        FROM `tabTrade License Master` tlm

        LEFT JOIN (
            SELECT
                trade_license,
                SUM(demand_amount) as total_demand
            FROM `tabTrade Demand`
            WHERE deleted = 0
            GROUP BY trade_license
        ) td ON td.trade_license = tlm.name

        LEFT JOIN (
            SELECT
                registration_no,
                SUM(total_paid) as total_collection
            FROM `tabTrade Collection`
            WHERE deleted = 0
            GROUP BY registration_no
        ) tc ON tc.registration_no = tlm.name

        WHERE
            tlm.ulb = %(ulb)s
            AND tlm.status != 'Permanent Freeze'
            {where_conditions}
            AND {amount_condition}

        LIMIT %(start)s, %(page_size)s
        """

    data = frappe.db.sql(query, values, as_dict=True)

    # Count Query for pagination
    count_query = f"""
        SELECT COUNT(*) as total
        FROM `tabTrade License Master` tlm

        LEFT JOIN (
            SELECT
                trade_license,
                SUM(demand_amount) as total_demand
            FROM `tabTrade Demand`
            WHERE deleted = 0
            GROUP BY trade_license
        ) td ON td.trade_license = tlm.name

        LEFT JOIN (
            SELECT
                registration_no,
                SUM(total_paid) as total_collection
            FROM `tabTrade Collection`
            WHERE deleted = 0
            GROUP BY registration_no
        ) tc ON tc.registration_no = tlm.name

        WHERE
            tlm.ulb = %(ulb)s
            AND tlm.status != 'Permanent Freeze'
            {where_conditions}

        AND {amount_condition}
    """

    count_result = frappe.db.sql(count_query, values, as_dict=True)

    total_count = count_result[0]["total"] if count_result else 0

    return {
        "data": data,
        "total_count": total_count
    }
    
        
def preprocess_filters(kwargs):
    """Cleans up and processes input filters."""
    applied_filters = frappe.parse_json(kwargs)
    applied_filters.pop("cmd", None)
    
    trade_id = applied_filters.get("name", "")
    trade_ids = (
        [w.strip() for w in trade_id.split(",") if w.strip()] if trade_id else []
    )

    if trade_ids:
        applied_filters["name"] = ["in", trade_ids]
    else:
        applied_filters.pop("name", None)

    return {
        k: v
        for k, v in applied_filters.items()
        if k == "name" or v not in [None, "", [], "0"]
    }
    

@frappe.whitelist()
def generate_ledger_pdf(document_ids, language=None, ulb=None):
    """Generate and download a ledger PDF for the selected trade license based on registration number."""
    try:
        if language:
            frappe.local.lang = language

        if isinstance(document_ids, str):
            document_ids = json.loads(document_ids)
            
        first_doc = document_ids[0] if isinstance(document_ids, list) else document_ids
        registration_no = first_doc.get("name")
        if not registration_no:
            frappe.throw(_("No registration number provided to generate the PDF."))

        data = frappe.parse_json(document_ids)
        if not data:
            frappe.throw(_("No data received from frontend."))
        item_table = frappe.get_all( 'Trade License Master',{"name": registration_no},"*")
        if not item_table:
            frappe.throw(_("No Trade License found for the registration number {0}.").format(registration_no))

        frappe.local.lang = language.lower() if language and language.lower() in ["en", "hi"] else "en"
        ledger_data = demand_details_trade_id(registration_no)
        trade_items = frappe.get_all(
            "Trade Item",
            filters={"parent": ["in", registration_no], "item_code": ["!=", ""]},
            fields=["parent", "item_code", "description"]
        )

        seen = set()
        item_map = []
        for item in trade_items:
            key = (item["parent"], item["item_code"])
            if item["item_code"] and key not in seen:
                seen.add(key)
                code_desc = f"{item['item_code']}-{item.get('description') or ''}"
                item_map.append(code_desc)

        result = ", ".join(item_map)
        item_table = item_table[0]
        registration_date = format_date(item_table.creation,"dd-mm-yyyy")
        application_date = format_date(item_table.application_date,"dd-mm-yyyy")
        ulb_code =item_table.ulb
        ulb_name = frappe.db.get_value("ULB", {"name": ulb_code}, "ulb_name") or ulb_code
        data['ulb_name'] =  ulb_code+" - "+ulb_name    
        ward_value = frappe.db.get_value("Ward", {"name": item_table.ward}, "ward_name") or item_table.ward
        zone_value = frappe.db.get_value("Zone", {"name": item_table.zone}, "zone_name") or item_table.zone
        data["registration_no"] = registration_no
        data['ward'] = ward_value
        data['zone'] = zone_value
        data['consumer_name'] = item_table.owner_name
        data['mobile'] = item_table.mobile
        data['old_registration_no'] = item_table.old_registration_no
        data['application_date'] = application_date
        data['registration_date'] = str(registration_date)	
        data['consumer_address'] = str(get_address_from_registration_no(registration_no))
        data['item_map'] = result
        logo_url = get_logo(ulb_code)
        template_data = {"doc": data ,"ledger_table": ledger_data , "logo_photo":logo_url }

        html = frappe.render_template(
            f"trade_license/templates/pdf_template/mass_ledger_print.html",
            {"template_data": template_data},
        )
        pdf = get_pdf(html)
        if not pdf:
            frappe.throw(_("PDF could not be generated. Please check your data or template."))

        filename = f"trade_license_receipt_{registration_no}_{frappe.local.lang}.pdf"
        frappe.local.response.update({
            "filename": filename,
            "filecontent": pdf,
            "type": "download",
            "content_type": "application/pdf",
        })

    except Exception as e:
        trade_log_error("Receipt PDF Generation Error", frappe.get_traceback(),trade_id=registration_no)
        frappe.throw(_("An error occurred while generating the PDF. Please try again."))

    
def filter_on_from_and_to_amount(total_amount, from_amount, to_amount, amount_status):
    amount_status = False
    if from_amount and to_amount:
        amount_status = from_amount <= total_amount <= to_amount
    elif from_amount:
        amount_status = from_amount <= total_amount
    elif to_amount:
        amount_status = total_amount <= to_amount
    return amount_status