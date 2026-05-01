# Copyright (c) 2025, Pratik Mane and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class TradeItemMaster(Document):
	def validate(self):
		self.create_concatenation_name()

	def create_concatenation_name(self):
		self.item_detail = f"{self.item_code} / {self.item_name}"