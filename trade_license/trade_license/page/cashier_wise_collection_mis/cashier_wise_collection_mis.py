from datetime import datetime
import frappe
from frappe.utils.jinja import render_template
from frappe.utils.pdf import get_pdf
from trade_license.utils.common import fetch_address_details, get_items_from_registration_number ,get_logo
from decimal import Decimal, ROUND_HALF_UP
from frappe.utils import (
    now_datetime,
    format_datetime
)


@frappe.whitelist()
def trade_cashier_collection_details(page=1, page_size=20,
    for_cash=False, for_cheque=False, for_pos=False,
    for_excel=False, for_pdf=False, user=None, **filters):

    page, page_size = int(page), int(page_size)

    if isinstance(filters, str):
        filters = frappe.parse_json(filters)

    where_conditions = [
        "tc.collection_status = 'Completed'",
        "tc.deleted = 0",
        "tc.payment_mode IN ('Cash','NetBanking','Cheque','POS','NEFT','RTGS','DD')"
    ]
    values = []

    if filters.get("ulb"):
        where_conditions.append("tc.ulb = %s")
        values.append(filters.get("ulb"))

    if filters.get("from_date") and filters.get("to_date"):
        where_conditions.append("tc.posting_date BETWEEN %s AND %s")
        values.extend([filters["from_date"], filters["to_date"]])

    if user:
        where_conditions.append("tc.owner = %s")
        values.append(user)

    # Filter Trade License Master by Ward / Zone
    license_filters = {}
    if filters.get("ward"):
        license_filters["ward"] = filters.get("ward")
    if filters.get("zone"):
        license_filters["zone"] = filters.get("zone")

    filtered_license_nos = []
    if license_filters:
        filtered_license_nos = frappe.get_all(
            "Trade License Master",
            filters=license_filters,
            pluck="name"
        )
        if not filtered_license_nos:
            return {"results": [], "total_by_mode": {}, "arrear_total_by_mode": {}}
        where_conditions.append("tc.registration_no IN %s")
        values.append(tuple(filtered_license_nos))

    where_clause = " AND ".join(where_conditions)

   
    collection_details = frappe.db.sql(f"""
        SELECT
            tc.name,
            tcd.name as cashdesk_id,
            tcd.remark as cashdesk_remark,
            tc.remark as collection_remark,
            tcd.consumer_address as cashdesk_consumer_address,
            tc.consumer_address as collection_consumer_address,
            tc.owner,
            tc.transaction_date,
            tc.upi_transaction_no,
            tc.upi_bank,
            tc.trade_type,
            tc.cheque_no,
            tc.posting_date,
            tc.cheque_date,
            tc.cheque_clearance_date,
            tc.cheque_issued_bank,
            tc.pos_reference_no,
            tc.last_4_digits_of_card,
            tc.pos_bank_name as collection_pos_bank_name,
            tcd.organization_name as cashdesk_pos_bank_name,
            tc.organization_name,        
            tc.registration_no,
            tc.assessment_year,
            u.full_name AS owner_full_name,
            u.email AS owner_email,
            tcd.neft_payment_details,
            tcd.neft_ref_number,
            tcd.neft_account_holder_name,
            tcd.neft_bank_name,
            tcd.rtgs_payment_details,
            tcd.rtgs_ref_number,
            tcd.rtgs_account_holder_name,
            tcd.rtgs_bank_name,
            tcd.dd_number,
            tcd.dd_date,
            tcd.dd_bank,
            tcd.dd_branch,
            tcd.dd_applicant_name,
            tcd.dd_payee_name,
            tcd.katta_receipt_date,
            tcd.katta_receipt_no,
            tcd.katta_book_no,
            SUM(tc.item_fees) AS item_fees,
            SUM(tc.service_charge) AS service_charge,
            SUM(tc.penalty) AS penalty,
            SUM(tc.form_fees) AS form_fees,
            SUM(tc.total_paid) AS total_paid,
            MAX(tc.payment_mode) AS payment_mode,
            MAX(tc.is_katta_payment) AS is_katta_payment,
            MAX(tc.is_first_collection) AS is_first_collection
        FROM `tabTrade Collection` tc
        LEFT JOIN `tabUser` u ON tc.owner = u.name
        LEFT JOIN `tabTrade Cash Desk` tcd
        ON tc.cashdesk_id = tcd.name
        WHERE {where_clause}
        GROUP BY tc.assessment_year, tc.registration_no
        ORDER BY tc.registration_no, tc.assessment_year DESC
    """, values, as_dict=True)

    if not collection_details:
        return {"results": [], "total_by_mode": {}, "arrear_total_by_mode": {}}

   
    registration_nos = list(set([d["registration_no"] for d in collection_details if d["registration_no"]]))

    item_map = {}
    if registration_nos:
        trade_items = frappe.get_all(
            "Trade Item",
            filters={"parent": ["in", registration_nos]},
            fields=["parent", "item_code", "description"]
        )
        for item in trade_items:
            parent = item["parent"]
            item_code = item.get("item_code") or ""
            item_name = item.get("description") or ""
            if item_code and item_name:
                formatted = f"{item_code}-{item_name}"
            elif item_code:
                formatted = item_code
            else:
                formatted = item_name
            item_map.setdefault(parent, []).append(formatted)

    for key in item_map:
        item_map[key] = ", ".join(item_map[key])

    license_data = {}
    if registration_nos:
        licenses = frappe.get_all(
            "Trade License Master",
            filters={"name": ["in", registration_nos]},
            fields=["name", "firm_name", "owner_name", "mobile", "ward", "zone"]
        )
        license_data = {l["name"]: l for l in licenses}

   
    ward_ids = list(set([l["ward"] for l in license_data.values() if l.get("ward")]))
    zone_ids = list(set([l["zone"] for l in license_data.values() if l.get("zone")]))

    ward_map = {w["name"]: w["ward_name"] for w in frappe.get_all("Ward", filters={"name": ["in", ward_ids]}, fields=["name", "ward_name"])} if ward_ids else {}
    zone_map = {z["name"]: z["zone_name"] for z in frappe.get_all("Zone", filters={"name": ["in", zone_ids]}, fields=["name", "zone_name"])} if zone_ids else {}

   
    payment_modes = ["Cash","Cheque","POS","NetBanking","NEFT","RTGS","DD","Katta"]
    def init_totals():
        return {"total_paid": 0, "item_fees": 0, "service_charge": 0, "penalty": 0, "form_fees": 0, "arrear_amount": 0}

    total_by_mode = {mode: init_totals() for mode in payment_modes}
    arrear_total_by_mode = {mode: {"item_fees": 0, "service_charge": 0, "penalty": 0, "form_fees": 0} for mode in payment_modes}

    
    filtered_collection = []
    collection_type_map = {

                "F": "item_fees",

                "G": "service_charge",

                "P": "penalty",

                "PV": "penalty",

                "FF": "form_fees"

            }

    for row in collection_details:
        license_info = license_data.get(row["registration_no"])
        if not license_info:
            continue

        remark_value = item_map.get(row["registration_no"], "")
        row.update({
            "firm_name": license_info.get("firm_name"),
            "firm_owner": license_info.get("owner_name"),
            "mobile": license_info.get("mobile"),
            "ward": ward_map.get(license_info.get("ward")),
            "zone": zone_map.get(license_info.get("zone")),
            "description": remark_value,
            "trade_type": "New Application" if row.get("is_first_collection") == 1 else "Renewal",
            "consumer_address": row.cashdesk_consumer_address or row.collection_consumer_address,
            "remark": row.cashdesk_remark or row.collection_remark,
            "pos_bank_name": row.cashdesk_pos_bank_name or row.collection_pos_bank_name
        })
        
        
        mode_key = "Katta" if row.get("is_katta_payment") else row.get("payment_mode")
        if not mode_key:
            continue

        total_by_mode[mode_key]["item_fees"] += float(row.get("item_fees") or 0)
        total_by_mode[mode_key]["service_charge"] += float(row.get("service_charge") or 0)
        total_by_mode[mode_key]["penalty"] += float(row.get("penalty") or 0)
        total_by_mode[mode_key]["form_fees"] += float(row.get("form_fees") or 0)
        total_by_mode[mode_key]["total_paid"] += float(row.get("total_paid") or 0)
        
       
         # Arrear handling (shared for both normal and arrear-only cases)

        if mode_key and row.get("cashdesk_id"):

            arrear_entries = frappe.get_all(
                "Trade Cashdesk Arrear",
                filters={"parent": row.get("cashdesk_id")},
                fields=["demand_type", "demand_amount"]
            )

            for arrear in arrear_entries:

                fee_type = collection_type_map.get(
                    (arrear.get("demand_type") or "").upper()
                )

                if fee_type:
                    amount = float(arrear.get("demand_amount") or 0)
                    arrear_total_by_mode[mode_key][fee_type] += amount



        filtered_collection.append(row)
    
    return {
        "results": filtered_collection,
        "total_by_mode": total_by_mode,
        "arrear_total_by_mode": arrear_total_by_mode
    }





@frappe.whitelist()
def download_pdf_files_cashier(user_id,transactions,type,from_date,to_date, total_sum, ulb, amount_total_by_mode, arrear_total_by_mode):
    report_pdf = generate_pdf(transactions,type,user_id,from_date,to_date, total_sum,ulb, amount_total_by_mode, arrear_total_by_mode)
    if report_pdf:
        filename = f"Collection_Report_{ulb}_{type}.pdf"
        frappe.local.response.filename = filename
        frappe.local.response.filecontent = report_pdf
        frappe.local.response.type = "download"
    else:
        frappe.throw(frappe._("Could not generate PDF for the selected report type."))


def generate_pdf(transactions,type,user_id,from_date,to_date,total_sum,ulb, amount_total_by_mode,arrear_total_by_mode):
    # rounded_total_sum = Decimal(total_sum).quantize(Decimal('1'), rounding=ROUND_HALF_UP)
    timestamp = format_datetime(now_datetime(), "dd-MM-yyyy HH:mm:ss")  
    from_date = datetime.strptime(from_date, "%Y-%m-%d").strftime("%d-%m-%Y")
    to_date = datetime.strptime(to_date, "%Y-%m-%d").strftime("%d-%m-%Y")
    ulb_name = frappe.db.get_value("ULB",ulb,'ulb_name')

    logo_url = get_logo(ulb)
    collection_report_html = render_template("trade_license/templates/pdf_template/mis_cashier_wise_collection.html", {
        "user_id": frappe.db.get_value("User", user_id, "username") if user_id else "None",
        "user_name": frappe.db.get_value("User", user_id, "full_name") if user_id else "None",
        "from_date": from_date,
        "to_date": to_date,
        "transactions": transactions,
        # "total_sum":rounded_total_sum,
        "type": type,
        "ulb" : f'{ulb}:{ulb_name}',
        "Current_time":timestamp,
        "amount_total_by_mode":amount_total_by_mode[type],
        "arrear_total_by_mode":arrear_total_by_mode[type],
        "logo_url":logo_url or ""
    })

    if not collection_report_html:
        return False
    pdf = get_pdf(collection_report_html, {"orientation": "Landscape"})
    return pdf

