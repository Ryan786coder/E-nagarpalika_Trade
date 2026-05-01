from frappe import _
import frappe
import json
from trade_license.utils.common import trade_log_error,fetch_address


@frappe.whitelist()
def fetch_filtered_data(filters):
    try:
        filters = json.loads(filters)
        
        freeze_status = filters.get('freeze_status')
        conditions = {}
        if filters.get("firm_name"):
            conditions["firm_name"] = ["like", f"%{filters['firm_name']}%"]
        if filters.get("mobiler"):
            conditions["mobile"] = filters['mobile']
        if filters.get("ulb_city_code"):
            conditions["ulb"] = filters["ulb_city_code"]
        if filters.get("registration_number"):
            conditions["name"] = ["like", f"%{filters['registration_number']}%"]
        if filters.get("old_registration_number"):
            conditions["old_registration_no"] = ["like", f"%{filters['old_registration_number']}%"]
        if filters.get("applicant"):
            conditions["owner_name"] = ["like", f"%{filters['applicant']}%"]
        if freeze_status == "Active":
            conditions['status'] = ['not in', ['Temporary Freeze', 'Permanent Freeze']]
        elif freeze_status == "Temporary Freeze":
            conditions['status'] = 'Temporary Freeze'
        elif freeze_status == "Permanent Freeze":
            conditions['status'] = 'Permanent Freeze'

        trade_records = frappe.get_list(
            "Trade License Master",
            filters=conditions,
            fields=["name", "status", "owner_name", "application_no","firm_name","houseplotbuilding_no","mobile","ward","zone","city","street","pincode"]
        )
        
        results = []
        if trade_records:
            for application_data in trade_records:
                ward = frappe.db.get_value('Ward',application_data['ward'],'ward_name')
                zone = frappe.db.get_value('Zone',application_data['zone'],'zone_name')
                firm_address = fetch_address(application_data,ward,zone)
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
            trade_log_error("Trade License List for Freeze Page", frappe.get_traceback())
