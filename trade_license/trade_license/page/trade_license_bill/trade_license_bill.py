from frappe import _
import frappe
from frappe.utils import (
    format_date, 
    getdate, 
    now_datetime,
    format_datetime,
    flt
)
from frappe.utils.pdf import get_pdf
from io import BytesIO
import openpyxl
from trade_license.utils.common import trade_log_error
from collections import defaultdict

@frappe.whitelist()
def get_bill_details(page=1, page_size=20, for_excel=False, for_pdf=False, **filters):
    try:
        page = int(page)
        page_size = int(page_size)
        start = 0 if for_excel or for_pdf else (page - 1) * page_size

        if not filters.get("ulb_city_code"):
            frappe.throw(_("ULB is required"), title=_("Missing Filter"))

        # Date range validation
        from_date = getdate(filters.get("select_license_range_from")) if filters.get("select_license_range_from") else None
        to_date = getdate(filters.get("select_license_range_to")) if filters.get("select_license_range_to") else None
        if from_date and to_date and from_date > to_date:
            frappe.throw(_("From Date cannot be after To Date"), title=_("Invalid Date Range"))

        # Amount range validation
        from_amount = flt(filters.get("from_amount")) if filters.get("from_amount") else None
        to_amount = flt(filters.get("to_amount")) if filters.get("to_amount") else None
        if from_amount is not None and to_amount is not None and from_amount > to_amount:
            frappe.throw(_("From Amount cannot be greater than To Amount"), title=_("Invalid Amount Range"))

        # Initial filter conditions
        filter_conditions = [
            ["demand_generation_method", "=", "New Trade License"],
            ["cleared", "=", 0],
            ["status", "=", "Open"],
            ["ulb", "=", filters["ulb_city_code"]]
        ]

        # Add date filters
        if from_date and to_date:
            filter_conditions.append(["creation", ">=", from_date])
            filter_conditions.append(["creation", "<=", to_date])
        elif from_date:
            filter_conditions.append(["creation", ">=", from_date])
        elif to_date:
            filter_conditions.append(["creation", "<=", to_date])

        # Add amount filters
        if from_amount is not None and to_amount is not None:
            filter_conditions.append(["demand_amount", ">=", from_amount])
            filter_conditions.append(["demand_amount", "<=", to_amount])
        elif from_amount is not None:
            filter_conditions.append(["demand_amount", ">=", from_amount])
        elif to_amount is not None:
            filter_conditions.append(["demand_amount", "<=", to_amount])

        receipt_list = frappe.get_list(
            "Trade Demand",
            filters=filter_conditions,
            fields=[
                "name", "trade_license", "trader_name", "old_registration_no",
                "reference_document", "demand_amount", "consumer_address",
                "demand_generation_method"
            ],
            start=start,
            page_length=page_size if not (for_excel or for_pdf) else 0,
            order_by="creation desc"
        )

        result = []
        for entry in receipt_list:
            address_details = frappe.get_all(
                "Trade License Master",
                filters={"name": entry.trade_license},
                fields=[
                    "ward_name", "zone_name", "colony", "houseplotbuilding_no",
                    "street", "city", "pincode", "firm_name", "creation"
                ],
                limit=1
            )

            if not address_details:
                continue

            address_detail = address_details[0]

            # Build formatted address string
            parts = []
            if address_detail.get("houseplotbuilding_no"):
                parts.append(f"House: {address_detail['houseplotbuilding_no']}")
            if address_detail.get("street"):
                parts.append(f"Street: {address_detail['street']}")
            if address_detail.get("colony"):
                parts.append(f"Colony: {address_detail['colony']}")
            if address_detail.get("ward_name"):
                parts.append(f"Ward: {address_detail['ward_name']}")
            if address_detail.get("zone_name"):
                parts.append(f"Zone: {address_detail['zone_name']}")
            if address_detail.get("city"):
                parts.append(address_detail['city'].capitalize())
            if address_detail.get("pincode"):
                parts.append(address_detail['pincode'])

            entry['firm_name'] = address_detail.get('firm_name', '')
            entry['consumer_address'] = ", ".join(parts)
            entry['creation'] = format_date(address_detail.creation, "dd-mm-yyyy")

            result.append(entry)

        # Excel/PDF handling
        if for_excel:
            return generate_bill_excel(result, filters["ulb_city_code"], from_date, to_date)
        if for_pdf:
            return generate_bill_pdf(result, filters["ulb_city_code"], from_date, to_date)

        return {
            "receipt_list": result,
            "total_count": len(result)
        }

    except Exception as e:
        trade_log_error("Bill Data Error", frappe.get_traceback())
        frappe.throw(_("Error fetching bill data. Please try again later."))


def generate_bill_excel(data, ulb_code, from_date=None, to_date=None):
    try:
        workbook = openpyxl.Workbook()
        ws = workbook.active
        ws.title = _("Trade License Bills")

        # Add headers
        headers = [
            _("Registration No"),
            _("Old Registration No"),
            _("Applicant Name"),
            _("Application Date"),
            _("Address"),
            _("Trader Name"),
            _("Demand Amount")
        ]
        ws.append(headers)

        # Add data
        for item in data:
            ws.append([
                item.get("trade_license"),
                item.get("old_registration_no"),
                item.get("trader_name"),
                format_date(item.get("creation")) if item.get("creation") else "",
                item.get("consumer_address"),
                item.get("firm_name"),
                flt(item.get("demand_amount", 0))
            ])

        # Format amount column
        for row in ws.iter_rows(min_row=2, max_row=ws.max_row, min_col=7, max_col=7):
            row[0].number_format = '#,##0.00'

        # Add metadata
        ws["J1"] = _("Generated On:")
        ws["K1"] = format_datetime(now_datetime())
        if from_date and to_date:
            ws["J2"] = _("Date Range:")
            ws["K2"] = f"{format_date(from_date)} to {format_date(to_date)}"
        ws["J3"] = _("ULB:")
        ws["K3"] = ulb_code

        # Auto-adjust column widths
        for column in ws.columns:
            max_length = 0
            column = [cell for cell in column]
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(cell.value)
                except:
                    pass
            adjusted_width = (max_length + 2) * 1.2
            ws.column_dimensions[column[0].column_letter].width = adjusted_width

        excel_file = BytesIO()
        workbook.save(excel_file)
        excel_file.seek(0)

        report_title = _("Trade_License_Bills_Report")
        frappe.local.response.filename = f"{report_title}_{ulb_code}.xlsx"
        frappe.local.response.filecontent = excel_file.getvalue()
        frappe.local.response.type = "download"
        return frappe.local.response

    except Exception:
        trade_log_error("Bill Excel Generation Error", frappe.get_traceback())
        frappe.throw(_("Error generating Excel. Please try again."))

@frappe.whitelist()
def generate_bill_pdf(data, ulb, from_date=None, to_date=None):
    """Generate PDF for trade license bills with proper formatting"""
    try:
        ulb_name = frappe.db.get_value("ULB", ulb, 'ulb_name') or ulb
        from_date_str = format_date(from_date, "dd-MM-yyyy") if from_date else _("Not Specified")
        to_date_str = format_date(to_date, "dd-MM-yyyy") if to_date else _("Not Specified")
        timestamp = format_datetime(now_datetime(), "dd-MM-yyyy HH:mm:ss")

        context = {
            "bills": data,
            "date_time": timestamp,
            "ulb": ulb,
            "ulb_name": ulb_name,
            "from_date": from_date_str,
            "to_date": to_date_str,
            "title": _("Trade License Bills Report")
        }

        html_content = frappe.render_template("trade_license/templates/pdf_template/trade_license_bills.html", context)
        
        pdf = get_pdf(html_content, {
            "orientation": "Landscape",
            "title": _("Trade License Bills Report")
        })
        
        report_title = _("Trade_License_Bills_Report")
        frappe.local.response.filename = f"{report_title}_{ulb}.pdf"
        frappe.local.response.filecontent = pdf
        frappe.local.response.type = "download"

        return frappe.local.response
    except Exception as e:
        trade_log_error("Bill PDF Generation Error", frappe.get_traceback())
        frappe.throw(_("Error generating PDF. Please try again."))