import frappe
from frappe.utils.file_manager import save_file,save_file_on_filesystem
from frappe.utils.pdf import get_pdf
import zipfile, io, json
from frappe import _
from frappe.utils import now_datetime, random_string
import base64
from datetime import datetime, timedelta, date
from trade_license.utils.common import (
    trade_log_error, get_logo, get_address_from_registration_no, get_address_from_application,certificate_exists,
	generate_certificate_pdf, download_collection_receipt, get_trade_values, create_demand_settlement_record)
from erpnext.accounts.utils import get_fiscal_year
from frappe.utils import format_date
from trade_license.utils.cashdesk_calculation import demand_details_trade_id
import os
from frappe.utils.background_jobs import enqueue
from frappe.core.doctype.file.file import create_new_folder



@frappe.whitelist()
def generate_bulk_ledger_zip(**kwargs):

    args = frappe.parse_json(kwargs)
    filters = args.get("filters", {})
    language = args.get("lang")

    applied_demand_filters = preprocess_demand_filters(filters)
    from_amount = applied_demand_filters["from_amount"]
    to_amount = applied_demand_filters["to_amount"]

    applied_filters = preprocess_filters(filters)
    applied_filters["status"] = ["!=", "Permanent Freeze"]

    licenses = frappe.get_all(
        "Trade License Master",
        filters=applied_filters,
        fields=["name", "application_no"]
    )

    if not licenses:
        return []

    license_names = [l.name for l in licenses]
    app_nos = [l.application_no for l in licenses]

    balance_data = frappe.db.sql("""
        SELECT
            tl.name,

            (
                COALESCE(d1.total_demand,0) +
                COALESCE(d2.total_demand,0) -
                COALESCE(c.total_collection,0)
            ) as balance

        FROM `tabTrade License Master` tl

        LEFT JOIN (
            SELECT
                trade_license,
                SUM(demand_amount) as total_demand
            FROM `tabTrade Demand`
            WHERE deleted = 0
            GROUP BY trade_license
        ) d1 ON d1.trade_license = tl.name

        LEFT JOIN (
            SELECT
                reference_document,
                SUM(demand_amount) as total_demand
            FROM `tabTrade Demand`
            WHERE deleted = 0
            GROUP BY reference_document
        ) d2 ON d2.reference_document = tl.application_no

        LEFT JOIN (
            SELECT
                registration_no,
                SUM(total_paid) as total_collection
            FROM `tabTrade Collection`
            WHERE deleted = 0
            GROUP BY registration_no
        ) c ON c.registration_no = tl.name

        WHERE tl.name IN %(licenses)s
    """, {
        "licenses": tuple(license_names)
    }, as_dict=True)

    matching_license_names = []

    for row in balance_data:

        balance = row.balance or 0

        if balance > 0:
            if (not from_amount and not to_amount) or (from_amount <= balance <= to_amount):
                matching_license_names.append(row.name)

    if not matching_license_names:
        return []

    applied_filters["name"] = ["in", matching_license_names]

    trade_licenses = frappe.get_all(
        "Trade License Master",
        filters=applied_filters,
        fields=["name"],
        limit_page_length=0
    )

    if not trade_licenses:
        frappe.throw(_("No trade licenses found for the selected filters."))

    reg_nos = [d.name for d in trade_licenses]

    frappe.enqueue(
        method=process_bulk_combined_pdfs_and_zip,
        queue="long",
        timeout=50000,
        registration_nos=reg_nos,
        language=language,
        ulb_code=applied_filters.get("ulb")
    )


def process_bulk_combined_pdfs_and_zip(registration_nos, language="en", ulb_code=None):
    try:
        frappe.local.lang = language.lower() if language.lower() in ["en", "hi"] else "en"

        batch_size = 10
        pdf_buffers = []

        bill_print_log = td_get_bill_print_log_doc(ulb_code, len(registration_nos))

        for i in range(0, len(registration_nos), batch_size):
            batch_reg_nos = registration_nos[i:i+batch_size]
            html_parts = []
            for reg_no in batch_reg_nos:
                html = generate_ledger_html(reg_no, language)
                html_parts.append(html)

            # Ensure each record starts on its own page
            combined_html = ""
            for html in html_parts:
                combined_html += f"<div style='page-break-after: always;'>{html}</div>"

            pdf = get_pdf(combined_html)

            pdf_buffers.append((f"batch_{i//batch_size + 1}.pdf", pdf))

        # Create ZIP in memory
        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, 'w') as zipf:
            for filename, pdf_bytes in pdf_buffers:
                zipf.writestr(filename, pdf_bytes)

        zip_buffer.seek(0)
        zip_name = "combined_trade_license_ledgers.zip"

        saved_file = save_file(
            zip_name,
            zip_buffer.read(),
            "Trade License Master",
            registration_nos[0],  # attach to first record
            is_private=True
        )

        if bill_print_log:
            create_bill_print_logs(bill_print_log.name, saved_file.file_url)

    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Combined Ledger Generation Error")


def generate_ledger_html(registration_no, language="en"):
    try:
        frappe.local.lang = language.lower() if language.lower() in ["en", "hi"] else "en"

        item_table = frappe.get_all('Trade License Master', {"name": registration_no}, "*")
        if not item_table:
            frappe.throw(_("No Trade License found for {0}").format(registration_no))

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
        registration_date = format_date(item_table.creation, "dd-mm-yyyy")
        application_date = format_date(item_table.application_date, "dd-mm-yyyy")
        ulb_code = item_table.ulb
        ulb_name = frappe.db.get_value("ULB", {"name": ulb_code}, "ulb_name") or ulb_code

        data = {
            "ulb_name": ulb_code + " - " + ulb_name,
            "registration_no": registration_no,
            "ward": item_table.ward,
            "zone": item_table.zone,
            "old_registration_no": item_table.old_registration_no,
            "consumer_name": item_table.owner_name,
            "mobile": item_table.mobile,
            "firm_name": item_table.firm_name,
            "application_date": application_date,
            "registration_date": str(registration_date),
            "consumer_address": str(get_address_from_registration_no(registration_no)),
            "item_map": result
        }

        logo_url = get_logo(ulb_code)
        template_data = {"doc": data, "ledger_table": ledger_data, "logo_photo": logo_url}

        html = frappe.render_template("trade_license/templates/pdf_template/mass_ledger_print.html", {"template_data": template_data})
        return html

    except Exception as e:
        trade_log_error("Ledger HTML Generation Error", frappe.get_traceback(), trade_id=registration_no)
        raise


def preprocess_filters(kwargs):
    applied_filters = frappe.parse_json(kwargs)

    for key in ["cmd", "page", "limit", "start","from_amount","to_amount"]:
        applied_filters.pop(key, None)

    trade_id = applied_filters.get("name", "")
    trade_ids = [w.strip() for w in trade_id.split(",") if w.strip()] if trade_id else []

    if trade_ids:
        applied_filters["name"] = ["in", trade_ids]
    else:
        applied_filters.pop("name", None)

    return {
        k: v
        for k, v in applied_filters.items()
        if k == "name" or v not in [None, "", [], "0"]
    }


def preprocess_demand_filters(kwargs):
    applied_filters = frappe.parse_json(kwargs)

    for key in ["cmd", "page", "limit", "start"]:
        applied_filters.pop(key, None)

    trade_id = applied_filters.get("name", "")
    trade_ids = [w.strip() for w in trade_id.split(",") if w.strip()] if trade_id else []

    if trade_ids:
        applied_filters["name"] = ["in", trade_ids]
    else:
        applied_filters.pop("name", None)

    return {
        k: v
        for k, v in applied_filters.items()
        if k == "name" or v not in [None, "", [], "0"]
    }



#############################################################################################################
        
        
def create_bill_print_logs(bill_log_name, file_url):
    try:
        bill_print_log = frappe.get_doc("Trade Ledger Print Log", bill_log_name)
        bill_print_log.reload()
        bill_print_log.status = "Completed"
        #bill_print_log.file_url = file_url
        bill_print_log.set("bill_prints", file_url)
        bill_print_log.save()
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Failed to update Bill Print Log")

        
def td_get_bill_print_log_doc(ulb, total_records):
    bill_print_log = frappe.new_doc("Trade Ledger Print Log")
    bill_print_log.ulb = ulb
    bill_print_log.user = frappe.session.user
    bill_print_log.total_records_processed = total_records

    bill_print_log.flags.ignore_links = True
    bill_print_log.flags.ignore_mandatory = True
    bill_print_log.insert()

    return bill_print_log


@frappe.whitelist()
def sc_get_bill_print_logs(ulb):
    logs = frappe.get_all("Trade Ledger Print Log", filters={"ulb":ulb, "user": frappe.session.user}, fields = ["*"])
    return logs

def get_logo_base64(logo_path):
    with open(logo_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode("utf-8")