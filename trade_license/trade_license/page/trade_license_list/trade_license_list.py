import frappe
import json
from datetime import datetime
from trade_license.utils.common import trade_log_error,fetch_address
from frappe import _

@frappe.whitelist()
def get_license_list(filters):
    try:
        filters = json.loads(filters)

        download_excel = filters.get("download_excel")
        page = int(filters.get("page", 1))
        page_size = int(filters.get("page_size", 10))


        conditions = []
        values = {}

        if filters.get("ulb_city_code"):
            conditions.append("tla.ulb = %(ulb)s")
            values["ulb"] = filters["ulb_city_code"]

        if filters.get("application_number"):
            conditions.append("tla.name LIKE %(application_number)s")
            values["application_number"] = f"%{filters['application_number']}%"

        if filters.get("mobile"):
            conditions.append("tla.mobile = %(mobile)s")
            values["mobile"] = filters["mobile"]

        if filters.get("applicant_name"):
            conditions.append("tla.applicant_name LIKE %(applicant_name)s")
            values["applicant_name"] = f"%{filters['applicant_name']}%"

        if filters.get("zone"):
            conditions.append("tla.zone = %(zone)s")
            values["zone"] = filters["zone"]

        if filters.get("ward"):
            conditions.append("tla.ward = %(ward)s")
            values["ward"] = filters["ward"]

        # Date Filters
        if filters.get("from_date") and filters.get("to_date"):
            if filters["from_date"] > filters["to_date"]:
                frappe.throw(_("From Date cannot be greater than To Date."))
            conditions.append("DATE(tla.creation) BETWEEN %(from_date)s AND %(to_date)s")
            values["from_date"] = filters["from_date"]
            values["to_date"] = filters["to_date"]

        elif filters.get("from_date"):
            conditions.append("DATE(tla.creation) >= %(from_date)s")
            values["from_date"] = filters["from_date"]

        elif filters.get("to_date"):
            conditions.append("DATE(tla.creation) <= %(to_date)s")
            values["to_date"] = filters["to_date"]

        where_clause = " AND ".join(conditions) if conditions else "1=1"

        # -------------------------
        # Base Query with JOIN
        # -------------------------
        base_query = f"""
            FROM `tabTrade License Application` tla
            LEFT JOIN `tabWard` w ON tla.ward = w.name
            LEFT JOIN `tabZone` z ON tla.zone = z.name
            WHERE {where_clause}
        """

        # -------------------------
        # Get Total Count
        # -------------------------
        total_results = frappe.db.sql(
            f"SELECT COUNT(*) {base_query}",
            values
        )[0][0]

        # -------------------------
        # Data Query
        # -------------------------
        data_query = f"""
            SELECT
                tla.name AS application_number,
                tla.applicant_name,
                z.zone_name AS zone,
                w.ward_name AS ward,
                tla.owner AS created_by,
                tla.workflow_state,
                tla.owner AS officer_id,
                tla.mobile,
                CONCAT_WS(', ',
                    tla.houseplotbuilding_no,
                    tla.street,
                    tla.city,
                    tla.pin_code
                ) AS address
            {base_query}
            ORDER BY tla.creation DESC
        """

        # -------------------------
        # Apply Pagination ONLY if not Excel
        # -------------------------
        if not download_excel:
            offset = (page - 1) * page_size
            data_query += " LIMIT %(limit)s OFFSET %(offset)s"
            values["limit"] = page_size
            values["offset"] = offset

        results = frappe.db.sql(data_query, values, as_dict=True)

        return {
            "results": results,
            "total_results": total_results
        }

    except Exception:
        trade_log_error("Trade License List Page", frappe.get_traceback())
        frappe.throw(_("Something went wrong while fetching records."))
