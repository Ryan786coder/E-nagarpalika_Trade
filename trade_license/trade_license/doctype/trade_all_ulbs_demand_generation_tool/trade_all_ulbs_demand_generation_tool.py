# Copyright (c) 2025, Sadikur Rahman and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from trade_license.utils.common import trade_log_error


class TradeAllULBsDemandGenerationTool(Document):
	@frappe.whitelist()
	def generate_demand_for_ulbs(self):
		try:
			for ulb in self.get("ulb_list"):
				demand_tool = frappe.new_doc("Trade Demand Generation Tool")
				demand_tool.ulb = ulb.get("ulb")
				demand_tool.assessment_year = self.get("assessment_year")
				demand_tool.create_job = True
				demand_tool.flags.ignore_permissions = True
				demand_tool.insert()
				demand_tool.manauly_create_trade_demand()

			return True

		except Exception as e:
			trade_log_error("generate_demand_for_ulbs", frappe.get_traceback())
			return False

