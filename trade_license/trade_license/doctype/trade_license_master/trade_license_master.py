# Copyright (c) 2025, Pratik Mane and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class TradeLicenseMaster(Document):
    
	def validate(self):
		if self.is_new():
			self.set_item_hindi_description()
	
 
	@frappe.whitelist()
	def set_item_hindi_description(self):
		for child in self.license_item_details:
			item_code = child.item_code
			item_name = child.description
			ulb = self.ulb
			trade_item_price = frappe.get_all(
				'Trade Item Price', 
				filters={'item_code': item_code, 'ulb': ulb,'item_name': item_name},
				fields=['description_in_hindi']
			)
			if trade_item_price:
				child.description_in_hindi = trade_item_price[0].get('description_in_hindi')
