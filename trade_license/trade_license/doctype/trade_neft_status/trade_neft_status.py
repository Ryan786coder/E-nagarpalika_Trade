# Copyright (c) 2025, Sadikur Rahman and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from trade_license.utils.common import trade_log_error, create_demand_settlement_record, generate_certificate_pdf
from trade_license.utils.cashdesk_calculation import check_for_pending_demands
from trade_license.utils.cheque_flow import create_cheque_bounce_demand,create_neft_bounce_demand
from frappe.utils import getdate
import openpyxl
from io import BytesIO
import json


class TradeNEFTStatus(Document):
	pass

@frappe.whitelist()
def get_trade_banking_collection_details(**filters):
	if filters.get("category") == "NEFT":
		return get_trade_neft_collection_details(**filters)
	elif filters.get("category") == "RTGS":
		return get_trade_rtgs_collection_details(**filters)
	else:
		return get_trade_dd_collection_details(**filters)



@frappe.whitelist()
def get_trade_neft_collection_details(**filters):
	conditions = [['payment_mode', '=', 'NEFT'],['collection_status', '=', 'Pending'],['deleted', '=', 0]]
	neft_collections_fields = ["neft_payment_details", "owner", "neft_ref_number", "registration_no"]
	is_user = True
	for field in neft_collections_fields:
		if filters.get(field):
			if field == "owner" and not frappe.db.exists("User", filters[field]):
				conditions.append(["owner", "=", filters[field]])
				is_user = False
			else:
				conditions.append([field, "=", filters[field]])

	results = frappe.get_list(
		"Trade Collection",
		filters=conditions,
		fields=["name as transaction_id", "firm_owner as owner_name", "registration_no as consumer_number", "neft_ref_number as reference_number", "neft_payment_details as payment_date", "neft_bank_name as bank_name","mobile_number","transaction_date","collection_status as payment_status","neft_account_holder_name", 
			"owner as collection_by", "transaction_date", "creation", "ulb", "ulb_name", "assessment_year","total_paid as amount"],
		order_by="creation asc"
	)
	return results

@frappe.whitelist()
def get_trade_rtgs_collection_details(**filters):
	conditions = [['payment_mode', '=', 'RTGS'],['collection_status', '=', 'Pending'],['deleted', '=', 0]]
	rtgs_collections_fields = ["rtgs_payment_details", "owner", "rtgs_ref_number", "registration_no"]
	is_user = True
	for field in rtgs_collections_fields:
		if filters.get(field):
			if field == "owner" and not frappe.db.exists("User", filters[field]):
				conditions.append(["owner", "=", filters[field]])
				is_user = False
			else:
				conditions.append([field, "=", filters[field]])

	results = frappe.get_list(
		"Trade Collection",
		filters=conditions,
		fields=["name as transaction_id", "firm_owner as owner_name", "registration_no as consumer_number", "rtgs_ref_number as reference_number", "rtgs_payment_details as payment_date", "rtgs_bank_name as bank_name","mobile_number","transaction_date","collection_status as payment_status","rtgs_account_holder_name", 
			"owner as collection_by", "transaction_date", "creation", "ulb", "ulb_name", "assessment_year","total_paid as amount"],
		order_by="creation asc"
	)
	return results

@frappe.whitelist()
def get_trade_dd_collection_details(**filters):
	conditions = [['payment_mode', '=', 'DD'],['collection_status', '=', 'Pending'],['deleted', '=', 0]]
	dd_collections_fields = ["dd_date", "owner", "dd_number", "registration_no"]
	is_user = True
	for field in dd_collections_fields:
		if filters.get(field):
			if field == "owner" and not frappe.db.exists("User", filters[field]):
				conditions.append(["owner", "=", filters[field]])
				is_user = False
			else:
				conditions.append([field, "=", filters[field]])

	results = frappe.get_list(
		"Trade Collection",
		filters=conditions,
		fields=["name as transaction_id", "firm_owner as owner_name", "registration_no as consumer_number", "dd_number as reference_number", "dd_date as payment_date", "dd_bank as bank_name","mobile_number","transaction_date","collection_status as payment_status","dd_applicant_name","dd_branch","dd_payee_name", 
			"owner as collection_by", "transaction_date", "creation", "ulb", "ulb_name", "assessment_year","total_paid as amount"],
		order_by="creation asc"
	)
	return results




@frappe.whitelist()
def update_neft_collection_status(rows_data, action,category):
	rows_data = frappe.parse_json(rows_data)
	try:
		for row in rows_data:
			update_data = {
				"payment_clear_date": getdate(row.get('payment_clear_date')),
				"remark": row.get('remark'),
				"collection_status": "Completed" if action == "Confirm" else "Bounce" if action == "Reject" else action,
				"payment_clearance_by": frappe.session.user
			}

			if action == "Reject":
				update_data.update({
					"deleted": True,
					"delete_reason": category + ' Payment Rejected'
				})

			frappe.db.set_value("Trade Collection", row.get('transaction_id'), update_data)

			if action == "Confirm":
				try:
					create_demand_settlement_record(row.get('consumer_number'), row.get('ulb'))
					if (row.get('consumer_number')):
						if not check_for_pending_demands(row.get('consumer_number')) : 
							license = frappe.get_doc("Trade License Master",row.get('consumer_number'))
							#generate_certificate_pdf(license,row.get('transaction_id'),"en")
				except Exception as e:
					trade_log_error("create_demand_settlement_record_failed", frappe.get_traceback(), trade_id=row.get('consumer_number'))
					
			if action == "Reject":
				create_neft_bounce_demand(
					ulb_city_code=row.get('ulb'),
					assessment_year=row.get('assessment_year'),
					trade_id=row.get('consumer_number'),
					amount=row.get('amount'),
					category=category
				)
				create_demand_settlement_record(row.get('consumer_number'), row.get('ulb'))

		return "success"

	except Exception as e:
		trade_log_error("update_cheque_collection_status", frappe.get_traceback())
	pass



@frappe.whitelist()
def generate_file(cheque_collections=None):
	if not cheque_collections:
		return

	payment_mode = json.loads(cheque_collections).get('category', [])
	wb = openpyxl.Workbook()
	ws = wb.active
	ws.title = payment_mode+" Details"

	headers = [
		'Sr No', 'Transaction ID', 'Trade License ID', 'Mobile No', 
		'Day Closure Status', 'Owner Name', 'Bank Name', 'Amount',
		'Day Closure Date', 'Transaction Date', 'Reference Number',
		'Reference Date', 'Day Closure By', 'Transaction Time',
		'Payment Status', 'Collection By', 'Clearance Date', 'Remark'
	]
	ws.append(headers)

	payment_details = json.loads(cheque_collections).get('payment_details', [])
	for row in payment_details:
		ws.append([
			row.get('idx'),
			row.get('transaction_id'),
			row.get('consumer_number'),
			row.get('mobile_number'),
			row.get('day_closure_status'),
			row.get('owner_name'),
			row.get('bank_name'),
			row.get('amount'),
			row.get('day_closure_date'),
			row.get('transaction_date'),
			row.get('reference_number'),
			row.get('payment_date'),
			row.get('day_closure_by'),
			row.get('transaction_time'),
			row.get('payment_status'),
			row.get('collection_by'),
			row.get('payment_clear_date'),
			row.get('remark')
		])

	output = BytesIO()
	wb.save(output)
	output.seek(0)

	frappe.local.response.filename = payment_mode + "_details.xlsx"
	frappe.local.response.filecontent = output.getvalue()
	frappe.local.response.type = "download"

	return frappe.local.response