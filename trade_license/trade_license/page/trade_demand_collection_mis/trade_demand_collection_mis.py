
import frappe
from frappe.utils.pdf import get_pdf
from trade_license.utils.common import trade_log_error
from frappe.utils import (now_datetime,format_datetime,flt)
import openpyxl
from io import BytesIO
import openpyxl
from trade_license.utils.common import trade_log_error,get_logo
from frappe import _
from openpyxl.styles import Font


@frappe.whitelist()
def trade_ward_wise_demand_vs_collection(page=1, page_size=20, for_excel=False, for_pdf=False, **filters):
    try:
        page, page_size = int(page), int(page_size)
        start = 0 if for_excel or for_pdf else (page - 1) * page_size

        if isinstance(filters, str):
            filters = frappe.parse_json(filters)

        year = filters.get("year")
        if not year:
            frappe.throw(_("Assessment year is required."))

        # Demand filters
        demand_filters = {"docstatus": 0, "assessment_year": year}
        collection_filters = {"docstatus": 0, "assessment_year": year}

        if filters.get("ulb_city_code"):
            demand_filters["ulb"] = filters["ulb_city_code"]
            collection_filters["ulb"] = filters["ulb_city_code"]

        # Get demand totals grouped by trade_license
        current_demands = frappe.get_list(
            "Trade Demand",
            filters=demand_filters,
            fields=["trade_license", "sum(demand_amount) as demand_amount"],
            group_by="trade_license"
        )
        current_demand_map = {d.trade_license: d.demand_amount or 0 for d in current_demands}

        # Get collection totals grouped by registration_no
        collections = frappe.get_list(
            "Trade Collection",
            filters=collection_filters,
            fields=["registration_no", "sum(total_paid) as collection_amount"],
            group_by="registration_no"
        )
        collection_map = {c.registration_no: c.collection_amount or 0 for c in collections}

        # Combine license IDs from demand and collection
        relevant_licenses = list(set(current_demand_map.keys()) | set(collection_map.keys()))

        # Filter trade licenses by ward if given
        license_filters = {"name": ["in", relevant_licenses]}
        if filters.get("ward"):
            license_filters["ward"] = filters["ward"]
        if filters.get("ulb_city_code"):
            license_filters["ulb"] = filters["ulb_city_code"]
            
        #if Chicken Fish role than show only chicken/fish data
        frappe.clear_cache(user=frappe.session.user)
        user_roles = frappe.get_roles(frappe.session.user)
        
        is_chicken_fish_hod = "Trade HOD - Chicken/Fish Vendor" in user_roles
        
        if is_chicken_fish_hod:
            license_filters["trade_type"] = "06"
      

        licenses = frappe.get_all(
            "Trade License Master",
            filters=license_filters,
            fields=["name", "ward", "ulb"]
        )

        # Get arrears before the current year
        arrears_filters = {
            "docstatus": 0,
            "status": "Active",
            "cleared": 0,
            "assessment_year": ["<", year]
        }
        if filters.get("ulb_city_code"):
            arrears_filters["ulb"] = filters["ulb_city_code"]
        arrears = frappe.get_all(
            "Trade Demand",
            filters=arrears_filters,
            fields=["trade_license", "sum(demand_amount) as arrears_amount"],
            group_by="trade_license"
        )
        arrears_map = {a.trade_license: a.arrears_amount or 0 for a in arrears}

        # Aggregate data ward-wise
        ward_data = {}
        for license in licenses:
            license_id = license.name
            ward = license.ward
            ulb = license.ulb

            if ward not in ward_data:
                ward_data[ward] = {
                    "ward": ward,
                    "ulb": ulb,
                    "total_traders": 0,
                    "total_demand": 0,
                    "total_collection": 0,
                    "total_arrears": 0
                }

            demand_amt = current_demand_map.get(license_id, 0)
            collection_amt = collection_map.get(license_id, 0)
            arrears_amt = arrears_map.get(license_id, 0)

            # Count only those traders who have demand or collection
            if demand_amt > 0 or collection_amt > 0:
                ward_data[ward]["total_traders"] += 1
                ward_data[ward]["total_demand"] += demand_amt
                ward_data[ward]["total_collection"] += collection_amt
                ward_data[ward]["total_arrears"] += arrears_amt

        # Prepare final records
        final_records = []
        for ward in ward_data.values():
            final_records.append({
                "ward": frappe.db.get_value("Ward", ward["ward"], "ward_name") if ward["ward"] else None ,
                "total_traders": ward["total_traders"],
                "total_demand": ward["total_demand"],
                "total_collection": ward["total_collection"],
                "total_arrears": ward["total_arrears"],
                "total_net_balance": (ward["total_demand"] + ward["total_arrears"]) - ward["total_collection"]
            })

        # Fiscal Year Date Formatting
        fiscal_year = frappe.db.get_value("Fiscal Year", year, ["year_start_date", "year_end_date"], as_dict=True)
        formatted_start_date = fiscal_year.year_start_date.strftime('%d.%m.%Y') if fiscal_year else None
        formatted_end_date = fiscal_year.year_end_date.strftime('%d.%m.%Y') if fiscal_year else None

        # Export if requested
        if for_pdf:
            return generate_pdf(final_records, "Ward Wise Demand VS Collection Report",
                                filters.get("ulb_city_code"), formatted_start_date, formatted_end_date, "demand and collection")
        elif for_excel:
            return generate_excel(final_records, "Ward Wise Demand VS Collection Report",
                                  filters.get("ulb_city_code"), formatted_start_date, formatted_end_date)

        # Paginate
        return [{
            "records": final_records[start:start + page_size],
            "start_date": formatted_start_date,
            "end_date": formatted_end_date,
            "ward_list": list(ward_data.keys())
        }]

    except Exception as e:
        trade_log_error(e, "Ward Wise Demand vs Collection Error")
        frappe.throw(_(f"An error occurred while generating the report: {str(e)}"))
        

@frappe.whitelist()
def generate_pdf(final_records, report_title, ulb, start_date, end_date, title=None):
    ulb_name = frappe.db.get_value("ULB",ulb,'ulb_name')
    logo_url = get_logo(ulb)
    try:
        html_content = frappe.render_template("trade_license/templates/pdf_template/mis_ward_wise_demand_vs.html", {
            "transactions": final_records,
            "title": title,
            "ulb" : f'{ulb}:{ulb_name}',
            "start_date" : start_date,
            "end_date" : end_date,
            "logo_url":logo_url
        })
        pdf = get_pdf(html_content, {"orientation": "Landscape"})

        frappe.local.response.filename = f"{report_title}.pdf"
        frappe.local.response.filecontent = pdf
        frappe.local.response.type = "download"

        return frappe.local.response
    except Exception as e:
            trade_log_error("Generate Demand Collection Pdf", frappe.get_traceback())

@frappe.whitelist()
def generate_excel(final_records, report_title, ulb_code, start_date=None, end_date=None):
    try:

        workbook = openpyxl.Workbook()
        ws = workbook.active
        ws.title = _("Ward Wise Collection")

        bold_font = Font(bold=True)

        ws["A1"] = _("Generated On:")
        ws["B1"] = format_datetime(now_datetime())
        ws["A1"].font = ws["B1"].font = bold_font

        if start_date and end_date:
            ws["A2"] = _("Date Range:")
            ws["B2"] = f"{start_date} to {end_date}"
            ws["A2"].font = ws["B2"].font = bold_font

        ulb_name = frappe.db.get_value("ULB", ulb_code, 'ulb_name')
        ws["A3"] = _("ULB:")
        ws["B3"] = f"{ulb_code}: {ulb_name}"
        ws["A3"].font = ws["B3"].font = bold_font

        # === Leave a blank row for spacing (Row 4) ===

        headers = [
            _("Ward"),
            _("Total Demand"),
            _("Total Collection"),
            _("Total Traders"),
            _("Total Arrears"),
            _("Net Balance")
        ]
        ws.append([]) 
        ws.append(headers)

        # === Add Data Rows ===
        for record in final_records:
            ws.append([
                record.get("ward"),
                flt(record.get("total_demand")),
                flt(record.get("total_collection")),
                record.get("total_traders"),
                flt(record.get("total_arrears")),
                flt(record.get("total_net_balance"))
            ])

        # === Format Currency Columns ===
        currency_columns = ['B', 'C', 'E', 'F']
        for col in currency_columns:
            for row in ws.iter_rows(min_row=6, max_row=ws.max_row, min_col=ord(col)-64, max_col=ord(col)-64):
                row[0].number_format = '#,##0.00'

        # === Set response ===
        excel_file = BytesIO()
        workbook.save(excel_file)
        excel_file.seek(0)

        frappe.local.response.filename = f"{report_title}_{ulb_code}.xlsx"
        frappe.local.response.filecontent = excel_file.getvalue()
        frappe.local.response.type = "download"
        return frappe.local.response

    except Exception:
        trade_log_error("Excel Generation Error", frappe.get_traceback())
        frappe.throw(_("Error generating Excel. Please try again."))
