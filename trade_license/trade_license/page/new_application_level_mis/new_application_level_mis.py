from frappe import _
import frappe
import json
from trade_license.utils.common import trade_log_error,get_logo
from frappe.utils.pdf import get_pdf
from frappe.utils import (
    format_date, 
    getdate, 
    now_datetime,
    format_datetime,
    flt
)
from io import BytesIO
import openpyxl


@frappe.whitelist()
def fetch_trd_nal_mis_filtered_data(for_excel=False, for_pdf=False, **filters):

    conditions = {}
    if "ulb_city_code" in filters:
        conditions["ulb"] = filters["ulb_city_code"]
    if "from_date" in filters and "to_date" in filters:
        conditions["creation"] = ["between", [filters["from_date"], filters["to_date"]]]
    
    result = frappe.get_list(
        "Trade License Application",
        filters=conditions,
        fields=[
            "sum(case when workflow_state='Pending' then 1 else 0 end) as pending",
            "sum(case when workflow_state='Approved by Clerk' then 1 else 0 end) as approved_by_clerk",
            "sum(case when workflow_state='Rejected by Clerk' then 1 else 0 end) as rejected_by_clerk",
            "sum(case when workflow_state='Returned' then 1 else 0 end) as returned",
            "sum(case when workflow_state='Resubmitted' then 1 else 0 end) as resubmitted",
            "sum(case when workflow_state='Inspection Done' then 1 else 0 end) as inspection_done",
            "sum(case when workflow_state='Approved by HOD' then 1 else 0 end) as approved_by_hod",
            "sum(case when workflow_state='Rejected by HOD' then 1 else 0 end) as rejected_by_hod",
        ],
    )

    if result:
        count_data = result[0]
        total = sum(v for v in count_data.values() if v is not None)
        result[0]["total"] = total

    if for_excel:
        return generate_excel(result, "Trade New Application MIS", filters)
    if for_pdf:
        return generate_pdf(result, filters["ulb_city_code"], 
                         filters.get("from_date"), filters.get("to_date"), 
                         "Trade New Application MIS", "New Application Level Report")
    
    return result


def generate_excel(results, report_title, filters):
    workbook = openpyxl.Workbook()
    worksheet = workbook.active
    worksheet.title = "Application Status"

    header_info = [
        ["Report Title", report_title],
        ["ULB", filters.get("ulb_city_code", "All")],
        ["From Date", filters.get("from_date", "All")],
        ["To Date", filters.get("to_date", "All")],
        ["Generated On", format_datetime(now_datetime())],
        []  
    ]

    for row in header_info:
        worksheet.append(row)

    status_map = [
        ("pending", "Pending"),
        ("approved_by_clerk", "Approved by Clerk"),
        ("rejected_by_clerk", "Rejected by Clerk"),
        ("returned", "Returned"),
        ("resubmitted", "Resubmitted"),
        ("inspection_done", "Inspection Done"),
        ("approved_by_hod", "Approved by HOD"),
        ("rejected_by_hod", "Rejected by HOD"),
        ("total", "Total Applications")
    ]

    worksheet.append(["Status", "Count"])

    if results and len(results) > 0:
        record = results[0]
        for field, label in status_map:
            if field in record:
                worksheet.append([label, record.get(field, 0)])

    for col in worksheet.columns:
        max_length = 0
        column = col[0].column_letter
        for cell in col:
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        adjusted_width = (max_length + 2)
        worksheet.column_dimensions[column].width = adjusted_width

    excel_file = BytesIO()
    workbook.save(excel_file)
    excel_file.seek(0)
    
    frappe.local.response.filename = f"{report_title}.xlsx"
    frappe.local.response.filecontent = excel_file.getvalue()
    frappe.local.response.type = "download"

    return frappe.local.response


@frappe.whitelist()
def generate_pdf(trade_records, ulb, from_date, to_date, report_title, title):

    from_date = format_date(from_date, "dd-MM-yyyy") if from_date else "All Dates"
    to_date = format_date(to_date, "dd-MM-yyyy") if to_date else "All Dates"
    timestamp = format_datetime(now_datetime(), "dd-MM-yyyy HH:mm:ss")
    ulb_name = frappe.db.get_value("ULB", ulb, 'ulb_name') or ulb
    ulb_logo = get_logo(ulb)
    status_map = [
        ("pending", "Pending"),
        ("approved_by_clerk", "Approved by Clerk"),
        ("rejected_by_clerk", "Rejected by Clerk"),
        ("returned", "Returned"),
        ("resubmitted", "Resubmitted"),
        ("inspection_done", "Inspection Done"),
        ("approved_by_hod", "Approved by HOD"),
        ("rejected_by_hod", "Rejected by HOD"),
        ("total", "Total Applications")
    ]

    formatted_data = []
    if trade_records and len(trade_records) > 0:
        record = trade_records[0]
        for field, label in status_map:
            if field in record:
                formatted_data.append({
                    "status": label,
                    "count": record.get(field, 0)
                })

    try:
        html_content = frappe.render_template("trade_license/templates/pdf_template/new_application_level.html", {
            "transactions": formatted_data,
            "from_date": from_date,
            "to_date": to_date,
            "title": title,
            "date_time": timestamp,
            "ulb": ulb,
            "ulb_name": ulb_name,
            "report_title": report_title,
            "ulb_logo":ulb_logo
        })

        pdf = get_pdf(html_content, {"orientation": "Landscape"})
        frappe.local.response.filename = f"{report_title.replace(' ', '_')}_{from_date}_to_{to_date}.pdf"
        frappe.local.response.filecontent = pdf
        frappe.local.response.type = "download"

        return frappe.local.response
    except Exception as e:
        trade_log_error("Generate Trade New Application MIS Pdf", frappe.get_traceback())
        frappe.throw(_("Failed to generate PDF. Please try again later."))