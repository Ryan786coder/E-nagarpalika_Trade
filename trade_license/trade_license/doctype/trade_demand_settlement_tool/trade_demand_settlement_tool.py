# Copyright (c) 2025, Pratik Mane and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from trade_license.utils.common import trade_log_error
import json
from frappe.utils import today, nowdate, flt

class TradeDemandSettlementTool(Document):
	def after_insert(self):
		try:
			self.process_demand_clearing()
		except Exception as e:
			trade_log_error("Error in settlement after_insert", str(e), trade_id=self.trade_id)
	
	def process_demand_clearing(self):
		try:
			demand_data_json = self.trade_demands
			demand_data = json.loads(demand_data_json)
			application_no = frappe.db.get_value("Trade License Master",self.trade_id,"application_no")
			reference_doc = [self.trade_id]
			if application_no:
				reference_doc.append(application_no)
			if demand_data:
				TradeDemand = frappe.qb.DocType("Trade Demand")
				TradeLicense = frappe.qb.DocType("Trade License Master")
				(
					frappe.qb.update(TradeDemand)
					.set(TradeDemand.cleared, 0)
					.set(TradeDemand.cleared_date, None)
					.set(TradeDemand.receipt_number, None)
					.set(TradeDemand.status, "Active")
					.where(
						(TradeDemand.deleted == 0) &
						(TradeDemand.demand_modified == 0) &
						(
							TradeDemand.reference_document.isin(reference_doc) |
							(TradeDemand.trade_license == self.trade_id)
						)
					)
				).run()
				frappe.db.commit()
			self.initate_demand_clearing_process(demand_data)

		except Exception as e:
			trade_log_error("process_demand_clearing", str(e), trade_id = self.trade_id)
	
	def initate_demand_clearing_process(self, demand_data):
		remaining_collection = flt(self.total_collection, 2)
		sorted_data = sorted(demand_data, key=lambda x: x['assessment_year'])
		clear_demands = []
		try:
			for demand in sorted_data:
				if remaining_collection <= 0:
					break

				demand_amount = flt(demand.get("demand_amount"), 2)

				if demand_amount <= remaining_collection:
					remaining_collection -= demand_amount
					clear_demands.append(demand["name"])
				else:
					self.split_and_clear_demand(demand['name'], remaining_collection)
					remaining_collection = 0
					clear_demands.append(demand["name"])
			self.update_demands(clear_demands)

		except Exception as e:
			trade_log_error("initate_demand_clearing_process", str(e), trade_id=self.trade_id)

	def update_demands(self, clear_demands):
		if clear_demands:
			try:
				# demand_table_name = get_demand_table_name(self.ulb_city_code)
				TradeDemand = frappe.qb.DocType("Trade Demand")
				(
					frappe.qb.update(TradeDemand)
					.set(TradeDemand.cleared, 1)
					.set(TradeDemand.cleared_date, nowdate())
					.set(TradeDemand.status, "Active")
					.where(TradeDemand.name.isin(clear_demands))
				).run()
				frappe.db.commit()

				self.cleared_trade_demands = json.dumps(clear_demands)
				self.flags.ignore_permissions = True
				self.save()

			except Exception as e:
				trade_log_error("Error updating trade demands", str(e), trade_id=self.trade_id)

	def split_and_clear_demand(self, demand_name, amount_paid):
		# demand_table_name = get_demand_table_name(self.ulb_city_code)

		demand_doc = frappe.get_doc("Trade Demand", demand_name)

		# Create a new demand for the remaining unpaid amount
		remaining_amount = flt((demand_doc.demand_amount - amount_paid), 2)
		if remaining_amount > 0:
			new_trade_demand = frappe.copy_doc(demand_doc)
			new_trade_demand.demand_amount = remaining_amount
			new_trade_demand.is_cleared = False
			new_trade_demand.receipt_number = ""
			new_trade_demand.demand_generation_method = "Clearing Engine"
			new_trade_demand.flags.ignore_permissions = True
			new_trade_demand.save()

		# Update the original demand with the paid amount and mark it as cleared
		demand_doc.demand_amount = flt(amount_paid, 2)
		demand_doc.cleared = True
		demand_doc.cleared_date = nowdate()
		demand_doc.flags.ignore_permissions = True
		demand_doc.save()
