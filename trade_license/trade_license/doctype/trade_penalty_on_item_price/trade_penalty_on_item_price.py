# # Copyright (c) 2025, Pratik Mane and contributors
# # For license information, please see license.txt

import frappe
from frappe.model.document import Document
from trade_license.utils.common import trade_log_error
from datetime import datetime
from frappe import _

class TradePenaltyonItemPrice(Document):

	@frappe.whitelist()
	def penalty_generation_job(self):
		try:
			penalty_details = frappe.get_doc("Trade Penalty Configuration", {'ulb': self.ulb})

			penalty_rule = None
			penalty_value = 0
			applicable_on = None
			for penalty_data in penalty_details.penalty_details:
				if penalty_data.fiscal_year == self.fiscal_year:
					penalty_rule = penalty_data.penalty_rule
					penalty_value = penalty_data.percent
					applicable_on = penalty_data.applicable_on
					break
			if applicable_on == "TEMPLATE BASED":
				penalty_details = frappe.get_doc("Trade ULB Wise Penalty Template", {'ulb': self.ulb})
				penalty_component=[]
				for penalty_com in penalty_details.trade_tax_penalty_component:
					penalty_component.append(penalty_com.trdae_tax_penalty_component)
				applicable_on = penalty_component

			demand_details = frappe.get_list(
				"Trade Demand",
				filters={
					"ulb": self.ulb,
					"assessment_year": self.fiscal_year,
					"deleted": '0',
					"cleared": '0',
					"demand_type": ["in", applicable_on]
				},
				fields=["*"]
			)

			batch_size = 500
			for i in range(0, len(demand_details), batch_size):
				batch = demand_details[i:i+batch_size]
				frappe.enqueue(
					process_penalty_batch,
					doc=self,
					penalty_batch=batch,
					penalty_rule=penalty_rule,
					penalty_value=penalty_value,
					queue="default",
					timeout=6000
				)

			return "Penalty generation jobs enqueued."

		except Exception:
			trade_log_error("penalty_generation_job", frappe.get_traceback(), self.ulb)


def process_penalty_batch(doc,penalty_batch,penalty_rule,penalty_value):
	success_trade_licenses = []
	failed_demands = []
	try:
		if not penalty_rule:
			frappe.throw(_("No matching penalty rule found for fiscal year."))

		for demand_info in penalty_batch:
			try:
				if demand_info['demand_amount'] > 0 and demand_info['trade_license']:
					if penalty_rule == "Fixed Percentage":
						penalty_amount = demand_info['demand_amount'] * (penalty_value / 100)
					elif penalty_rule == "Fixed Amount":  # Fixed Amount
						penalty_amount = penalty_value
					else:
						continue
					trade_demand = frappe.new_doc("Trade Demand")
					trade_demand.ulb = doc.ulb
					trade_demand.posting_date = datetime.today()
					trade_demand.assessment_year = demand_info['assessment_year']
					trade_demand.demand_type = "PV"
					trade_demand.trader_name = demand_info.get('trader_name') or demand_info.get('applicant_name')
					trade_demand.trade_license = demand_info['trade_license']
					trade_demand.remarks = "Penalty Apply for Dues"
					trade_demand.demand_amount = penalty_amount
					trade_demand.demand_generation_method = "Unpaid Demand Penalty"
					trade_demand.reference_document = demand_info['name']
					trade_demand.status = "Active"
					trade_demand.is_system_generated = True
					trade_demand.zone = demand_info['zone']
					trade_demand.ward = demand_info['ward']

					trade_demand.flags.ignore_permissions = True
					trade_demand.save()

					success_trade_licenses.append(demand_info['trade_license'])
					
			except Exception as e:
				failed_demands.append({
					"trade_license": demand_info.get("trade_license"),
					"error": frappe.get_traceback()
				})
	except Exception:
		trade_log_error("process_penalty_batch", frappe.get_traceback(), doc.ulb)

	trade_log_error(method="process_penalty_batch success_trade_licenses", request_data=str(success_trade_licenses), ulb=doc.ulb)
	trade_log_error(method="process_penalty_batch failed_demands", request_data=str(failed_demands), ulb=doc.ulb)