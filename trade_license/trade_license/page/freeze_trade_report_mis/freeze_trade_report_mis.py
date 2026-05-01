from frappe import _
import frappe
import json
from trade_license.utils.common import trade_log_error
from frappe.utils import format_date
from frappe.utils.pdf import get_pdf
from io import BytesIO
import openpyxl


@frappe.whitelist()
def fetch_filtered_data(page=1, page_size=20, for_excel=False, for_pdf=False, **filters):
    try:
        page = int(page)
        page_size = int(page_size)
        start = 0 if for_excel or for_pdf else (page - 1) * page_size
        
        user_roles = frappe.get_roles(frappe.session.user)
        is_chicken_fish_hod = "Trade HOD - Chicken/Fish Vendor" in user_roles
        
        conditions = {}
        if filters.get("ulb_city_code"):
            conditions["ulb"] = filters["ulb_city_code"]
        if filters.get("registration_number"):
            conditions["trade_license"] = ["like", f"%{filters['registration_number']}%"]
        if filters.get("from_date") and filters.get("to_date"):
            conditions["creation"] = ["between", [filters["from_date"], filters["to_date"]]]
            
        if is_chicken_fish_hod:
            allowed_trade_licenses = frappe.get_all(
                "Trade License Master",
                filters={"trade_type": "06"},
                pluck="name"
            )

            # If no licenses found, return empty result safely
            if not allowed_trade_licenses:
                return []

            conditions["trade_license"] = ["in", allowed_trade_licenses]


        
        trade_records = frappe.get_list(
            "Trade Freeze",
            filters=conditions,
            fields=["creation","DATE_FORMAT(date(creation), '%d-%m-%Y') as freeze_date", "DATE_FORMAT(time(creation), '%H:%i:%s') as freeze_time",
                     "owner as freeze_by", "modified_by", "trade_license", "freeze_status", "remark"],
            order_by="creation desc",
        )
        latest_records = {}
        for record in trade_records:
            trade_license = record["trade_license"]
            if trade_license not in latest_records:
                latest_records[trade_license] = record  # Store only the latest record per trade_license

        trade_records = list(latest_records.values())

        if filters.get("status"):
            allowed_statuses = filters["status"] if isinstance(filters["status"], list) else [filters["status"]]
            trade_records = [record for record in trade_records if record["freeze_status"] in allowed_statuses]
        
        if for_excel:
            return generate_excel(trade_records, "Freeze Trade Report", "collection_summary")
        if for_pdf:
            return generate_pdf(trade_records, filters.get("from_date"), filters.get("to_date"), "Freeze Trade Report", "collection_summary")

        total_results = len(trade_records)
        return trade_records
    
    except Exception as e:
            trade_log_error("Trade Freeze Report Page", frappe.get_traceback())


def generate_excel(results, report_title, type_of_report):
    workbook = openpyxl.Workbook()
    worksheet = workbook.active
    worksheet.title = report_title

    if results and type_of_report == "collection_summary":
        headers = ["Registration No.", "Freeze Date", "Freeze Time", "Freeze By", "Reason", "Status"]
        worksheet.append(headers)

        # Preparing data similar to JS
        data_rows = [
            [
                result.get("trade_license"),
                result.get("freeze_date"),
                result.get("freeze_time"),
                result.get("freeze_by") or "",
                result.get("remark"),
                result.get("freeze_status")
            ]
            for result in results
        ]

        for row in data_rows:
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
        html_content = frappe.render_template("trade_license/templates/pdf_template/mis_freeze_trade_report.html", {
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
            trade_log_error("Generate Freeze Pdf", frappe.get_traceback())