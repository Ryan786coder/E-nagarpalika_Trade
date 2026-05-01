from frappe import _
import frappe
import json
from trade_license.utils.common import trade_log_error
from frappe.utils.pdf import get_pdf
from io import BytesIO
import openpyxl
import pandas as pd
from erpnext.accounts.utils import get_fiscal_year
from frappe.utils import nowdate
import weasyprint
from frappe.utils import cstr
from frappe.utils.file_manager import save_file,save_file_on_filesystem
from frappe.utils import now_datetime, random_string
import zipfile, io, json


@frappe.whitelist()
def fetch_trd_defalter_filtered_data(page=1, page_size=25, for_excel=False, for_pdf=False, **filters):

    try:
        page = int(page)
        page_size = int(page_size)
        start = (page - 1) * page_size

        conditions = ["d.cleared = %s", "d.deleted = %s", "m.status!='Permanent Freeze'"]
        values = [0, 0]

        if filters.get("ulb_city_code"):
            conditions.append("m.ulb = %s")
            values.append(filters["ulb_city_code"])

        if filters.get("registration_no"):
            conditions.append("m.name LIKE %s")
            values.append(f"%{filters['registration_no']}%")

        if filters.get("ward"):
            conditions.append("m.ward = %s")
            values.append(filters["ward"])

        if filters.get("zone"):
            conditions.append("m.zone = %s")
            values.append(filters["zone"])

        if filters.get("to_assessment_year"):
            conditions.append("d.assessment_year <= %s")
            values.append(filters["to_assessment_year"])

        user_roles = frappe.get_roles()
        if "Trade HOD - Chicken/Fish Vendor" in user_roles:
            conditions.append("m.trade_type = '06'")

        where_clause = " AND ".join(conditions)

        current_assessment_year = get_fiscal_year(nowdate())[0]

        base_query = f"""
            FROM `tabTrade License Master` m
            JOIN `tabTrade Demand` d 
                ON m.name = d.trade_license AND m.ulb = d.ulb
            LEFT JOIN `tabWard` w ON w.name = m.ward
            LEFT JOIN `tabZone` z ON z.name = m.zone
            WHERE {where_clause}
        """

        # Count query
        count_query = f"""
            SELECT COUNT(DISTINCT m.name) as total_count
            {base_query}
        """

        total_records = frappe.db.sql(
            count_query,
            values,
            as_dict=True
        )[0].total_count

        # Main query
        data_query = f"""
            SELECT 
                m.name AS trade_license,
                m.owner_name AS trader_name,
                m.firm_name,
                m.ulb,
                w.ward_name AS ward,
                z.zone_name AS zone,
                m.mobile,

                SUM(CASE 
                    WHEN d.assessment_year = %s 
                    AND d.demand_type NOT IN ('PV','P')
                    THEN d.demand_amount ELSE 0
                END) AS current_amount,

                SUM(CASE 
                    WHEN d.demand_type IN ('PV','P')
                    THEN d.demand_amount ELSE 0
                END) AS penalty,

                SUM(CASE 
                    WHEN d.assessment_year != %s 
                    AND d.demand_type NOT IN ('PV','P')
                    THEN d.demand_amount ELSE 0
                END) AS arrear_amount,

                SUM(d.demand_amount) AS total_amount

            {base_query}

            GROUP BY m.name
            ORDER BY m.creation DESC
        """

        query_values = [current_assessment_year, current_assessment_year] + values

        if not (for_excel or for_pdf):
            data_query += " LIMIT %s OFFSET %s"
            query_values += [page_size, start]

        records = frappe.db.sql(data_query, query_values, as_dict=True)

        if not records:
            return {"results": [], "total_results": 0}

        
        if for_excel:
            return generate_excel(records, "Trade Defaulter Report", "collection_summary", filters.get("ulb_city_code"))

        if for_pdf:
            return generate_pdf(
                records,
                filters.get("from_assessment_year"),
                filters.get("to_assessment_year"),
                "Trade Defaulter Report",
                "collection_summary",
                filters.get("ulb_city_code"),
            )

        return {
            "results": records,
            "total_results": total_records,
        }

    except Exception:
        trade_log_error("Trade Defaulter Report", frappe.get_traceback())
        frappe.throw(_("Error while fetching Trade Defaulter data."))
        
        
def generate_pdf(results,from_assessment_year, to_assessment_year, report_title, title, ulb):
    if len(results) > 10:
        # Enqueue background job
        frappe.enqueue(
            method=generate_pdf_background,
            queue='long',
            job_name='Generate Trade Defaulter MIS PDF',
            timeout=30000,
            results=results,
            from_assessment_year=from_assessment_year,
            to_assessment_year=to_assessment_year,
            report_title=report_title,
            title=title,
            ulb=ulb,
            now=False  # ensures it runs in background
        )
    else:
        return generate_pdf_sync(results,from_assessment_year,to_assessment_year,report_title,title)

@frappe.whitelist()
def generate_pdf_background(results,from_assessment_year,to_assessment_year,report_title,title,ulb):
    
    required_fields = [
        "ulb", "trade_license", "trader_name", "mobile","firm_name", "current_amount", "penalty", 
        "arrear_amount","total_amount","ward","zone"
    ]

    optimized_results = [
        {key: cstr(result.get(key, "")) for key in required_fields}
        for result in results
    ]

    html_content = frappe.render_template(
        "trade_license/templates/pdf_template/mis_defaulter_report.html",
        {"transactions": optimized_results,
        "from_date": from_assessment_year,
        "to_date": to_assessment_year,
        "title": title
        }
    )

    css = weasyprint.CSS(string="""@page { size: A4 landscape; margin: 1cm; }""")
    pdf_file = weasyprint.HTML(string=html_content).write_pdf(stylesheets=[css])
    
    timestamp = now_datetime().strftime("%Y%m%d%H%M%S")
    unique_id = random_string(6)
    zip_filename = f"Defaulter-List-MIS-{timestamp}-{unique_id}.pdf"
    
    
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
        pdf_log = frappe.new_doc("Trade Defaulter MIS Logs")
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
        

def generate_pdf_sync(results,from_assessment_year,to_assessment_year,report_title,title):
    try:
        required_fields = [
            "ulb", "trade_license", "trader_name","mobile", "firm_name", "current_amount", "penalty", 
            "arrear_amount","total_amount","ward","zone"
        ]

        optimized_results = [
            {key: cstr(result.get(key, "")) for key in required_fields}
            for result in results
        ]
        html_content = frappe.render_template("trade_license/templates/pdf_template/mis_defaulter_report.html", {
            "transactions": optimized_results,
            "from_date": from_assessment_year,
            "to_date": to_assessment_year,
            "title": title
            })

        css = weasyprint.CSS(string="""@page { size: A4 landscape; margin: 1cm; }""")
        pdf_file = weasyprint.HTML(string=html_content).write_pdf(stylesheets=[css])

        frappe.local.response.filename = f"{report_title}_{from_assessment_year}_{to_assessment_year}.pdf"
        frappe.local.response.filecontent = pdf_file
        frappe.local.response.type = "download"

        return frappe.local.response
    except Exception as e:
            trade_log_error("Generate Freeze Pdf", frappe.get_traceback())



# Alternative approach: If you need total count for pagination
def get_trade_defaulter_count(filters):
    """Get total count of distinct trade licenses matching the criteria"""
    conditions = []
    values = []
    
    # Base conditions
    conditions.extend([
        "d.cleared = %s",
        "d.deleted = %s"
    ])
    values.extend([0, 0])
    
    # Dynamic filters (same as above)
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
    
    if filters.get("from_assessment_year") and filters.get("to_assessment_year"):
        year_range = generate_assessment_years(filters["from_assessment_year"], filters["to_assessment_year"])
        placeholders = ', '.join(['%s'] * len(year_range))
        conditions.append(f"d.assessment_year IN ({placeholders})")
        values.extend(year_range)
    
    where_clause = " AND ".join(conditions)
    
    count_query = f"""
    SELECT COUNT(DISTINCT m.name) as total_count
    FROM `tabTrade License Master` m
    JOIN `tabTrade Demand` d ON m.name = d.trade_license AND m.ulb = d.ulb
    WHERE {where_clause}
    """
    
    result = frappe.db.sql(count_query, values, as_dict=True)
    return result[0]['total_count'] if result else 0

@frappe.whitelist()
def fetch_trd_defalter_filtered_data_bk(page=1, page_size=25, for_excel=False, for_pdf=False, **filters):
    try:
        page = int(page)
        page_size = int(page_size)
        start = 0 if for_pdf else (page - 1) * page_size
        limit_page_length = None if for_pdf else 500
        conditions = {}
        master_conditions = {}
        if filters.get("ulb_city_code"):
            conditions["ulb"] = filters["ulb_city_code"]
            master_conditions['ulb'] = filters["ulb_city_code"]
        if filters.get("registration_no"):
            conditions["trade_license"] = ["like", f"%{filters['registration_no']}%"]
            master_conditions['name'] = filters["registration_no"]
        if filters.get("ward"):
            conditions["ward"] = filters["ward"]
            master_conditions['ward'] = filters["ward"]
        if filters.get("zone"):
            conditions["zone"] = filters["zone"]   
            master_conditions['zone'] = filters["zone"]         
        if filters.get("from_assessment_year") and filters.get("to_assessment_year"):
            year_range = generate_assessment_years(filters["from_assessment_year"], filters["to_assessment_year"])
            conditions["assessment_year"] = ["in", year_range]

        conditions["cleared"] = 0
        conditions["deleted"] = 0
        trade_ids = frappe.get_list(
            "Trade License Master",
            filters=master_conditions,
            pluck="name",
            order_by="creation desc",
            limit_page_length=limit_page_length,
        )
        if trade_ids:
            conditions["trade_license"] = ["in",trade_ids]
        trade_records = frappe.get_list(
            "Trade Demand",
            filters=conditions,
            fields=[
                "trade_license","name","ulb", "ward","zone",""
                "demand_type","trader_name","assessment_year","cleared","demand_amount","deleted"
                ],
            order_by="creation desc",
            limit_page_length=limit_page_length,
        )

        results = trade_records[start:start + page_size]
        if not results:
            return []
        latest_records = {}

        for record in results:
            if record.trade_license:
                trade_license = record.trade_license
                lic_mst_doc = frappe.get_doc("Trade License Master",record.trade_license)
                if trade_license not in latest_records:
                    latest_records[trade_license] = {
                        "trade_license": trade_license,
                        "current_amount": 0,
                        "penalty": 0,
                        "arrear_amount": 0,
                        "total_amount": 0,
                    }

                demand_amount = record.demand_amount or 0
                current_assessment_year = get_fiscal_year(nowdate())[0]

                if (current_assessment_year == record.assessment_year) is True:
                    latest_records[trade_license]["current_amount"] += demand_amount
                elif record.demand_type == "PV" or record.demand_type == "P":
                    latest_records[trade_license]["penalty"] += demand_amount
                else:
                    latest_records[trade_license]["arrear_amount"] += demand_amount

                latest_records[trade_license]["trader_name"] = lic_mst_doc.owner_name
                latest_records[trade_license]["firm_name"] = lic_mst_doc.firm_name
                latest_records[trade_license]["total_amount"] += demand_amount
                latest_records[trade_license]["ulb"] = record.ulb
                if lic_mst_doc.ward:
                    latest_records[trade_license]["ward"] = frappe.db.get_value("Ward", lic_mst_doc.ward, "ward_name") if lic_mst_doc.ward else None
                if lic_mst_doc.zone:
                    latest_records[trade_license]["zone"] = frappe.db.get_value("Zone", lic_mst_doc.zone, "zone_name") if lic_mst_doc.zone else None

        pagination_aggregated_records = list(latest_records.values())
        if (for_excel or for_pdf):
            for record in trade_records:
                if record.trade_license:
                    trade_license = record.trade_license
                    lic_mst_doc = frappe.get_doc("Trade License Master",record.trade_license)
                    if trade_license not in latest_records:
                        latest_records[trade_license] = {
                            "trade_license": trade_license,
                            "current_amount": 0,
                            "penalty": 0,
                            "arrear_amount": 0,
                            "total_amount": 0,
                        }

                    demand_amount = record.demand_amount or 0
                    current_assessment_year = get_fiscal_year(nowdate())[0]

                    if (current_assessment_year == record.assessment_year) is True:
                        latest_records[trade_license]["current_amount"] += demand_amount
                    elif record.demand_type == "PV" or record.demand_type == "P":
                        latest_records[trade_license]["penalty"] += demand_amount
                    else:
                        latest_records[trade_license]["arrear_amount"] += demand_amount

                    latest_records[trade_license]["trader_name"] = lic_mst_doc.owner_name
                    latest_records[trade_license]["firm_name"] = lic_mst_doc.firm_name
                    latest_records[trade_license]["total_amount"] += demand_amount
                    latest_records[trade_license]["ulb"] = record.ulb
                    if lic_mst_doc.ward:
                        latest_records[trade_license]["ward"] = frappe.db.get_value("Ward", lic_mst_doc.ward, "ward_name") if lic_mst_doc.ward else None
                    if lic_mst_doc.zone:
                        latest_records[trade_license]["zone"] = frappe.db.get_value("Zone", lic_mst_doc.zone, "zone_name") if lic_mst_doc.zone else None

            aggregated_records = list(latest_records.values())
        
            if for_excel:
                return generate_excel(aggregated_records, "Trade Defaulter Report", "collection_summary")
            if for_pdf:
                return generate_pdf(aggregated_records, filters.get("from_assessment_year"), filters.get("to_assessment_year"), "Trade Defaulter Report", "collection_summary")

        total_results = len(trade_records)
        return {
            "results": pagination_aggregated_records,
            "total_results": total_results
            }

    
    except Exception as e:
        trade_log_error("Trade Freeze Report Page", frappe.get_traceback())


def generate_assessment_years(from_year, to_year):
    from_start = int(from_year.split("-")[0])
    to_start = int(to_year.split("-")[0])
    return [f"{year}-{str(year+1)[-2:]}" for year in range(from_start, to_start+1)]



def generate_excel(results,report_title, type_of_report,ulb):
    if len(results) > 10:
        frappe.enqueue(
            method=generate_excel_background,
            queue='long',
            job_name='Generate Trade Defaulter MIS Excel',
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
            "ulb", "trade_license", "trader_name", "mobile","firm_name", "current_amount", "penalty", 
            "arrear_amount","total_amount","ward","zone"
        ]
        column_headers = {
            "ulb": "ULB Code",
            "trade_license": "Trade ID",
            "trader_name": "Consumer Name",
            "mobile": "Mobile Number",
            "firm_name": "Firm Name",
            "current_amount": "Current Amount",
            "penalty": "Penalty",
            "arrear_amount": "Arrear Amount",
            "total_amount": "Total Due Amount",
            "ward": "Ward",
            "zone": "Zone"
        }
        df = pd.DataFrame(clean_results)
        df = df[column_order].rename(columns=column_headers)
        for col in df.columns:
            df[col] = df[col].apply(lambda x: str(x) if isinstance(x, (dict, list, tuple)) else x)

        excel_file = BytesIO()
        df.to_excel(excel_file, index=False, sheet_name="Trade Defaulter MIS")
        excel_file.seek(0)
        
        timestamp = now_datetime().strftime("%Y%m%d%H%M%S")
        unique_id = random_string(6)
        zip_filename = f"Defaulter-List-MIS-Excel-{timestamp}-{unique_id}.xlsx"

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
        log = frappe.new_doc("Trade Defaulter MIS Logs")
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
            "ulb", "trade_license", "trader_name", "mobile","firm_name", "current_amount", "penalty", 
            "arrear_amount","total_amount","ward","zone"
    ]
    column_headers = {
        "ulb": "ULB Code",
        "trade_license": "Trade ID",
        "trader_name": "Consumer Name",
        "mobile": "Mobile Number",
        "firm_name": "Firm Name",
        "current_amount": "Current Amount",
        "penalty": "Penalty",
        "arrear_amount": "Arrear Amount",
        "total_amount": "Total Due Amount",
        "ward": "Ward",
        "zone": "Zone"
    }

    df = pd.DataFrame(clean_results)
    df = df[column_order].rename(columns=column_headers)
    for col in df.columns:
        df[col] = df[col].apply(lambda x: str(x) if isinstance(x, (dict, list, tuple)) else x)

    excel_file = BytesIO()
    df.to_excel(excel_file, index=False, sheet_name="Trade Defaulter List MIS")
    excel_file.seek(0)

    frappe.local.response.filename = "Trade_DefaulterMIS.xlsx"
    frappe.local.response.filecontent = excel_file.getvalue()
    frappe.local.response.type = "download"

    return frappe.local.response

                    


            
@frappe.whitelist()
def cl_downloaded_pdfs(ulb):
    logs = frappe.get_all("Trade Defaulter MIS Logs", filters={"ulb":ulb, "user": frappe.session.user}, fields = ["*"])
    return logs
