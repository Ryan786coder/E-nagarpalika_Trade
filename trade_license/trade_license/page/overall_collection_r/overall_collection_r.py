from frappe import _
import frappe
import json
from trade_license.utils.common import trade_log_error
from frappe.utils.pdf import get_pdf
from io import BytesIO
import openpyxl
from erpnext.accounts.utils import get_fiscal_year
from frappe.utils import nowdate
from trade_license.utils.common import (
    trade_log_error, get_logo, get_address_from_registration_no, get_address_from_application,certificate_exists,
	generate_certificate_pdf, download_collection_receipt, get_trade_values, create_demand_settlement_record)

import pandas as pd
import weasyprint
from frappe.utils import cstr
from frappe.utils import now_datetime, random_string


@frappe.whitelist()
def fetch_trd_ocollection_data(filters=None, page=1, page_size=20, for_excel=False, for_pdf=False):
    import json
    from frappe.utils import nowdate

    filters = json.loads(filters)
    page = int(page)
    page_size = int(page_size)

    if for_pdf or for_excel:
        start = 0
        limit_page_length = None
    else:
        start = (page - 1) * page_size
        limit_page_length = page_size

    conditions = []
    values = []

    # Base conditions
    conditions.extend([
        "d.cleared = %s",
        "d.deleted = %s"
    ])
    values.extend([0, 0])

    # Dynamic filters
    if filters.get("ulb_city_code"):
        conditions.extend(["m.ulb = %s", "d.ulb = %s"])
        values.extend([filters["ulb_city_code"], filters["ulb_city_code"]])

    if filters.get("registration_no"):
        conditions.append("m.name LIKE %s")
        values.append(f"%{filters['registration_no']}%")

    if filters.get("ward"):
        conditions.append("m.ward = %s")
        values.append(filters["ward"])

    if filters.get("zone"):
        conditions.append("m.zone = %s")
        values.append(filters["zone"])

    # Assessment Year Range
    assessment_year_range = []
    if filters.get("from_assessment_year") and filters.get("to_assessment_year"):
        assessment_year_range = generate_assessment_years(
            filters["from_assessment_year"], filters["to_assessment_year"]
        )
        placeholders = ', '.join(['%s'] * len(assessment_year_range))
        conditions.append(f"d.assessment_year IN ({placeholders})")
        values.extend(assessment_year_range)
        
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
        
        placeholders = ', '.join(['%s'] * len(allowed_trade_licenses))
        conditions.append(f"m.name IN ({placeholders})")
        values.extend(allowed_trade_licenses)

    where_clause = " AND ".join(conditions)

    # Current fiscal year
    current_assessment_year = get_fiscal_year(nowdate())[0]

    # Main query
    main_query = f"""
    SELECT 
        m.name as trade_license,
        m.owner_name as trader_name,
        m.firm_name,
        m.ulb,
        m.ward,
        m.zone,
        m.mobile,
        m.trade_type_name as trade_type,
        m.firm_type,
        SUM(CASE WHEN d.assessment_year = %s THEN d.demand_amount ELSE 0 END) as current_amount,
        SUM(CASE WHEN d.demand_type IN ('PV', 'P') THEN d.demand_amount ELSE 0 END) as penalty,
        SUM(CASE WHEN d.assessment_year != %s AND d.demand_type NOT IN ('PV', 'P') THEN d.demand_amount ELSE 0 END) as arrear_amount,
        SUM(d.demand_amount) as total_amount
    FROM `tabTrade License Master` m
    JOIN `tabTrade Demand` d ON m.name = d.trade_license AND m.ulb = d.ulb
    WHERE {where_clause}
    GROUP BY m.name, m.owner_name, m.firm_name, m.ulb, m.ward, m.zone
    ORDER BY m.creation DESC
    """

    query_values = [current_assessment_year, current_assessment_year] + values


    records = frappe.db.sql(main_query, query_values, as_dict=True)


    if not records:
        return {"results": [], "total_results": 0}

    processed_records = []

    for record in records:
        trade_license = record.get('trade_license')

        # Filter by paid amount > 0
        if assessment_year_range:
            total_paid_data = frappe.db.get_all(
                "Trade Collection",
                filters={
                    "registration_no": trade_license,
                    "assessment_year": ["in", assessment_year_range]
                },
                fields=["SUM(total_paid) as total_paid"]
            )
        else:
            total_paid_data = frappe.db.get_all(
                "Trade Collection",
                filters={"registration_no": trade_license},
                fields=["SUM(total_paid) as total_paid"]
            )

        total_paid_amount = (
            float(total_paid_data[0]["total_paid"])
            if total_paid_data and total_paid_data[0]["total_paid"]
            else 0
        )

        if total_paid_amount == 0:
            continue

        record["total_paid_amount"] = total_paid_amount
        record["address"] = get_address_from_registration_no(trade_license)

        # Convert IDs to names
        if record.get('ward'):
            record['ward'] = frappe.db.get_value("Ward", record['ward'], "ward_name")

        if record.get('zone'):
            record['zone'] = frappe.db.get_value("Zone", record['zone'], "zone_name")

        if record.get('firm_type'):
            record['firm_type'] = frappe.db.get_value("Type of firms", record['firm_type'], "type_of_firm")

        processed_records.append(record)

    # Total after filtering
    total_results = len(processed_records)

    # Apply pagination after filtering
    if not (for_excel or for_pdf):
        start_index = (page - 1) * page_size
        end_index = start_index + page_size
        processed_records = processed_records[start_index:end_index]

    if for_excel:
        return generate_excel(processed_records, filters.get("ulb_city_code"))

    if for_pdf:
        return generate_pdf(
            processed_records,
            filters.get("from_assessment_year"),
            filters.get("to_assessment_year"),
            "Trade Overall Collection Report",
            "collection_summary",
            filters.get("ulb_city_code")
        )

    return {
        "results": processed_records,
        "total_results": total_results
    }



def generate_assessment_years(from_year, to_year):
    from_start = int(from_year.split("-")[0])
    to_start = int(to_year.split("-")[0])
    return [f"{year}-{str(year+1)[-2:]}" for year in range(from_start, to_start+1)]



def generate_excel(results,ulb):
    if len(results) > 10:
        frappe.enqueue(
            method=generate_excel_background,
            queue='long',
            job_name='Generate Trade Collection Excel',
            timeout=30000,
            results=results,  
            ulb=ulb,
            now=False
        )
    else:
        return generate_excel_foreground(results)
    
@frappe.whitelist()
def generate_excel_background(results, ulb):
    try:
        clean_results = [dict(record) for record in results]
        column_order = [
             "ulb", "trade_license", "trader_name", "firm_name","mobile","address","trade_type","firm_type",
            "current_amount","penalty","arrear_amount","total_paid_amount"
        ]
        column_headers = {
            "ulb": "ULB Code",
            "trade_license": "Trade ID",
            "trader_name": "Consumer Name",
            "firm_name": "Firm Name",
            "mobile": "Mobile Number",
            "address": "Address",
            "trade_type": "Trade Type",
            "firm_type": "Firm Type",
            "current_amount": "Current Amount",
            "penalty": "Penalty",
            "arrear_amount": "Arrear Amount",
            "total_paid_amount": "Total Paid Amount"
        }
        df = pd.DataFrame(clean_results)
        df = df[column_order].rename(columns=column_headers)
        for col in df.columns:
            df[col] = df[col].apply(lambda x: str(x) if isinstance(x, (dict, list, tuple)) else x)

        excel_file = BytesIO()
        df.to_excel(excel_file, index=False, sheet_name="Trade Collection MIS")
        excel_file.seek(0)
        
        timestamp = now_datetime().strftime("%Y%m%d%H%M%S")
        unique_id = random_string(6)
        zip_filename = f"Trade-Collection-Excel-{timestamp}-{unique_id}.xlsx"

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
        log = frappe.new_doc("Overall Collection MIS Logs")
        log.user = frappe.session.user
        log.consumer_list_pdf = file_doc.file_url
        log.ulb = ulb
        log.status = "Completed"
        log.file_type = "Excel"
        log.flags.ignore_links = True
        log.flags.ignore_mandatory = True
        log.insert()
    except Exception:
        frappe.log_error(frappe.get_traceback(), "Failed to save Excel log")
        
def generate_excel_foreground(results):
    clean_results = [dict(record) for record in results]
    column_order = [
             "ulb", "trade_license", "trader_name", "firm_name","mobile","address","trade_type","firm_type",
            "current_amount","penalty","arrear_amount","total_paid_amount"
        ]
    column_headers = {
        "ulb": "ULB Code",
        "trade_license": "Trade ID",
        "trader_name": "Consumer Name",
        "firm_name": "Firm Name",
        "mobile": "Mobile Number",
        "address": "Address",
        "trade_type": "Trade Type",
        "firm_type": "Firm Type",
        "current_amount": "Current Amount",
        "penalty": "Penalty",
        "arrear_amount": "Arrear Amount",
        "total_paid_amount": "Total Paid Amount"
    }

    df = pd.DataFrame(clean_results)
    df = df[column_order].rename(columns=column_headers)
    for col in df.columns:
        df[col] = df[col].apply(lambda x: str(x) if isinstance(x, (dict, list, tuple)) else x)

    excel_file = BytesIO()
    df.to_excel(excel_file, index=False, sheet_name="Trade Collection MIS")
    excel_file.seek(0)

    frappe.local.response.filename = "Trade_CollectionMIS.xlsx"
    frappe.local.response.filecontent = excel_file.getvalue()
    frappe.local.response.type = "download"

    return frappe.local.response




def generate_pdf(trade_records, from_assessment_year, to_assessment_year, report_title, title,ulb):
    if len(trade_records) > 10:
        # Enqueue background job
        frappe.enqueue(
            method=generate_pdf_background,
            queue='long',
            job_name='Generate Trade Overall Collection PDF',
            timeout=30000,
            results=trade_records,
            ulb=ulb,
            from_assessment_year=from_assessment_year,
            to_assessment_year=to_assessment_year,
            title=title,
            now=False  # ensures it runs in background
        )
    else:
        return generate_pdf_sync(trade_records, from_assessment_year, to_assessment_year, report_title, title,ulb)
    
@frappe.whitelist()
def generate_pdf_background(results,from_assessment_year, to_assessment_year, title,ulb):
    required_fields = [
        "ulb", "trade_license", "trader_name", "firm_name","mobile","address","trade_type","firm_type",
        "current_amount","penalty","arrear_amount","total_paid_amount" 
    ]

    optimized_results = [
        {key: cstr(result.get(key, "")) for key in required_fields}
        for result in results
    ]

    html_content = frappe.render_template(
        "trade_license/templates/pdf_template/mis_overall_collection_report.html",
            {"transactions": optimized_results,
            "from_date": from_assessment_year,
            "to_date": to_assessment_year,
            "title": title}
    )

    css = weasyprint.CSS(string="""@page { size: A4 landscape; margin: 1cm; }""")
    pdf_file = weasyprint.HTML(string=html_content).write_pdf(stylesheets=[css])
    
    timestamp = now_datetime().strftime("%Y%m%d%H%M%S")
    unique_id = random_string(6)
    zip_filename = f"Trade-Collection-MIS-{timestamp}-{unique_id}.pdf"
    
    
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
        pdf_log = frappe.new_doc("Overall Collection MIS Logs")
        pdf_log.user = frappe.session.user
        pdf_log.consumer_list_pdf = file_doc.file_url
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
        

def generate_pdf_sync(results, from_assessment_year, to_assessment_year, report_title, title,ulb):
    required_fields = [
        "ulb", "trade_license", "trader_name", "firm_name","mobile","address","trade_type","firm_type",
        "current_amount","penalty","arrear_amount","total_paid_amount"
    ]

    optimized_results = [
        {key: cstr(result.get(key, "")) for key in required_fields}
        for result in results
    ]

    html_content = frappe.render_template(
        "trade_license/templates/pdf_template/mis_overall_collection_report.html",
            {"transactions": optimized_results,
            "from_date": from_assessment_year,
            "to_date": to_assessment_year,
            "title": title}
    )

    css = weasyprint.CSS(string="""@page { size: A4 landscape; margin: 1cm; }""")
    pdf_file = weasyprint.HTML(string=html_content).write_pdf(stylesheets=[css])

    frappe.local.response.filename = f"{report_title}_{from_assessment_year}_{to_assessment_year}.pdf"
    frappe.local.response.filecontent = pdf_file
    frappe.local.response.type = "download"

    return frappe.local.response


@frappe.whitelist()
def cl_downloaded_pdfs(ulb):
    logs = frappe.get_all("Overall Collection MIS Logs", filters={"ulb":ulb, "user": frappe.session.user}, fields = ["*"])
    return logs

    
    