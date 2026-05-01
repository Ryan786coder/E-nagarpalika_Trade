from frappe import _
import frappe
import json
from frappe.utils import format_date
from trade_license.utils.common import trade_log_error


@frappe.whitelist()
def fetch_filtered_data(filters):
    try:
        filters = json.loads(filters)
        delete_type = filters.get("delete_type")
        dynamic_field = filters.get("dynamic_field")
        ulb_city_code = filters.get("ulb_city_code")  
        registration_no = filters.get("registration_no")

        if not registration_no:
            return {"error": _("Registration Number is required.")}

        results = []

        if delete_type == "Certificate":
            trade_value = frappe.get_doc("Trade License Master", registration_no)
            total_amount_sum = sum(item.total_amount for item in trade_value.get("license_item_details", []))

            owner_name = trade_value.owner_name
            renewal_date = None
            for license in trade_value.get("license_certificate", []):
                if license.get("deleted") == 0:
                    if license.get("certificate_status") == "Active" and license.get("dispatch_no") == dynamic_field:
                        renewal_date = format_date(license.get("issue_date"), "dd-MM-yyyy")
                    start_date = format_date(trade_value.get("creation"), "dd-MM-yyyy")
                    ward = frappe.db.get_value('Ward', trade_value.get("ward"), 'ward_name') if trade_value.get("ward") else None
                    zone = frappe.db.get_value('Zone', trade_value.get("zone"), 'zone_name') if trade_value.get("zone") else None
                    firm_address = fetch_address_delete(trade_value, ward, zone)

                    results.append({
                        "owner_name": owner_name,
                        "registration_no": registration_no,
                        "certificate_no": dynamic_field,
                        "start_date": start_date,
                        "firm_address": firm_address,
                        "renewal_date": renewal_date,
                        "delete_type": delete_type,
                        "total_amount_sum": total_amount_sum,
                        "ulb": ulb_city_code
                    })

        elif delete_type == "Receipt":
            trade_details = frappe.db.get_value("Trade License Master", registration_no, ["creation", "owner_name"])
            if not trade_details:
                return {"error": _("Trade License Master not found for the given Registration Number.")}

            trade_start_date, owner_name = trade_details
            trade_start_date = format_date(trade_start_date, "dd-MM-yyyy")

            trade_receipt_list = frappe.db.get_list("Trade Collection",
                filters={"name": dynamic_field, "deleted": 0},
                fields=["posting_date", "consumer_address", "total_paid"],
            )

            if trade_receipt_list:
                trade_receipt = trade_receipt_list[0]  
                renewal_date = format_date(trade_receipt["posting_date"], "dd-MM-yyyy")
                results.append({
                    "owner_name": owner_name,
                    "registration_no": registration_no,
                    "renewal_date": renewal_date,
                    "start_date": trade_start_date,
                    "firm_address": trade_receipt["consumer_address"],
                    "receipt_number": dynamic_field,
                    "delete_type": delete_type,
                    "total_amount_sum": trade_receipt["total_paid"],
                    "ulb": ulb_city_code
                })

        return {"results": results, "total_results": len(results)}

    except Exception as e:
        trade_log_error( "Error in fetch_filtered_data", frappe.get_traceback() )
        return {"error": str(e)}

def fetch_address_delete(application_data, ward, zone):
    """Constructs a firm address string from application data, ward, and zone."""
    try:
        if application_data:
            address_parts = [
                application_data.get('houseplotbuilding_no'),
                application_data.get('street'),
                ward,
                zone,
                application_data.get('city'),
                application_data.get('pin_code')
            ]
            return ", ".join(filter(None, address_parts))
    except Exception:
        trade_log_error("Error preparing address from ward and zone", frappe.get_traceback())
        return ""
