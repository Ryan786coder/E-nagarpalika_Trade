# Copyright (c) 2025, Pratik Mane and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from trade_license.utils.common import create_demand_settlement_record


class TradeCollection(Document):
	# def after_insert(self):
	# 	create_demand_settlement_record(self.registration_no,self.ulb)
	pass
