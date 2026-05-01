from frappe import _
import frappe
import json
from trade_license.utils.common import trade_log_error
from frappe.utils.pdf import get_pdf
from frappe.utils import format_date
from io import BytesIO
import openpyxl


@frappe.whitelist()
def fetch_trd_crtf_renew_filtered_data(for_excel=False, for_pdf=False, **filters):
    try:
        user_roles = frappe.get_roles(frappe.session.user)
        is_chicken_fish_hod = "Trade HOD - Chicken/Fish Vendor" in user_roles
        
        base_filters = {
            "ulb": filters["ulb_city_code"],
            "parenttype": "Trade License Master"
        }

        if is_chicken_fish_hod:
            base_filters["parent.trade_type"] = "06"

        trade_pending_counts = frappe.get_all(
            "Trade Certificate",
            filters={
                **base_filters,
                "digital_signature": 0,
                "creation": ["between", [filters["from_date"], filters["to_date"]]]
            },
            fields=[
                "count(name) as pending_certificate_count"
            ]
        )[0]

        trade_active_certificate_counts = frappe.get_all(
            "Trade Certificate",
            filters={
                **base_filters,
                "digital_signature": 1,
                "issue_date": ["between", [filters["from_date"], filters["to_date"]]]
            },
            fields=[
                "count(name) as active_certificate_count"
            ]
        )[0]

        active_certificate_count=trade_active_certificate_counts.get("active_certificate_count", 0)
        pending_certificate_count=trade_pending_counts.get("pending_certificate_count", 0)
        total_count = active_certificate_count+pending_certificate_count
        result = [
            {"status": "Digital Signature Pending", "count": pending_certificate_count},
            {"status": "Digital Signed Certificates", "count": active_certificate_count},
            {"status": "Total", "count": total_count}
        ]

        if for_excel:
            return generate_excel(result, "Trade MIS Certificate Report", "collection_summary")
        if for_pdf:
            return generate_pdf(result, filters.get("from_date"), filters.get("to_date"), "Trade MIS Certificate Report", "collection_summary")

        return result
    
    except Exception as e:
            trade_log_error("Trade Certificate Report Page", frappe.get_traceback())

def generate_excel(results, report_title, type_of_report):
    workbook = openpyxl.Workbook()
    worksheet = workbook.active
    worksheet.title = report_title

    if results and type_of_report == "collection_summary":

        headers = [
            "Status", "Count"
        ]
        worksheet.append(headers)

        data_row = [
             [
                result.get("status", 0),
                result.get("count", 0)
            ]
            for result in results
        ]
        for row in data_row:
            worksheet.append(row)

    excel_file = BytesIO()
    workbook.save(excel_file)
    excel_file.seek(0)
    frappe.local.response.filename = f"{report_title}.xlsx"
    frappe.local.response.filecontent = excel_file.getvalue()
    frappe.local.response.type = "download"

    return frappe.local.response

@frappe.whitelist()
def generate_pdf(trade_records, from_date, to_date, report_title, title):
    from_date = format_date(from_date, "dd-MM-yyyy") if from_date else None
    to_date = format_date(to_date, "dd-MM-yyyy") if to_date else None
    try:
        html_content = frappe.render_template("trade_license/templates/pdf_template/mis_trade_renew_certificate_report.html", {
            "transactions": trade_records,
            "from_date": from_date,
            "to_date": to_date,
            "title": title
        })
        pdf = get_pdf(html_content, {"orientation": "Landscape"})
        frappe.local.response.filename = f"{report_title}_{from_date}_{to_date}.pdf"
        frappe.local.response.filecontent = pdf
        frappe.local.response.type = "download"

        return frappe.local.response
    except Exception as e:
            trade_log_error("Generate Trade Certificate Pdf", frappe.get_traceback())