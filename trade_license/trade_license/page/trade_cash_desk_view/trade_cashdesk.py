import frappe 
import json
from trade_license.utils.common import trade_log_error
from frappe import _

@frappe.whitelist()
def get_cashdesk_records(filters=None):
    try:
        filters = json.loads(filters)
        page = int(filters.get('page'))
        page_size = int(filters.get('page_size'))

        registration_filter = []
        application_filter = [["paid", "=", 0], ["workflow_state", "=", "Approved by HOD"]]

        if filters.get("ulb"):
            registration_filter.append(["ulb", '=', filters.get("ulb")])
            application_filter.append(["ulb", '=', filters.get("ulb")])
        if filters.get("trade_license"):
            registration_filter.append(["name", '=', filters.get("trade_license")])
            application_filter.append(["name", '=', filters.get("trade_license")])
        if filters.get("trade_application"):
            registration_filter.append(["name", '=', filters.get("trade_application")])
            application_filter.append(["name", '=', filters.get("trade_application")])
    
        if filters.get("trader_name"):
             application_filter.append(["applicant_name", 'like', f"%{filters.get('trader_name')}%"])
             registration_filter.append(["owner_name", 'like', f"%{filters.get('trader_name')}%"])
        if filters.get("mobile"):
            application_filter.append(["mobile", '=', filters.get("mobile")])
            registration_filter.append(["mobile", '=', filters.get("mobile")])
        if filters.get("ward"):
            application_filter.append(["ward", '=', filters.get("ward")])
            registration_filter.append(["ward", '=', filters.get("ward")])
        if filters.get("firm_name"):
             application_filter.append(["firm_name",'like', f"%{filters.get('firm_name')}%"])
             registration_filter.append(["firm_name", 'like', f"%{filters.get('firm_name')}%"])
        if filters.get("street"):
             application_filter.append(["street", 'like', f"%{filters.get('street')}%"])
             registration_filter.append(["street", 'like', f"%{filters.get('street')}%"])
        if filters.get("house_no"):
             application_filter.append(["houseplotbuilding_no", 'like', f"%{filters.get('house_no')}%"])
             registration_filter.append(["houseplotbuilding_no", 'like', f"%{filters.get('house_no')}%"])

        total_applications = frappe.db.count("Trade License Application", filters=application_filter)
        total_registrations = frappe.db.count("Trade License Master", filters=registration_filter)
        total_results = total_applications + total_registrations

        offset = (page - 1) * page_size
        end = offset + page_size

        combined_list = []

        if offset < total_applications:
            fetch_applications = min(page_size, total_applications - offset)
            application_list = frappe.get_all(
                'Trade License Application',
                filters=application_filter,
                fields=["name as application_no", "firm_name", "houseplotbuilding_no", "street", "mobile", "applicant_name", "firm_ward as ward","firm_zone as zone"],
                limit_page_length=fetch_applications,
                limit_start=offset
            )
            for app in application_list:
                combined_list.append({
                    "reference_document": app.get("application_no"),
                    "trade_license": None,
                    "firm_name": app.get("firm_name"),
                    "houseplotbuilding_no": app.get("houseplotbuilding_no"),
                    "street": app.get("street"),
                    "mobile": app.get("mobile"),
                    "applicant_name": app.get("applicant_name"),
                    "ward": app.get('ward'),
                    "zone": app.get('zone'),
                })
        else:
            fetch_applications = 0

        remaining = page_size - fetch_applications
        if remaining > 0 and offset < total_results:
            reg_offset = max(0, offset - total_applications)
            registration_list = frappe.get_all(
                'Trade License Master',
                filters=registration_filter,
                fields=["name as registration_no", "firm_name", "houseplotbuilding_no", "street", "mobile", "owner_name as applicant_name", "ward","zone", "status"],
                limit_page_length=remaining,
                limit_start=reg_offset
            )


            trade_names = [t['registration_no'] for t in registration_list]
            correction_required_lookup = {
            d['trade_registration_number']: True
            for d in frappe.get_all(
                'Trade Master Values To Be Corrected',
                filters={
                    'trade_registration_number': ['in', trade_names],
                    'ulb_city_code': filters.get("ulb"),
                    'new_value': ['in', ['', None]],
                    'trade_child_table_record_deleted': 0
                },
                fields=['trade_registration_number']
                )
            }
            for reg in registration_list:
                combined_list.append({
                    "reference_document": None,
                    "trade_license": reg.get("registration_no"),
                    "firm_name": reg.get("firm_name"),
                    "houseplotbuilding_no": reg.get("houseplotbuilding_no"),
                    "street": reg.get("street"),
                    "mobile": reg.get("mobile"),
                    "applicant_name": reg.get("applicant_name"),
                    "ward": reg.get('ward'),
                    "zone": reg.get('zone'),
                    "status": reg.get('status'),
                    "correction_required": correction_required_lookup.get(reg.get("registration_no"), False),
                })
        return {
            "results": combined_list,
            "total_results": total_results,
        }
    
    except Exception as e:
        trade_log_error("Trade Cash Desk Page", frappe.get_traceback())



def get_master_field_mapped_doc(field_name):
	fieldDocMapping = {
		"ward": "Ward",
		"zone": "Zone",
		"firm_type": "Type of firms",
		"trade_type": "Trade Type"
	}
	if field_name in fieldDocMapping:
		return fieldDocMapping[field_name]

def get_field_name(field_name):
	fieldNameMapping = {
		"ward": "ward_name",
		"zone": "zone_name",
		"firm_type": "type_of_firm",
		"trade_type": "type"
	}
	if field_name in fieldNameMapping:
		return fieldNameMapping[field_name]

def get_field_name_value(field_name, doc_name):
	mapped_doc = get_master_field_mapped_doc(field_name)
	if mapped_doc:
		doc_field_name = get_field_name(field_name)
		if doc_field_name:
			return frappe.get_value(mapped_doc, doc_name, doc_field_name)

@frappe.whitelist()
def get_red_flagged_fields(reference_doctype, trade_registration_number, ulb_city_code=None):
	try:
		red_flagged_fields = []
		filters = {"reference_doctype": reference_doctype, "trade_registration_number": trade_registration_number, 'trade_child_table_record_deleted': 0, 'new_value': ['in', ['', None]],}
		if ulb_city_code:
			filters.update({"ulb_city_code": ulb_city_code})
		records = frappe.get_all("Trade Master Values To Be Corrected", filters, ["*"])

		for record in records:
			if not record.get("new_value"):
				field_name_value = get_field_name_value(record.get("field_name"), record.get("current_value"))
				red_flagged_fields.append({
					"ulb_city_code": record.get("ulb_city_code"),
					"field_name": record.get("field_name"),
					"current_value": record.get("current_value"),
					"new_value": record.get("new_value"),
					"trade_child_table_number": record.get("trade_child_table_number"),
					"reference_doctype": record.get("reference_doctype"),
					"trade_registration_number": record.get("trade_registration_number"),
					"current_field_name_value": field_name_value if field_name_value else None
				})
		return red_flagged_fields

	except Exception as e:
		trade_log_error(f"Error fetching red flagged fields", str(e), trade_registration_number)
		frappe.throw(_("An error occurred while fetching red flagged fields."))



def create_data_utility_log(reference_doctype, trade_registration_number, old_doc, new_doc, dialog_data):
	old_object_json = json.dumps(old_doc, default=str)
	new_object_json = json.dumps(new_doc, default=str)
	data_changes_json = json.dumps(dialog_data) if isinstance(dialog_data, dict) else dialog_data
	log_entry = frappe.new_doc("Trade Data Utility Log")
	log_entry.update({
		"reference_doctype": reference_doctype,
		"reference_name": trade_registration_number,
		"user": frappe.session.user,
		"old_object": old_object_json,
		"new_object": new_object_json,
		"data_changes": data_changes_json
	})

	log_entry.flags.ignore_permissions = True
	log_entry.insert()

def update_master_data(updates):
    for new_data in updates:
        field_name = new_data["field_name"]
        new_value = new_data["new_value"]
        doctype = new_data["reference_doctype"]
        docname = new_data["trade_registration_number"]

        trade_doc = frappe.get_cached_doc(doctype, docname)
        if hasattr(trade_doc, field_name):
            try:
                frappe.db.set_value(doctype, docname, field_name, new_value)
                if field_name == "zone" and new_value:
                    zone_name = frappe.db.get_value("Zone", new_value, "zone_name")
                    if zone_name:
                        frappe.db.set_value(doctype,docname, "zone_name", zone_name)
                if field_name == "ward" and new_value:
                    ward_name = frappe.db.get_value("Ward", new_value, "ward_name")
                    if ward_name:
                        frappe.db.set_value(doctype,docname, "ward_name", ward_name)
            except Exception as e:
                trade_log_error(f"Error updating field '{field_name}' in '{doctype}'", str(e), docname)
        else:
            trade_log_error(f"Field '{field_name}' does not exist in '{doctype}' doctype.")

def update_master_values_to_be_corrected(updates):
    for update in updates:
        filters = {
            "ulb_city_code": update["ulb_city_code"],
            "reference_doctype": update["reference_doctype"],
            "trade_registration_number": update["trade_registration_number"],
            "field_name": update["field_name"]
        }
        existing_entry_name = frappe.get_value("Trade Master Values To Be Corrected", filters, "name")

        if existing_entry_name:
            frappe.db.set_value("Trade Master Values To Be Corrected", existing_entry_name, {
                "current_value": update["old_value"],
                "new_value": update["new_value"]
            })

        else:
            trade_log_error(f"No existing record found for {filters}, skipping update.")

@frappe.whitelist()
def update_garbage_data(data):
	try:
		frappe.db.savepoint("update_garbage_data")
		data = json.loads(data)
		updates = data["updates"]
		dialog_data = data["dialog_data"]
		reference_doctype = updates[0]["reference_doctype"]
		trade_registration_number = updates[0]["trade_registration_number"]
		old_doc = frappe.get_cached_doc(reference_doctype, trade_registration_number)
		update_master_data(updates)
		new_doc = frappe.get_doc(reference_doctype, trade_registration_number)
		create_data_utility_log(reference_doctype, trade_registration_number, old_doc.as_dict(), new_doc.as_dict(), dialog_data)
		update_master_values_to_be_corrected(updates)
		frappe.db.commit()
		return {"status": "success"}
	except Exception:
		frappe.db.rollback(save_point="update_garbage_data")
		trade_log_error(f"update_garbage_data", frappe.get_traceback(), trade_registration_number)