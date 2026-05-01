import frappe
import json
from trade_license.utils.common import trade_log_error,get_address_from_registration_no

@frappe.whitelist()
def get_application_details(filters):
    filters = json.loads(filters)
    conditions = {'owner': 'DBT'}
    # conditions = {"workflow_state":["=","Approved by HOD"]}
    if filters.get("ulb_city_code"):
        conditions["ulb"] = filters["ulb_city_code"]
    if filters.get("application_no"):
        conditions["name"] = ["like", f"%{filters['application_no']}%"]

    trade_records = frappe.get_list(
			"Trade License Application",
			filters=conditions,
			fields=["name as application_no", "status", "applicant_name as owner_name", "firm_name","firm_houseplotbuilding_no","mobile","firm_ward","firm_zone","city","firm_street","firm_pin_code"]
		)

    results = []
    if trade_records:
        for application_data in trade_records:
            ward = frappe.db.get_value('Ward', application_data['firm_ward'], 'ward_name')
            zone = frappe.db.get_value('Zone', application_data['firm_ward'], 'zone_name')
            firm_address = get_address_from_registration_no(application_data.name)
            application_data['ward'] = ward
            application_data['zone'] = zone
            application_data['address'] = firm_address
            results.append(application_data)

    total_results = frappe.db.count('Trade License Master', filters=conditions)

    return {
        "results": results,
        "total_results": min(total_results, 500)
    }
