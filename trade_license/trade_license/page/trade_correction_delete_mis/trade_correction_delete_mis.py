from frappe import _
import frappe
import json
from trade_license.utils.common import trade_log_error,get_logo
from datetime import datetime
from frappe.utils.pdf import get_pdf
from io import BytesIO
import openpyxl

@frappe.whitelist()
def get_deleted_receipts_list( for_excel=False, for_pdf=False , **filters):
    try:
        if isinstance(filters, str):
            filters = json.loads(filters)
        
        delete_type = filters.get("delete_type")
        if delete_type not in ["Certificate", "Receipt"]:
            frappe.throw(_("Invalid delete type specified"))

        if delete_type == "Certificate":
            results = get_certificate_data(filters)
        else:
            results = get_receipt_data(filters)
        
        if for_excel:
            return generate_excel(results, delete_type, f"Deleted {delete_type}s Report")
        if for_pdf:
            return generate_pdf(results, delete_type, filters.get("from_date"), 
                             filters.get("to_date"), f"Deleted {delete_type}s Report")

        return results

    except Exception as e:
        trade_log_error("get_deleted_receipts_list", frappe.get_traceback())
        frappe.throw(_("An error occurred while fetching deleted records"))

def get_certificate_data(filters):
    """Fetch certificate deletion data from Trade Certificate Delete doctype"""
    conditions = get_base_conditions(filters)
    
    if filters.get("certificate_no"):
        conditions["certificate_no"] = ["like", f"%{filters['certificate_no']}%"]
        
    user_roles = frappe.get_roles(frappe.session.user)
    is_chicken_fish_hod = "Trade HOD - Chicken/Fish Vendor" in user_roles

    if is_chicken_fish_hod:
        allowed_registrations = frappe.get_all(
            "Trade License Master",
            filters={"trade_type": "Chicken/Fish Vendor"},
            pluck="name"
        )

        # If no licenses exist, return empty safely
        if not allowed_registrations:
            return []

        conditions["registration_no"] = ["in", allowed_registrations]
    
    return frappe.get_list(
        "Trade Certificate Delete",
        filters=conditions,
        fields=[
            "name",
            "registration_no as registration_number",
            "owner_name as trader_name",
            "total_amount as amount",
            "modified_by as deleted_by_user_id",
            "modified_by as deleted_by_name",
            "reason",
            "certificate_no",
            "ulb",
            "DATE_FORMAT(creation, '%d-%m-%Y') as date",
            "DATE_FORMAT(creation, '%H:%i %p') as time",
            "start_date",
            "firm_address",
            "renewal_date"
        ],
        order_by="creation desc"
    )

def get_receipt_data(filters):
    """Fetch receipt deletion data from Trade Receipt Delete doctype"""
    conditions = get_base_conditions(filters)
    
    if filters.get("receipt_number"):
        conditions["receipt_number"] = ["like", f"%{filters['receipt_number']}%"]
        
    user_roles = frappe.get_roles(frappe.session.user)
    is_chicken_fish_hod = "Trade HOD - Chicken/Fish Vendor" in user_roles

    if is_chicken_fish_hod:
        allowed_registrations = frappe.get_all(
            "Trade License Master",
            filters={"trade_type": "06"},
            pluck="name"
        )

        # If no licenses exist, return empty safely
        if not allowed_registrations:
            return []

        conditions["registration_no"] = ["in", allowed_registrations]
        
    return frappe.get_list(
        "Trade Receipt Delete",
        filters=conditions,
        fields=[
            "name",
            "registration_no as registration_number",
            "owner_name as trader_name",
            "total_amount as amount",
            "modified_by as deleted_by_user_id",
            "modified_by as deleted_by_name",
            "reason",
            "receipt_number",
            "ulb",
            "DATE_FORMAT(creation, '%d-%m-%Y') as date",
            "DATE_FORMAT(creation, '%H:%i %p') as time",
            "start_date",
            "firm_address",
            "renewal_date"
        ],
        order_by="creation desc"
    )
   

def get_base_conditions(filters):
    """Get common filter conditions for both doctypes"""
    conditions = {}
    
    if filters.get("ulb_city_code"):
        conditions["ulb"] = filters["ulb_city_code"]

    if filters.get("from_date") and filters.get("to_date"):
        if filters["from_date"] > filters["to_date"]:
            frappe.throw(_("From Date cannot be greater than To Date."))
        conditions["creation"] = ["between", [filters["from_date"], filters["to_date"]]]
    
    if filters.get("deleted_by_user_id"):
        conditions["modified_by"] = filters['deleted_by_user_id']
    
    return conditions

def generate_excel(results, delete_type, report_title):
    workbook = openpyxl.Workbook()
    worksheet = workbook.active
    worksheet.title = report_title[:31]  
    headers = [
        "Registration Number", 
        "Trader Name", 
        "Amount", 
        "Deleted By User ID",
        "Deleted By Name",
        "Reason",
        "Date",
        "Time",
        "Start Date",
        "Renewal Date",
        "Firm Address"
    ]
    
    if delete_type == "Certificate":
        headers.insert(8, "Certificate Number")
    else:
        headers.insert(8, "Receipt Number")
    
    worksheet.append(headers)

    for result in results:
        row = [
            result.get("registration_number", ""),
            result.get("trader_name", ""),
            result.get("amount", ""),
            result.get("deleted_by_user_id", ""),
            result.get("deleted_by_name", ""),
            result.get("reason", ""),
            result.get("date", ""),
            result.get("time", ""),
            result.get("start_date", ""),
            result.get("renewal_date", ""),
            result.get("firm_address", "")
        ]
        
        if delete_type == "Certificate":
            row.insert(8, result.get("certificate_no", ""))
        else:
            row.insert(8, result.get("receipt_number", ""))
        
        worksheet.append(row)

    excel_file = BytesIO()
    workbook.save(excel_file)
    excel_file.seek(0)
    frappe.local.response.filename = f"{report_title}.xlsx"
    frappe.local.response.filecontent = excel_file.getvalue()
    frappe.local.response.type = "download"

    return frappe.local.response

@frappe.whitelist()
def generate_pdf(records, delete_type, from_date, to_date, report_title):
    from_date = datetime.strptime(from_date, "%Y-%m-%d").strftime("%d-%m-%Y") if from_date else None
    to_date = datetime.strptime(to_date, "%Y-%m-%d").strftime("%d-%m-%Y") if to_date else None
    logo_url = get_logo(records[0].ulb)
    ulb_name = frappe.get_value("ULB",{"name":records[0].ulb},["ulb_name"])

    ulb_name = f"{records[0].ulb} : {ulb_name}"
    try:
        pdf_data = {
            "records": records,
            "from_date": from_date,
            "to_date": to_date,
            "title": report_title,
            "delete_type": delete_type,
            "columns": get_pdf_columns(delete_type),
            "logo_url":logo_url,
            "ulb_name":ulb_name
        }

        html_content = frappe.render_template(
            "trade_license/templates/pdf_template/trade_correction_delete_mis.html",
            pdf_data
        )
        
        pdf = get_pdf(html_content, {"orientation": "Landscape"})
        frappe.local.response.filename = f"{report_title}_{from_date or ''}_{to_date or ''}.pdf"
        frappe.local.response.filecontent = pdf
        frappe.local.response.type = "download"

        return frappe.local.response
    except Exception as e:
        trade_log_error("Generate PDF", frappe.get_traceback())
        frappe.throw(_("Error generating PDF report"))

def get_pdf_columns(delete_type):
    base_columns = [
        {"label": "Registration No", "fieldname": "registration_number", "width": 100},
        {"label": "Trader Name", "fieldname": "trader_name", "width": 120},
        {"label": "Amount", "fieldname": "amount", "width": 80},
        {"label": "Deleted By", "fieldname": "deleted_by_name", "width": 120},
        {"label": "Reason", "fieldname": "reason", "width": 150},
        {"label": "Date", "fieldname": "date", "width": 80},
        {"label": "Time", "fieldname": "time", "width": 80},
        {"label": "Start Date", "fieldname": "start_date", "width": 80},
        {"label": "Renewal Date", "fieldname": "renewal_date", "width": 80},
        {"label": "Firm Address", "fieldname": "firm_address", "width": 150}
    ]
    
    if delete_type == "Certificate":
        base_columns.insert(4, {"label": "Certificate No", "fieldname": "certificate_no", "width": 120})
    else:
        base_columns.insert(4, {"label": "Receipt No", "fieldname": "receipt_number", "width": 120})
    
    return base_columns