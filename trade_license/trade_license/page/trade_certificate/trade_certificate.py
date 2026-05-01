import frappe
import json
from frappe import _
from trade_license.utils.common import trade_log_error
import os

@frappe.whitelist()
def get_certificate_details(filters):
    try:
        filters = json.loads(filters)
        filter_conditions = [["docstatus", "=", 0]]
        from_date = filters.get("from_date")
        to_date = filters.get("to_date")
        if from_date and to_date and from_date > to_date:
            frappe.throw(_("From Date cannot be greater than To Date."))
        if filters.get("ulb"):
            filter_conditions.append(["ulb", "=", filters["ulb"]])
        if filters.get("registration_no"):
            filter_conditions.append(["name", "=", filters["registration_no"]])
        if filters.get("applicant_name"):
            filter_conditions.append(["owner_name", "like", f"%{filters['applicant_name']}%"])
        if filters.get("firm_name"):
            filter_conditions.append(["firm_name", "like", f"%{filters['firm_name']}%"])
        if filters.get("mobile_number"):
            filter_conditions.append(["mobile", "=", filters["mobile_number"]])
        if from_date and to_date:
            filter_conditions.append(["creation", "between", [from_date, to_date]])
        elif from_date:
            filter_conditions.append(["creation", ">=", from_date])
        elif to_date:
            filter_conditions.append(["creation", "<=", to_date])

        license_list = frappe.get_list(
            "Trade License Master", 
            filters=filter_conditions, 
            fields=["name", "owner_name", "firm_name", "creation"]
        )
        result_list = []
        for row in license_list:
            certificate = frappe.get_value(
                "Trade Certificate",
                {
                    "digital_signature": 1,
                    "parent": row["name"],
                    "certificate_status" : "Active",
                    "certificate_year": filters.get("fiscal_year")
                },
                "certificate_with_signature"
            )
            if not certificate:
                continue
            row["certificate_link"] =  certificate
            receipt_no = frappe.db.get_value("Trade Certificate", {'parent': row["name"]}, 'receipt_no')
            row["receipt_no"] = receipt_no
            payment_mode = frappe.db.get_value("Trade Cash Desk", {"name": receipt_no}, 'payment_mode') if receipt_no else None
            row["payment_mode"] = payment_mode
            result_list.append(row)
        return {
            "results": result_list,
            "total_results": min(len(result_list), 500)
        }
    except Exception as e:
        trade_log_error("Trade License Fetch Error", frappe.get_traceback())
        frappe.throw(_("Please fill in all the mandatory fields in the search form."))

@frappe.whitelist()
def generate_certificate_pdf_url(registration_no, language=None):
    trade_certificate = frappe.get_all("Trade Certificate",{
        "parent":registration_no,
        "digital_signature":1,
        "deleted":0,
        "certificate_status":"Active"
    },["certificate_with_signature"]
    )
    if trade_certificate[0].get("certificate_with_signature"):
        return {
            "success": True,
            "file_path": trade_certificate[0].get("certificate_with_signature")
        }
    else:
        return {
            "success": False,
            "message": "Certificate not found for the given trade ID."
        }


@frappe.whitelist()
def generate_certificate_pdf(registration_no, language):
    try:
        file_url = registration_no
        if not file_url.startswith("/private/files/"):
            frappe.throw(_("Invalid file path."))
        filename = os.path.basename(file_url)
        full_path = os.path.join(frappe.get_site_path("private", "files"), filename)
        if not os.path.exists(full_path):
            frappe.throw(_("File not found: {0}").format(filename))
        with open(full_path, "rb") as f:
            content = f.read()
        frappe.local.response.filename = filename
        frappe.local.response.filecontent = content
        frappe.local.response.type = "download"
    except Exception as e:
        trade_log_error("Certificate PDF Generation Error", frappe.get_traceback())
        frappe.throw(_("An error occurred while generating the PDF. Please try again."))