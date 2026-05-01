from frappe import _
import frappe
import json
from trade_license.utils.common import trade_log_error,fetch_address
from frappe.utils.pdf import get_pdf
from io import BytesIO
from datetime import datetime
import openpyxl

@frappe.whitelist()
def fetch_filtered_data(filters):
    try:
        filters = json.loads(filters)
        
        conditions = {}
        if filters.get("ulb_city_code"):
            conditions["parent"] = filters["ulb_city_code"]
        if filters.get("user_id"):
            conditions["user"] = filters["user_id"]
        if filters.get("assessment_year"):
            conditions["assessment_year"] = filters["assessment_year"]

        trade_records = frappe.get_all(
            "Trade Katta Details",
            filters=conditions,
            fields=["parent", "katta_book_number", "page_number_from", "page_number_to","user","payment_mode","assessment_year"]
        )
        
        results = []
        if trade_records:
            for katta_data in trade_records:
                if katta_data.katta_book_number:
                    used_records = frappe.get_all(
                            "Trade Collection",
                            filters={"ulb": filters["ulb_city_code"], "katta_book_no": katta_data.katta_book_number,"deleted": 0, "is_katta_payment": 1},
                            pluck="katta_receipt_no"
                        )
                    used_receipts = set(x for x in used_records if isinstance(x, int))
                    all_receipts = set(range(int(katta_data.page_number_from), int(katta_data.page_number_to) + 1))
                    unused_receipts = sorted(all_receipts - used_receipts)
                    katta_data["unused_receipts"] = str(unused_receipts)
                results.append(katta_data)

        return {
            "results": results,
        } 
    except Exception as e:
            trade_log_error("Trade License List for Katta Page", frappe.get_traceback())


@frappe.whitelist()
def fetch_collection_katta_details(for_excel=False, for_pdf=False, **filters):
    try:
        conditions = {}
        if not(for_excel or for_pdf):
            filters = json.loads(filters["filters"])
            if filters.get("ulb_city_code"):
                conditions["ulb"] = filters.get("ulb_city_code")
            if filters.get("book_number"):
                conditions["katta_book_no"] = filters.get("book_number")
        else:
            if filters.get("ulb_city_code"):
                conditions["ulb"] = filters.get("ulb_city_code")
            if filters.get("book_number"):
                conditions["katta_book_no"] = filters.get("book_number")
        trade_records = frappe.get_all(
            "Trade Collection",
            filters=conditions,
            fields=["*"]
        )
        results = []
        if trade_records:
            for katta_data in trade_records:
                results.append(katta_data)
        if for_excel == 'true':   
            return generate_excel(results, "Katta Trade Report", "collection_summary", filters.get("assessment_year"), filters.get("ulb_city_code"))
        if for_pdf == 'true':
            return generate_pdf(results, "Katta Trade Report", "collection_summary", filters.get("assessment_year"), filters.get("ulb_city_code"))
        
        return {
            "results": results
        } 
    except Exception as e:
            trade_log_error("Trade License List for Katta Page", frappe.get_traceback())



def generate_excel(results, report_title, type_of_report, assessment_year, ULB):

    workbook = openpyxl.Workbook()
    worksheet = workbook.active
    worksheet.title = report_title

    if results and type_of_report == "collection_summary":
        headers = ["Katta Number", "Katta Receipt No", "Cashier Name", "Receipt No.", "Registration No.", "Firm Name", "Total", "Collection Date", "User ID", "Pay Type", "Posting Date"]
        worksheet.append(headers)

        # Preparing data similar to JS
        data_rows = [
            [
                result.get("katta_book_no"),
                result.get("katta_receipt_no"),
                result.get("katta_collection_user"),
                result.get("cashdesk_id") or "",
                result.get("registration_no"),
                result.get("firm_name"),
                result.get("total_paid"),
                result.get("katta_receipt_date"),
                result.get("katta_collection_user"),
                result.get("payment_mode"),
                result.get("katta_receipt_date")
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
def generate_pdf(trade_records, report_title, title, assessment_year, ulb):
    
    try:
        html_content = frappe.render_template("trade_license/templates/pdf_template/mis_katta_trade_report.html", {
            "transactions": trade_records,
            "title": title,
            "assessment_year":assessment_year,
            "ulb" : ulb,
            "report_date" :  datetime.today().strftime('%d-%m-%Y')
        })
        pdf = get_pdf(html_content, {"orientation": "Landscape"})
        frappe.local.response.filename = f"{report_title}_{assessment_year}.pdf"
        frappe.local.response.filecontent = pdf
        frappe.local.response.type = "download"

        return frappe.local.response
    except Exception as e:
            trade_log_error("Generate Katta Pdf", frappe.get_traceback())