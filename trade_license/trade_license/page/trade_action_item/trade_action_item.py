
import frappe
import json
from trade_license.utils.common import trade_log_error
from frappe.utils.jinja import render_template
from frappe.utils.pdf import get_pdf


@frappe.whitelist()
def trade_applicant_details(filters=None):
    try:
        filters_dict = json.loads(filters) if filters else {}
        page = filters_dict.get("page", 1)  
        page_size = filters_dict.get("page_size", 10)  
        limit_start = (page - 1) * page_size
        limit_page_length = page_size
    
        trade_applicant_filters = {}
        if filters_dict.get("ulb_city_code"):
            trade_applicant_filters["ulb"] = filters_dict["ulb_city_code"]
        if filters_dict.get("ward"):
            trade_applicant_filters["ward"] = filters_dict["ward"]
        if filters_dict.get("zone"):
            trade_applicant_filters["zone"] = filters_dict["zone"]
        if filters_dict.get("application_number"):
            trade_applicant_filters["name"] = filters_dict["application_number"]
        if filters_dict.get("workflow_state"):
            trade_applicant_filters["workflow_state"] = filters_dict["workflow_state"]
        if filters_dict.get("applicant_name"):
            trade_applicant_filters["applicant_name"] = filters_dict["applicant_name"]
        if filters_dict.get("firm_name"):
            trade_applicant_filters["firm_name"] = filters_dict["firm_name"]
        if filters_dict.get("mobile"):
            trade_applicant_filters["mobile"] = filters_dict["mobile"]
    
        trade_doc = frappe.get_list(
            "Trade License Application",
            filters=trade_applicant_filters,
            fields=[
                "name as trade_id",
                "workflow_state",
                "firm_name",
                "ward",
                "zone",
                "applicant_name",
                "mobile"
            ],
            limit_start=limit_start,
            limit_page_length=limit_page_length  
        )
        total_results = frappe.db.count('Trade License Application', filters=trade_applicant_filters)
    
        return {
            "results": trade_doc,
            "total_results": min(total_results, 500)
        }
    except Exception as e:
            trade_log_error("Applicant Details for Action Item page", frappe.get_traceback())

@frappe.whitelist()
def trade_certificate_status(is_paid,trade_id):
    try:
        if is_paid == "1":
            master_data=frappe.get_doc("Trade License Master", {'application_no':trade_id})
            if master_data.license_certificate:
                for certificate_details in master_data.license_certificate:
                    return certificate_details.certificate_status, certificate_details.issue_date
            return "Pending"
        return ""
    except Exception as e:
            trade_log_error("Trade Payment Status", frappe.get_traceback())


@frappe.whitelist()
def export_trade_action_item(filters=None):
    
    filters_dict = json.loads(filters) if filters else {}

    trade_applicant_filters = {}
    if filters_dict.get("ulb_city_code"):
        trade_applicant_filters["ulb"] = filters_dict["ulb_city_code"]
    if filters_dict.get("ward"):
        trade_applicant_filters["ward"] = filters_dict["ward"]
    if filters_dict.get("zone"):
        trade_applicant_filters["zone"] = filters_dict["zone"]
    if filters_dict.get("application_number"):
        trade_applicant_filters["name"] = filters_dict["application_number"]
    if filters_dict.get("workflow_state"):
        trade_applicant_filters["workflow_state"] = filters_dict["workflow_state"]
    if filters_dict.get("applicant_name"):
        trade_applicant_filters["applicant_name"] = filters_dict["applicant_name"]
    if filters_dict.get("firm_name"):
        trade_applicant_filters["firm_name"] = filters_dict["firm_name"]
    if filters_dict.get("mobile"):
        trade_applicant_filters["mobile"] = filters_dict["mobile"]

    trade_doc = frappe.get_list(
        "Trade License Application",
        filters=trade_applicant_filters,
        fields=[
            "name as trade_id",
            "workflow_state",
            "firm_name",
            "ward",
            "zone",
            "applicant_name",
            "mobile"
        ]
    )
    total_results = frappe.db.count('Trade License Application', filters=trade_applicant_filters)

    return {
            "results": trade_doc,
            "total_results": min(total_results, 500)
        }
    
    
@frappe.whitelist()
def download_pdf(data):
    report_data = data.get("results") or data.get("data", {}).get("results", [])

    if not report_data:
        frappe.throw("No data received for PDF.")
    report_pdf = generate_pdf(report_data)
    if report_pdf:
        filename = f"Action_Status_Report.pdf"
        frappe.local.response.filename = filename
        frappe.local.response.filecontent = report_pdf
        frappe.local.response.type = "download"
    else:
        frappe.throw(frappe._("Could not generate PDF for the selected report type."))


def generate_pdf(data):
    report_html = render_template("trade_license/templates/pdf_template/action_status_report.html", {
        "data": data
    })
    
    if not report_html:
        return False
    pdf = get_pdf(report_html, {"orientation": "Landscape"})
    return pdf
