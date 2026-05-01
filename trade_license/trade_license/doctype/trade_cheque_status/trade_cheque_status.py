# Copyright (c) 2025, Pratik Mane and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from trade_license.utils.common import trade_log_error, create_demand_settlement_record, generate_certificate_pdf
from trade_license.utils.cashdesk_calculation import check_for_pending_demands
from trade_license.utils.cheque_flow import create_cheque_bounce_demand
from frappe.utils import getdate
import openpyxl
from io import BytesIO
import json

class TradeChequeStatus(Document):
	pass

@frappe.whitelist()
def get_trade_cheque_collection_details(**filters):
	conditions = [['payment_mode', '=', 'Cheque'],['collection_status', '=', 'Pending'],['deleted', '=', 0]]
	cheque_collections_fields = ["cheque_date", "owner", "cheque_no", "registration_no","cheque_issued_bank"]
	is_user = True
	for field in cheque_collections_fields:
		if filters.get(field):
			if field == "owner" and not frappe.db.exists("User", filters[field]):
				conditions.append(["owner", "=", filters[field]])
				is_user = False
			else:
				conditions.append([field, "=", filters[field]])
	
	results = frappe.get_list(
		"Trade Collection",
		filters=conditions,
		fields=["name as transaction_id", "firm_owner as owner_name", "registration_no", "cheque_no", "cheque_date", "cheque_issued_bank as bank_name", "collection_status as cheque_status","mobile_number as mobile_no","transaction_date","collection_status", 
			"owner as collection_by", "transaction_date as transaction_date", "creation", "ulb", "ulb_name", "assessment_year","total_paid as tax_amount"],
		order_by="creation asc"
	)
	return results




@frappe.whitelist()
def update_cheque_collection_status(rows_data, action):
	rows_data = frappe.parse_json(rows_data)
	try:
		for row in rows_data:
			print("row : ",row)
			update_data = {
				"cheque_clearance_date": getdate(row.get('cheque_clearance_date')),
				"remark": row.get('remark'),
				"collection_status": "Completed" if action == "Confirm" else "Bounce" if action == "Reject" else action,
				"cheque_clearance_by": frappe.session.user
			}

			if action == "Reject":
				update_data.update({
					"deleted": True,
					"delete_reason": 'Cheque Rejected'
				})

			frappe.db.set_value("Trade Collection", row.get('transaction_id'), update_data)

			if action == "Confirm":
				try:
					create_demand_settlement_record(row.get('registration_no'), row.get('ulb'))
					if (row.get('registration_no')):
						if not check_for_pending_demands(row.get('registration_no')) : 
							license = frappe.get_doc("Trade License Master",row.get('registration_no'))
							#generate_certificate_pdf(license,row.get('transaction_id'),"en")
				except Exception as e:
					trade_log_error("create_demand_settlement_record_failed", frappe.get_traceback(), trade_id=row.get('registration_no'))
					
			if action == "Reject":
				create_cheque_bounce_demand(
					ulb_city_code=row.get('ulb'),
					assessment_year=row.get('assessment_year'),
					trade_id=row.get('registration_no'),
					cheque_amount=row.get('tax_amount')
				)
				create_demand_settlement_record(row.get('registration_no'), row.get('ulb'))

		return "success"

	except Exception as e:
		trade_log_error("update_cheque_collection_status", frappe.get_traceback())
	pass

@frappe.whitelist()
def generate_file(cheque_collections=None):
    if not cheque_collections:
        return

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Cheque Details"

    headers = [
        'Sr No', 'Transaction ID', 'Trade License ID', 'Mobile No', 
        'Day Closure Status', 'Owner Name', 'Bank Name', 'Amount',
        'Day Closure Date', 'Transaction Date', 'Cheque Reference Number',
        'Cheque Reference Date', 'Day Closure By', 'Transaction Time',
        'Cheque Status', 'Collection By', 'Cheque Clearance Date', 'Remark'
    ]
    ws.append(headers)

    cheque_details = json.loads(cheque_collections).get('cheque_collection_details', [])
    for row in cheque_details:
        ws.append([
            row.get('idx'),
            row.get('transaction_id'),
            row.get('trade_id'),
            row.get('mobile_no'),
            row.get('day_closure_status'),
            row.get('owner_name'),
            row.get('bank_name'),
            row.get('tax_amount'),
            row.get('day_closure_date'),
            row.get('transaction_date'),
            row.get('cheque_no'),
            row.get('cheque_date'),
            row.get('day_closure_by'),
            row.get('transaction_time'),
            row.get('cheque_status'),
            row.get('collection_by'),
            row.get('cheque_clearance_date'),
            row.get('remark')
        ])

    output = BytesIO()
    wb.save(output)
    output.seek(0)

    frappe.local.response.filename = "cheque_details.xlsx"
    frappe.local.response.filecontent = output.getvalue()
    frappe.local.response.type = "download"

    return frappe.local.response