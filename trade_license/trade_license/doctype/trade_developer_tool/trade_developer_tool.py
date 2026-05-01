# Copyright (c) 2025, Sadikur Rahman and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from trade_license.utils.common import generate_certificate_pdf, trade_log_error
from frappe.utils import getdate, nowdate
from erpnext.accounts.utils import get_fiscal_year
from frappe import _

class TradeDeveloperTool(Document):
	def validate(self):
		if not self.bulk_upload :
			self.fetch_certificate_data()
		else:
			self.fetch_trade_ids()

	def fetch_trade_ids(self):
		uploaded_trade_ids = self.trade_id_input.split(',')
		if len(uploaded_trade_ids)>0:
			print(f"len of trade_id_input {len(uploaded_trade_ids)}\n",uploaded_trade_ids)
			for id in uploaded_trade_ids:
				receipt_no = frappe.db.get_value("Trade Collection",{"registration_no":id , "assessment_year":self.assessment_year},"name")
				self.receipt_no = receipt_no
				self.trade_license_no = id
				self.fetch_certificate_data()
		else:
			trade_ids = frappe.get_all("Trade License Master",{"ulb":self.ulb})

	def fetch_certificate_data(self):
		trade_license_data = frappe.get_doc("Trade License Master", self.trade_license_no)
		failed_licenses = []

		certificates = trade_license_data.license_certificate

		# Case 1: No certificate rows → generate certificate
		if not certificates:
			generate_new = True
		else:
			# Filter non-expired certificates
			valid_current_fy = [
				c for c in certificates
				if c.certificate_status != "Expired"
				and c.certificate_year == self.assessment_year
			]

			# Case 2: All expired → generate certificate
			generate_new = len(valid_current_fy) == 0

		# If we need to generate a new certificate
		if generate_new:
			updated_license = self.update_license(trade_license_data)
			if updated_license:
				receipt_no = self.receipt_no if self.receipt_no else frappe.db.get_value(
					"Trade Collection",
					{"registration_no": self.trade_license_no, "assessment_year": self.assessment_year},
					"name"
				)
				response = generate_certificate_pdf(trade_license_data, receipt_no)
				if not response:
					failed_licenses.append(self.trade_license_no)

		else:
			# We have at least one non-expired certificate
			for certificate in certificates:
				if certificate.certificate_status != "Expired" and certificate.certificate_year == self.assessment_year:

					receipt_no = self.receipt_no if self.receipt_no else frappe.db.get_value(
						"Trade Collection",
						{"registration_no": self.trade_license_no, "assessment_year": self.assessment_year},
						"name"
					)

					certificate_details = frappe.get_all(
						"Trade Certificate",
						{"parent": self.trade_license_no,
						"certificate_status": "Active",
						"certificate_year": self.assessment_year},
						["dispatch_no","certificate_year","issue_date","end_date","name","is_nonveg","receipt_no"]
					)

					response = generate_certificate_pdf(trade_license_data, receipt_no)
					if not response:
						failed_licenses.append(self.trade_license_no)
					break  # process only first valid non-expired certificate

		self.failed_trade_id = str(failed_licenses)

		
		
		
	def update_license(self,trade_license_data):
		existing_license = trade_license_data
		if not existing_license:
			frappe.throw(_(f"A Trade Collection does not exists for Cashdesk ID: {self.name}"))
			return False
		license_data = self.get_license_details(existing_license)
		
		if (license_data.get('dispatch_no')):
			existing_license.append('license_certificate',license_data)
			existing_license.save(ignore_permissions=True)
			return existing_license
		else:
			return False
	
	def get_license_details(self,license_doc):
		try:
			date = getdate(self.creation)
			year = date.year
			month = date.month
			latest_dispatch = frappe.get_all(
				"Trade Certificate",
				filters={
					"dispatch_no": ["like", f"{license_doc.ulb}-{month}-{year}-%"]
				},
				fields=["dispatch_no"],
				order_by="creation DESC",
				limit_page_length=1
			)

			if latest_dispatch:
				last_dispatch_no = latest_dispatch[0]["dispatch_no"]
				last_sequence = int(last_dispatch_no.split("-")[-1])
				new_sequence = last_sequence + 1
			else:
				new_sequence = 1 

			formatted_seq = f"{new_sequence:08d}"
			dispatch_no = f"{license_doc.ulb}-{month}-{year}-{formatted_seq}"

			while frappe.db.exists("Trade Certificate", {"dispatch_no": dispatch_no}):
				new_sequence += 1
				formatted_seq = f"{new_sequence:08d}"
				dispatch_no = f"{license_doc.ulb}-{month}-{year}-{formatted_seq}"

			result = {}

			# Get all trade types marked as non-veg
			nonveg_trade_types = frappe.get_all(
				"Trade Type",
				filters={"is_nonveg": 1},
				pluck="name"  # returns a flat list of trade type names
			)

			# Get all item codes from Trade Item Price where trade_type is in the non-veg trade types
			if nonveg_trade_types:
				trade_items = frappe.get_all(
					"Trade Item Price",
					filters={"trade_type": ["in", nonveg_trade_types]},
					pluck="item_code"
				)
			else:
				trade_items = []

			# Determine if any of the license item details match
			result = {}
			result['is_nonveg'] = 0  # default

			if trade_items:
				for item in license_doc.license_item_details:
					if item.item_code in trade_items:
						result['is_nonveg'] = 1
						break  # no need to check further

				
			result['dispatch_no'] = dispatch_no
			result['certificate_year'] = self.assessment_year
			issue_date = frappe.get_value("Trade Collection",self.receipt_no,"posting_date")
			result['issue_date'] = issue_date if issue_date else nowdate()
			result['certificate_status'] = "Active"
			result['receipt_no'] = self.receipt_no
			result['ulb'] = license_doc.ulb
			result['end_date'] = get_fiscal_year(nowdate(), verbose=1)[2]
			return result
		except Exception as e:
			trade_log_error("Failed to add license data for license certificate", frappe.get_traceback())
			
@frappe.whitelist()
def remove_certificate(license, year, receipt_no):
    try:
        doc = frappe.get_doc("Trade License Master", license)
        
        deleted_cer = frappe.get_all(
            "Trade Certificate",
            filters={
                "parent": license,
                "deleted": 1,
                "certificate_year": year,
                "receipt_no": receipt_no
            },
            fields=["name", "dispatch_no", "certificate_year", "issue_date",
                    "end_date", "is_nonveg", "receipt_no"]
        )
        
        if not deleted_cer:
            return {"success": False, "message": "No deleted certificate found."}
        
        removed = False
        for d in doc.license_certificate:
            if d.name == deleted_cer[0].name and d.deleted == 1:
                doc.remove(d)
                removed = True
                break

        if removed:
            doc.save()
            frappe.db.commit()
            return {"success": True, "message": "Certificate removed successfully."}
        else:
            return {"success": False, "message": "Certificate not found in the license."}
    
    except Exception as e:
        return {"success": False, "message": str(e)}
