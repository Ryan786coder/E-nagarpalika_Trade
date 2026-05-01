from frappe import _
import frappe
import json
from trade_license.utils.common import trade_log_error,get_logo
from frappe.utils.pdf import get_pdf
from frappe.utils import format_date
from io import BytesIO
import openpyxl


@frappe.whitelist()
def fetch_trade_detail_filtered_data(for_excel=False, for_pdf=False, **filters):
    try:
        conditions = {}
        if filters.get("ulb_city_code"):
            conditions["ulb"] = filters["ulb_city_code"]

        trade_application_conditions = conditions.copy()
        trade_application_conditions.update({
            "creation": ["between", [filters["from_date"], filters["to_date"]]],
        })
        
        #if Chicken Fish role than show only chicken/fish data
        frappe.clear_cache(user=frappe.session.user)
        user_roles = frappe.get_roles(frappe.session.user)
        
        is_chicken_fish_hod = "Trade HOD - Chicken/Fish Vendor" in user_roles
        
        if is_chicken_fish_hod:
            trade_application_conditions["trade_type"] = "06"
            
        trade_counts = frappe.get_all(
            "Trade License Application",
            filters=trade_application_conditions,
            fields=[
                "count(name) as total_count",
                "sum(case when workflow_state='Pending' then 1 else 0 end) as pending_count",
                "sum(case when workflow_state='Returned To Clerk' then 1 else 0 end) as return_to_clerk_count",
                "sum(case when workflow_state='Approved by Clerk' then 1 else 0 end) as clerk_approved_count",
                "sum(case when workflow_state='Rejected by Clerk' then 1 else 0 end) as clerk_rejected_count",
                "sum(case when workflow_state='Returned' then 1 else 0 end) as returned_count",
                "sum(case when workflow_state='Resubmitted' then 1 else 0 end) as resubmitted_count",
                "sum(case when workflow_state='Returned To Inspector' then 1 else 0 end) as return_to_inspection_count",
                "sum(case when workflow_state='Inspection Done' then 1 else 0 end) as inspection_count",
                "sum(case when workflow_state='Approved by HOD' then 1 else 0 end) as approved_count",
                "sum(case when workflow_state='Rejected by HOD' then 1 else 0 end) as rejected_count",
            ],
        )[0]
        
        trade_collection_conditions = trade_application_conditions.copy()
        trade_collection_conditions.update({
            "deleted": 0,
            "is_first_collection":1
        })

        payment_done = frappe.db.count("Trade Collection", filters=trade_collection_conditions)

        certificate_conditions = conditions.copy()
        certificate_conditions.update({

            "digital_signature" : 1,
            "issue_date": ["between", [filters["from_date"], filters["to_date"]]],
        })

        trade_collection_names = frappe.get_list(
            "Trade Collection",
            filters=trade_collection_conditions,
            fields=["cashdesk_id"]
        )

        trade_collection_ids = [d.cashdesk_id for d in trade_collection_names]

        if trade_collection_ids:
            certificate_conditions["receipt_no"] = ["in", trade_collection_ids]
        active_certificate_count = frappe.db.count("Trade Certificate", filters=certificate_conditions)

        result = {
            "pending_count": trade_counts.get("pending_count", 0) + trade_counts.get("return_to_clerk_count", 0),
            "rejected_count": trade_counts.get("rejected_count", 0),
            "clerk_approved_count": trade_counts.get("clerk_approved_count", 0) + trade_counts.get("return_to_inspection_count", 0),
            "returned_count": trade_counts.get("returned_count", 0),
            "resubmitted_count": trade_counts.get("resubmitted_count", 0),
            "clerk_rejected_count": trade_counts.get("clerk_rejected_count", 0),
            "inspection_count": trade_counts.get("inspection_count", 0),
            "approved_count": trade_counts.get("approved_count", 0),
            "total_count": trade_counts.get("total_count", 0),
            "payment_done": payment_done,
            "certificate_issued": active_certificate_count,
        }

        if for_excel:
            return generate_excel(result, "Trade MIS Detail Report", "collection_summary")
        if for_pdf:
            return generate_pdf(result, filters.get("from_date"), filters.get("to_date"), filters.get("ulb_city_code"), "Trade MIS Detail Report", "collection_summary")

        return result
    except Exception as e:
            trade_log_error("Trade Freeze Report Page", frappe.get_traceback())

def generate_excel(results, report_title, type_of_report):
    workbook = openpyxl.Workbook()
    worksheet = workbook.active
    worksheet.title = report_title

    if results and type_of_report == "collection_summary":
        headers = [
            "Trade New Registration Section", "", "", "",
            "Trade Application Certificate Section", "", ""  
        ]
        worksheet.append(headers)
        
        sub_headers = [
            "Pending Count" ,"Returned Count" ,"Resubmitted Count" ,"Clerk Approved Count", "Clerk Rejected Count", "Inspection Count", "HOD Approved Count", "HOD Rejected Count","Total Count",  
            "Payment Done", "Certificate Issued"
        ]
        worksheet.append(sub_headers)

        data_row = [
            results.get("pending_count", 0),
            results.get("returned_count", 0),
            results.get("resubmitted_count", 0),
            results.get("clerk_approved_count", 0),
            results.get("clerk_rejected_count", 0),
            results.get("inspection_count", 0),
            results.get("approved_count", 0),
            results.get("rejected_count", 0),
            results.get("total_count", 0),
            results.get("payment_done", 0),
            results.get("certificate_issued", 0)
        ]
        worksheet.append(data_row)

    excel_file = BytesIO()
    workbook.save(excel_file)
    excel_file.seek(0)
    frappe.local.response.filename = f"{report_title}.xlsx"
    frappe.local.response.filecontent = excel_file.getvalue()
    frappe.local.response.type = "download"

    return frappe.local.response

@frappe.whitelist()
def generate_pdf(trade_records, from_date, to_date,ulb, report_title, title):
    logo_url = get_logo(ulb)
    from_date = format_date(from_date, "dd-MM-yyyy") if from_date else None
    to_date = format_date(to_date, "dd-MM-yyyy") if to_date else None
    try:
        html_content = frappe.render_template("trade_license/templates/pdf_template/mis_trade_details_report.html", {
            "transaction": trade_records,
            "from_date": from_date,
            "to_date": to_date,
            "title": title,
            "logo_url":logo_url
        })
        pdf = get_pdf(html_content, {"orientation": "Landscape"})
        frappe.local.response.filename = f"{report_title}_{from_date}_{to_date}.pdf"
        frappe.local.response.filecontent = pdf
        frappe.local.response.type = "download"

        return frappe.local.response
    except Exception as e:
            trade_log_error("Generate Freeze Pdf", frappe.get_traceback())