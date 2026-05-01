from frappe import _
import frappe
import json
from trade_license.utils.common import trade_log_error,get_address_from_registration_no
import re

@frappe.whitelist()
def fetch_filtered_data(filters):
	try:
		filters = json.loads(filters)
		if filters.get("mobile_number"):
			mobile = filters["mobile_number"]
			if not re.fullmatch(r"\d{10}", mobile):
				frappe.throw(_("Invalid mobile number format. It should be exactly 10 digits."))

		conditions = {}
		if filters.get("ulb_city_code"):
			conditions["ulb"] = filters["ulb_city_code"]
		if filters.get("registration_number"):
			conditions["name"] = ["like", f"%{filters['registration_number']}%"]
		if filters.get("mobile_number"):
			conditions["mobile"] = ["like", f"%{filters['mobile_number']}%"]
		
		trade_records = frappe.get_list(
			"Trade License Master",
			filters=conditions,
			fields=["name", "status", "owner_name", "application_no","firm_name","houseplotbuilding_no","mobile","ward","zone","city","street","pincode"]
		)

		results = []
		if trade_records:
			for application_data in trade_records:
				ward = frappe.db.get_value('Ward', application_data['ward'], 'ward_name')
				zone = frappe.db.get_value('Zone', application_data['zone'], 'zone_name')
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

	except Exception as e:
			trade_log_error("Trade License Master List Page", frappe.get_traceback())

			