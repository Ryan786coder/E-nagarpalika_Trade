from frappe import _
import frappe
from frappe.utils import (
    format_date, 
    getdate, 
    now_datetime,
    format_datetime,
    flt )
from frappe.utils.pdf import get_pdf
from io import BytesIO
import openpyxl
from trade_license.utils.common import trade_log_error, get_logo
from erpnext.accounts.utils import get_fiscal_year
from frappe.utils import nowdate
from collections import defaultdict

@frappe.whitelist()
def fetch_zone_collection_data(page=1, page_size=20, for_excel=False, for_pdf=False, **filters):
    try:
        try:
            page = max(1, int(page))
            page_size = max(1, int(page_size))
        except (ValueError, TypeError):
            frappe.throw(_("Invalid pagination parameters"), title=_("Invalid Input"))

        if not filters.get("ulb_city_code"):
            frappe.throw(_("ULB is required"), title=_("Missing Filter"))
        
        if not filters.get("collection_type"):
            frappe.throw(_("Please select the Status before searching"))

        conditions = {
            "ulb": filters["ulb_city_code"],
            "deleted": 0,
            "collection_status" : "Completed"
        }
        
        if filters.get("from_date"):
            conditions["posting_date"] = filters["from_date"]
            
        if filters.get("from_date") and filters.get("to_date"):
            conditions["posting_date"] = ["between", [filters["from_date"], filters["to_date"]]]
        elif filters.get("from_date"):
            conditions["posting_date"] = [">=", filters["from_date"]]
        elif filters.get("to_date"):
            conditions["posting_date"] = ["<=", filters["to_date"]]

        trade_collections = frappe.get_all(
            "Trade Collection",
            filters=conditions,
            fields=["registration_no", "total_paid", "is_first_collection"]
        )
        reg_nos = [entry["registration_no"] for entry in trade_collections]
        
         #if Chicken Fish role than show only chicken/fish data
        frappe.clear_cache(user=frappe.session.user)
        user_roles = frappe.get_roles(frappe.session.user)

        is_chicken_fish_hod = "Trade HOD - Chicken/Fish Vendor" in user_roles

        master_filters = {
            "name": ["in", reg_nos]
        }

        # Add trade_type filter only if role matches
        if is_chicken_fish_hod:
            master_filters["trade_type"] = "06"

        if reg_nos:
            masters = frappe.get_all(
                "Trade License Master",
                filters=master_filters,
                fields=["name", "zone"]
            )

            # trade_masters = {m.name: m for m in masters if m.zone}  # Only include those with zones
            trade_masters = {}
            for m in masters:
                zone_value = m.zone if m.zone else "Unassigned Zone"
                trade_masters[m.name] = {"zone": zone_value}

        final_collection = []
        collection_type = filters["collection_type"]
        
        for entry in trade_collections:
            reg_no = entry["registration_no"]
            if reg_no not in trade_masters:
                continue

            zone = trade_masters[reg_no]["zone"]
            
            
            if (collection_type == "New Collection" and entry["is_first_collection"] == 1) or \
               (collection_type == "Renewal Collection" and entry["is_first_collection"] == 0) or \
               (collection_type == "Over All"):
                final_collection.append({
                    "zone": zone,
                    "total_paid": entry["total_paid"]
                })

        results = group_by_zone(final_collection)

        if for_excel:
            return generate_excel(results, filters["ulb_city_code"], filters.get("from_date"),filters.get("to_date"))
        if for_pdf:
            return generate_pdf(results, filters["ulb_city_code"], filters.get("from_date"),filters.get("to_date"))

        start = 0 if (for_excel or for_pdf) else (page - 1) * page_size
        return results[start:start + page_size]

    except Exception as e:
        trade_log_error("Zone Collection Data Error", frappe.get_traceback())
        frappe.throw(_("Error fetching data: {0}").format(str(e)))

def generate_excel(results, ulb_code, from_date=None, to_date=None):
    try:
        workbook = openpyxl.Workbook()
        ws = workbook.active
        ws.title = _("Zone Collection")

        ws["A1"] = _("ULB Code:")
        ws["B1"] = ulb_code

        ws["A2"] = _("From Date:")
        ws["B2"] = from_date if from_date else "-"
        
        ws["A3"] = _("To Date:")
        ws["B3"] = to_date if to_date else "-"

        ws["E1"] = _("Generated On:")
        ws["F1"] = format_datetime(now_datetime())

        ws.append([])
        ws.append([_("Zone"), _("Receipt Count"), _("Amount")])  # This goes to row 4

        data = [[r.get("zone"), r.get("count"), flt(r.get("amount", 0))] for r in results]
        for row in data:
            ws.append(row)

        for row in ws.iter_rows(min_row=5, max_row=ws.max_row, min_col=3, max_col=3):
            row[0].number_format = '#,##0.00'

        excel_file = BytesIO()
        workbook.save(excel_file)
        excel_file.seek(0)

        report_title = _("Zone_Wise_Collection_Report")
        frappe.local.response.filename = f"{report_title}_{ulb_code}.xlsx"
        frappe.local.response.filecontent = excel_file.getvalue()
        frappe.local.response.type = "download"
        return frappe.local.response

    except Exception:
        trade_log_error("Excel Generation Error", frappe.get_traceback())
        frappe.throw(_("Error generating Excel. Please try again."))

@frappe.whitelist()
def generate_pdf(results, ulb, from_date, to_date):
    """Generate PDF with proper formatting and error handling"""
    try:
        ulb_name = frappe.db.get_value("ULB", ulb, 'ulb_name') or ulb
        timestamp = format_datetime(now_datetime(), "dd-MM-yyyy HH:mm:ss")  
        logo_url = get_logo(ulb)

        html_content = frappe.render_template("trade_license/templates/pdf_template/zone_wise_collection_mis.html", {
            "results": results,
            "date_time": timestamp,
            "ulb": ulb,
            "ulb_name": ulb_name,
            "from_date":from_date,
            "to_date": to_date,
            "title": _("Zone Wise Collection Report"),
            "logo_url": logo_url
        })
        
        pdf = get_pdf(html_content, {
            "orientation": "Landscape",
            "title": _("Zone Collection Report")  
        })
        
        report_title = _("Zone_Wise_Collection_Report")
        frappe.local.response.filename = f"{report_title}_{ulb}.pdf"
        frappe.local.response.filecontent = pdf
        frappe.local.response.type = "download"

        return frappe.local.response
    except Exception as e:
        trade_log_error("PDF Generation Error", frappe.get_traceback())
        frappe.throw(_("Error generating PDF. Please try again."))

def group_by_zone(data):
    results = defaultdict(lambda: {"count": 0, "amount": 0.0})

    for entry in data:
        zone = entry['zone']  
        results[zone]["count"] += 1
        results[zone]["amount"] += entry['total_paid']

    grouped_data = [
        {"zone": zone, "count": values["count"], "amount": values["amount"]}
        for zone, values in results.items()
    ]

    grouped_data.sort(key=lambda x: x["amount"], reverse=True)

    return grouped_data
