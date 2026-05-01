import frappe
from frappe import _
from frappe.utils import nowdate
from trade_license.utils.common import trade_log_error

def create_cheque_bounce_demand(ulb_city_code = None, assessment_year = None, trade_id = None, cheque_amount = 0):
	try:
		cheque_bounce_value = 0
		cheque_bounce_dict = frappe.db.get_value("Trade Cheque Bounce", 
			{
				"parent" : ulb_city_code,
				"fiscal_year" : assessment_year
			},
			["fees_rate", "fees_percentage"],
			as_dict = True
		)

		if cheque_bounce_dict:
			cheque_bounce_fees = cheque_amount * (cheque_bounce_dict.get("fees_percentage", 0) / 100)
			cheque_bounce_value = max(cheque_bounce_dict.get("fees_rate", 0), cheque_bounce_fees)
		else:
			trade_log_error("Penalty config not found", frappe.get_traceback(),ulb=ulb_city_code)

		if cheque_bounce_value > 0:
			demand = {
				"is_system_generated": True,
				"trade_license": trade_id,
				"ulb": ulb_city_code,
				"assessment_year": assessment_year,
				"demand_type": "PV",
				"status" : "Active",
				"demand_amount": cheque_bounce_value,
				"posting_date": nowdate(),
				"remarks": "Cheque Bounce Penalty",
				"demand_generation_method": "Auto Generated"
			}

			penalty_demand = frappe.new_doc("Trade Demand")
			penalty_demand.update(demand)
			penalty_demand.flags.ignore_permissions = True
			penalty_demand.save()

	except Exception as e:
		trade_log_error("create_cheque_bounce_demand", frappe.get_traceback())
		

def create_neft_bounce_demand(ulb_city_code = None, assessment_year = None, trade_id = None, amount = 0, category = None):
	try:
		if category == "NEFT":
			doc_name = "Trade NEFT Bounce"
			rmks = "NEFT Bounce Penalty"
		elif category == "RTGS":
			doc_name = "Trade RTGS Bounce"
			rmks = "RTGS Bounce Penalty"
		else:
			doc_name = "Trade DD Bounce"
			rmks = "DD Bounce Penalty"
		bounce_value = 0
		bounce_dict = frappe.db.get_value(doc_name, 
			{
				"parent" : ulb_city_code,
				"fiscal_year" : assessment_year
			},
			["fees_rate", "fees_percentage"],
			as_dict = True
		)

		if bounce_dict:
			bounce_fees = amount * (bounce_dict.get("fees_percentage", 0) / 100)
			bounce_value = max(bounce_dict.get("fees_rate", 0), bounce_fees)
		else:
			trade_log_error("Penalty config not found", frappe.get_traceback(),ulb=ulb_city_code)

		if bounce_value > 0:
			demand = {
				"is_system_generated": True,
				"trade_license": trade_id,
				"ulb": ulb_city_code,
				"assessment_year": assessment_year,
				"demand_type": "PV",
				"status" : "Active",
				"demand_amount": bounce_value,
				"posting_date": nowdate(),
				"remarks": rmks,
				"demand_generation_method": "Auto Generated"
			}

			penalty_demand = frappe.new_doc("Trade Demand")
			penalty_demand.update(demand)
			penalty_demand.flags.ignore_permissions = True
			penalty_demand.save()

	except Exception as e:
		trade_log_error("create_neft_bounce_demand", frappe.get_traceback())