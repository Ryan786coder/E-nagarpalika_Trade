from frappe import _
import frappe
import json
from trade_license.utils.common import trade_log_error,get_address_from_registration_no
from datetime import datetime
from frappe.utils.pdf import get_pdf
from io import BytesIO
import openpyxl
from frappe.query_builder import DocType
from pypika.functions import Count
import pandas as pd
import weasyprint
from frappe.utils import now_datetime, random_string
from frappe.utils import cstr

@frappe.whitelist()
def fetch_trade_item_filtered_data(
    page=1,
    page_size=25,
    for_excel=False,
    for_pdf=False,
    **filters
):
    page = int(page)
    page_size = int(page_size)

    start = 0 if (for_pdf or for_excel) else (page - 1) * page_size
    limit = None if (for_pdf or for_excel) else page_size

    TradeLicense = DocType("Trade License Master")
    TradeItem = DocType("Trade Item")
    TradeType = DocType("Trade Type")
    FirmType = DocType("Type of firms")
    Ward = DocType("Ward")
    Zone = DocType("Zone")

    user_roles = frappe.get_roles(frappe.session.user)
    is_chicken_fish_hod = "Trade HOD - Chicken/Fish Vendor" in user_roles

    allowed_trade_licenses = None
    if is_chicken_fish_hod:
        allowed_trade_licenses = frappe.get_all(
            "Trade License Master",
            filters={"trade_type": "06"},
            pluck="name"
        )

        if not allowed_trade_licenses:
            return {"results": [], "total_results": 0}

    query = (
        frappe.qb.from_(TradeLicense)
        .join(TradeItem).on(TradeLicense.name == TradeItem.parent)
        .join(TradeType).on(TradeLicense.trade_type == TradeType.name)
        .join(FirmType).on(TradeLicense.firm_type == FirmType.name)
        .join(Ward).on(TradeLicense.ward == Ward.ward)
        .join(Zone).on(TradeLicense.zone == Zone.zone)
        .select(
            TradeLicense.name.as_("trade_license"),
            TradeItem.item_code,
            TradeItem.description,
            TradeLicense.firm_name,
            TradeType.type.as_("trade_type"),
            FirmType.type_of_firm.as_("firm_type"),
            TradeLicense.owner_name,
            Ward.ward_name.as_("ward"),
            Zone.zone_name.as_("zone"),
            TradeLicense.street,
            TradeLicense.mobile
        )
    )

    conditions = TradeLicense.ulb == filters.get("ulb_city_code")

    if filters.get("item_code"):
        conditions &= TradeItem.item_code == filters["item_code"]

    if filters.get("ward"):
        conditions &= TradeLicense.ward == filters["ward"]

    if filters.get("zone"):
        conditions &= TradeLicense.zone == filters["zone"]

    if filters.get("registration_no"):
        conditions &= TradeLicense.name == filters["registration_no"]

    if filters.get("from_date") and filters.get("to_date"):
        conditions &= TradeLicense.application_date.between(
            filters["from_date"], filters["to_date"]
        )

    if allowed_trade_licenses:
        conditions &= TradeLicense.name.isin(allowed_trade_licenses)

    query = query.where(conditions)

    count_query = (
        frappe.qb.from_(TradeLicense)
        .join(TradeItem).on(TradeLicense.name == TradeItem.parent)
        .where(conditions)
        .select(Count(TradeItem.name).as_("total"))
    )

    total_results = count_query.run()[0][0]

    
    if limit:
        query = query.limit(limit).offset(start)

    results = query.run(as_dict=True)

    
    for row in results:
        if row.get("trade_license"):
            row["address"] = get_address_from_registration_no(
                row["trade_license"]
            )

    
    if for_excel:
        return generate_excel(
            results,
            "Item Wise Trade Report",
            "collection_summary",
            filters.get("ulb_city_code")
        )

    if for_pdf:
        return generate_pdf(
            results,
            "Item Wise Trade Report",
            "collection_summary",
            filters.get("ulb_city_code")
        )

    return {
        "results": results,
        "total_results": total_results
    }


def generate_excel(results,report_title, type_of_report, ulb):
    if len(results) > 10:
        frappe.enqueue(
            method=generate_excel_background,
            queue='long',
            job_name='Generate Trade Itemwise MIS Excel',
            timeout=30000,
            results=results,  
            ulb=ulb,
            report_title=report_title,
            type_of_report=type_of_report,
            now=False
        )
    else:
        return generate_excel_foreground(results, report_title, type_of_report)


@frappe.whitelist()
def generate_excel_background(results,report_title, type_of_report, ulb):
    try:
        clean_results = [dict(record) for record in results]
        column_order = [
            "trade_license", "item_code", "description", "firm_name","trade_type", "firm_type",
            "owner_name", "ward", "zone", "address", "mobile"
        ]
        column_headers = {
            "trade_license": "Registration No.",
            "item_code": "Item Code",
            "description": "Item Name",
            "firm_name": "Firm Name",
            "trade_type": "Trade Type",
            "firm_type": "Trade of Firm",
            "owner_name": "Owner Name",
            "ward": "Ward",
            "zone": "Zone",
            "address": "Address",
            "mobile": "Mobile No."
        }
        df = pd.DataFrame(clean_results)
        df = df[column_order].rename(columns=column_headers)
        for col in df.columns:
            df[col] = df[col].apply(lambda x: str(x) if isinstance(x, (dict, list, tuple)) else x)

        excel_file = BytesIO()
        df.to_excel(excel_file, index=False, sheet_name="Trade Itemwise List MIS")
        excel_file.seek(0)
        
        timestamp = now_datetime().strftime("%Y%m%d%H%M%S")
        unique_id = random_string(6)
        zip_filename = f"Itemwise-List-MIS-Excel-{timestamp}-{unique_id}.xlsx"

        # Save to file system
        file_doc = frappe.get_doc({
            "doctype": "File",
            "file_name": zip_filename,
            "is_private": 1,
            "content": excel_file.getvalue(),
        }).insert(ignore_permissions=True)

        save_excel_log(file_doc, ulb)

        frappe.publish_realtime(
            event="excel_generation_complete",
            message={"file_url": file_doc.file_url}
        )

    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Excel Background Generation Failed")
        


def save_excel_log(file_doc, ulb):
    try: 
        log = frappe.new_doc("Item Wise List MIS Logs")
        log.user = frappe.session.user
        log.itemwise_list_pdf = file_doc.file_url
        log.ulb = ulb
        log.status = "Completed"
        log.file_type = "Excel"
        log.flags.ignore_links = True
        log.flags.ignore_mandatory = True
        log.insert()
    except Exception:
        frappe.log_error(frappe.get_traceback(), "Failed to save Excel log")
        
        
def generate_excel_foreground(results, report_title, type_of_report):
    workbook = openpyxl.Workbook()
    worksheet = workbook.active
    worksheet.title = report_title

    if results and type_of_report == "collection_summary":
        headers = ["Registration No.", "Item Code", "Item Name", "Firm Name", "Trade Type", "Trade Of Firm", "Owner Name", "Ward", "Zone","Address", "Mobile No."]
        worksheet.append(headers)

        data_rows = [
            [
                result.get("trade_license"),
                result.get("item_code"),
                result.get("description"),
                result.get("firm_name"),
                result.get("trade_type") or "",
                result.get("firm_type"),
                result.get("owner_name"),
                result.get("ward"),
                result.get("zone"),
                result.get("address"),
                result.get("mobile"),
                # result.get("valid_from"),
                # result.get("valid_to")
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


def generate_pdf(trade_records, report_title, title=None, ulb=None):
    if len(trade_records) > 10:
        # Enqueue background job
        frappe.enqueue(
            method=generate_pdf_background,
            queue='long',
            job_name='Generate Trade Item Wise MIS PDF',
            timeout=30000,
            results=trade_records,
            title=title,
            ulb=ulb,
            now=False  # ensures it runs in background
        )
    else:
        return generate_pdf_sync(trade_records, report_title, title=None)


@frappe.whitelist()
def generate_pdf_background(results,title,ulb):
    required_fields = [
        "trade_license", "item_code", "description", "firm_name", 
        "trade_type", "firm_type", "owner_name", "ward", "zone", "address",
        "mobile"
    ]

    optimized_results = [
        {key: cstr(result.get(key, "")) for key in required_fields}
        for result in results
    ]

    html_content = frappe.render_template(
        "trade_license/templates/pdf_template/mis_item_wise_trade_report.html",
        {"transactions": optimized_results,"title":title}
    )

    css = weasyprint.CSS(string="""@page { size: A4 landscape; margin: 1cm; }""")
    pdf_file = weasyprint.HTML(string=html_content).write_pdf(stylesheets=[css])
    
    timestamp = now_datetime().strftime("%Y%m%d%H%M%S")
    unique_id = random_string(6)
    zip_filename = f"ItemWise-MIS-{timestamp}-{unique_id}.pdf"
    
    
    # Save file to file system or as File doctype
    file_doc = frappe.get_doc({
        "doctype": "File",
        "file_name": zip_filename,
        "is_private": 1,
        "content": pdf_file,
    }).insert(ignore_permissions=True)
    
    save_pdf_log(file_doc,ulb)

    # Notify user via email or system notification (optional)
    frappe.publish_realtime(
        event='pdf_generation_complete',
        message={"file_url": file_doc.file_url}
    )
    
def save_pdf_log(file_doc,ulb):
    try: 
        pdf_log = frappe.new_doc("Item Wise List MIS Logs")
        pdf_log.user = frappe.session.user
        pdf_log.itemwise_list_pdf = file_doc.file_url
        pdf_log.ulb=ulb
        pdf_log.status = "Completed"
        pdf_log.file_type = "PDF"
        pdf_log.flags.ignore_links = True
        pdf_log.flags.ignore_mandatory = True
        pdf_log.insert()

        return pdf_log
    except Exception as e:
        pdf_log.status = "Failed"
        pdf_log.error = frappe.get_traceback()
        pdf_log.save()
        
        
@frappe.whitelist()
def generate_pdf_sync(trade_records, report_title, title=None):
    required_fields = [
        "trade_license", "item_code", "description", "firm_name", 
        "trade_type", "firm_type", "owner_name", "ward", "zone", "address",
        "mobile"
    ]
    
    optimized_results = [
        {key: cstr(result.get(key, "")) for key in required_fields}
        for result in trade_records
    ]

    html_content = frappe.render_template(
        "trade_license/templates/pdf_template/mis_item_wise_trade_report.html",
        {"transactions": optimized_results,"title":title}
    )
    
    css = weasyprint.CSS(string="""@page { size: A4 landscape; margin: 1cm; }""")
    pdf_file = weasyprint.HTML(string=html_content).write_pdf(stylesheets=[css])

    frappe.local.response.filename = f"{report_title}.pdf"
    frappe.local.response.filecontent = pdf_file
    frappe.local.response.type = "download"

    return frappe.local.response

            
            
@frappe.whitelist()
def cl_downloaded_pdfs(ulb):
    logs = frappe.get_all("Item Wise List MIS Logs", filters={"ulb":ulb, "user": frappe.session.user}, fields = ["*"])
    return logs