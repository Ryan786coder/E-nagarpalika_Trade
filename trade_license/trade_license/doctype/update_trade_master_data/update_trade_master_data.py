# Copyright (c) 2025, Pratik Mane and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from trade_license.trade_license.doctype.trade_license_application.trade_license_application import get_rate_details
from trade_license.utils.common import trade_log_error
from frappe import _


class UpdateTradeMasterData(Document):
	def validate(self):
		if self.partner_details:
			self.partner_details_validation()
		if self.get("__islocal"):
			self.validate_documents()
	@frappe.whitelist()
	def set_connection_value(self):
		try:
			details = frappe.get_doc('Trade License Master', self.registration_id)
			setattr(self, "ulb", details.ulb)
			setattr(self, "ulb_name", frappe.db.get_value("ULB", details.ulb, "ulb_name") or details.ulb)
			setattr(self, "samagra_id", details.samagra_id)
			setattr(self, "aadhar_id", details.aadhar_id)
			setattr(self, "property_id", details.property_id)
			setattr(self, "ghumasta_id", "test gumasta id")
			setattr(self, "trade_type", details.trade_type)
			setattr(self, "city", details.city)
			setattr(self, "ward", details.applicant_ward)
			setattr(self, "zone", details.applicant_zone)
			setattr(self, "colony", details.applicant_colony)
			setattr(self, "firm_ward", details.ward)
			setattr(self, "firm_zone", details.zone)
			setattr(self, "firm_colony", details.colony)
			setattr(self, "applicant_name", details.owner_name)
			setattr(self, "applicant_relationship", details.owner_relationship)
			setattr(self, "father_name", details.father_name)
			setattr(self, "mobile", details.mobile)
			setattr(self, "email", details.email)
			setattr(self, "old_license_number", details.old_registration_no)
			setattr(self, "merresfirm_name", details.firm_name)
			setattr(self, "firm_type", details.firm_type)
			setattr(self, "joint_partner_name_if_any", details.joint_partner)
			setattr(self, "houseplotbuilding_no", details.applicant_houseplotbuilding_no)
			setattr(self, "firm_houseplotbuilding_no", details.houseplotbuilding_no)
			setattr(self, "street", details.applicant_street)
			setattr(self, "pin_code", details.applicant_pincode)
			setattr(self, "firm_pin_code", details.pincode)
			setattr(self, "firm_street", details.street)
			setattr(self, "trade_items", details.license_item_details)
			setattr(self, "partner_details", details.partner_details)
			setattr(self, "up_upload_documents", details.upload_documents)
			if not details.upload_documents :	
				self.append_attachment_configuration()
		except Exception as e:
			trade_log_error("set_connection_value", frappe.get_traceback(), details.ulb, self.registration_id)


	@frappe.whitelist()
	def item_calculation_detail_for_missing(self):
		try:
			for row in self.trade_items:
				row.ulb=self.ulb
				rate_details = get_rate_details(row.get("item_code"), self.trade_type, self.ulb, self.date_of_application)
				if rate_details:
					row.quantity = row.get("quantity") or rate_details.get("quantity", 1)
					row.rate = rate_details.get("rate", 0)
					row.description = rate_details.get("item_name", "")
					row.service_charge = rate_details.get("service_charge", 0)
				row.service_amount = row.get("quantity") * row.get("service_charge")
				row.total_amount = row.get("quantity") * row.get("rate")
		except Exception as e:
			trade_log_error("item_calculation_detail_for_missing", frappe.get_traceback())

	@frappe.whitelist()
	def validate_documents(self):
		try:
			mandatory_documents = [doc.get('gov_id') for doc in self.up_upload_documents if doc.get('mandatory')]
			missing_documents = [
				doc for doc in mandatory_documents 
				if not any(upload.gov_id == doc and upload.attachment for upload in self.up_upload_documents)
			]
			if missing_documents:
				missing_items = ''
				for i in missing_documents:
					missing_items += "<li>" + i + "</li>"
				msg  = (_("""Attachments missing for mandatory documents: {0}""".format(missing_items)))
				frappe.throw(msg)
				trade_log_error("Mandatory documents missing", frappe.get_traceback(),self.ulb)

		except Exception as e:
			trade_log_error("failed to validate documents", missing_documents,self.ulb)
	
	@frappe.whitelist()
	def partner_details_validation(self):
		required_rows = int(self.joint_partner_name_if_any) if self.joint_partner_name_if_any.isdigit() else 0
		actual_rows = len(self.partner_details) if self.partner_details else 0

		if self.joint_partner_name_if_any != "N/A" and actual_rows != required_rows:
			frappe.throw(_(f"Please add exactly {required_rows} partner details."))

		if self.joint_partner_name_if_any != "N/A":
			for row in self.partner_details:
				if not row.partner_name :  # Add your required fields here
					frappe.throw(_("Please fill in all required fields for each partner."))


	@frappe.whitelist()
	def item_amount_calculation(self):
		try:
			total_amount = sum(row.total_amount for row in self.trade_items)
			total_service_charge = sum(row.service_charge for row in self.trade_items)
			for amount_row in self.amount:
				credit_amount = amount_row.get("credit_amount", 0)
				amount_row.fees = total_amount
				amount_row.penalty = amount_row.get("penalty", 0)  # Ensure penalty has a default value
				amount_row.gst_service_taxother_tax = total_service_charge
				amount_row.total = total_amount + amount_row.penalty + total_service_charge - credit_amount
		except Exception as e:
			trade_log_error("item_amount_calculation", frappe.ge_traceback())


	@frappe.whitelist()
	def append_attachment_configuration(self):
		if not self.registration_id:
			frappe.throw(_("Registarion Number not Found, Please go back and try again."))
		try:
			self.set("up_upload_documents", [])
			trade_attachments = frappe.get_doc("Attachment Configuration", "Trade License")
			
			for document_types in trade_attachments.get("documents", []):
				star = "<span style='color: red;'>*</span>" if document_types.get('mandatory') else ""
				self.append('up_upload_documents',{
					"gov_id": document_types.get('document'),
					"documents":f"{document_types.get('document')} {star}",
					"mandatory": document_types.get('mandatory')
				})
		except Exception as e:
			trade_log_error("append_attachment_configuration", frappe.get_traceback(), self.ulb)


	@frappe.whitelist()
	def update_applicant_master_data(self):
		if not self.registration_id:
			frappe.throw(_("Registration ID is required to update the Trade License Master."))

		try:
			doc = frappe.get_doc("Trade License Master", self.registration_id)

			# Updating fields
			doc.update({
				"ulb": self.ulb,
				"trade_type": self.trade_type,
				"ward": self.firm_ward,
				"zone": self.firm_zone,
				"city": self.city,
				"colony": self.firm_colony,
				"applicant_ward": self.ward,
				"applicant_zone": self.zone,
				"applicant_colony": self.colony,
				"email": self.email,
				"old_registration_no": self.old_license_number,
				"owner_name": self.applicant_name,
				"owner_relationship": self.applicant_relationship,
				"father_name": self.father_name,
				"firm_name": self.merresfirm_name,
				"firm_type": self.firm_type,
				"applicant_houseplotbuilding_no": self.houseplotbuilding_no,
				"houseplotbuilding_no": self.firm_houseplotbuilding_no,
				"mobile": self.mobile,
				"applicant_street": self.street,
				"applicant_pincode": self.pin_code,
				"pincode": self.firm_pin_code,
				"street": self.firm_street,
				"joint_partner": self.joint_partner_name_if_any
			})

			# Owner photograph
			if self.owner_photograph:
				doc.owner_profile_picture = self.owner_photograph

			# Handle trade items
			if isinstance(self.trade_items, list):
				doc.set("license_item_details", [])
				for row in self.trade_items:
					doc.append("license_item_details", {
						"item_code": row.get("item_code"),
						"quantity": row.get("quantity"),
						"rate": row.get("rate"),
						"ulb": self.ulb,
						"description": row.get("description"),
						"total_amount": row.get("total_amount"),
					})

			# Handle uploaded documents
			if isinstance(self.up_upload_documents, list):
				doc.set("upload_documents", [])
				for row in self.up_upload_documents:
					doc.append("upload_documents", {
						"gov_id": row.get("gov_id"),
						"documents": row.get("documents"),
						"mandatory": row.get("mandatory"),
						"id_number": row.get("id_number"),
						"attachment": row.get("attachment"),
					})

			# Handle partner details
			if isinstance(self.partner_details, list):
				doc.set("partner_details", [])
				for partner_detail in self.partner_details:
					doc.append("partner_details", {
						"partner_name": partner_detail.get("partner_name"),
						"document": partner_detail.get("document"),
					})

			# 🔍 AUTOMATIC MANDATORY VALIDATION
			doc.run_method("validate")   # <-- Frappe checks all mandatory fields here

			# Save document
			doc.save(ignore_permissions=True)
			frappe.db.commit()
			self.save()

			return {
				"status": "success",
				"message": "Trade License Master updated successfully."
			}

		except frappe.MandatoryError as e:
			msg = str(e)

			# Remove the "[Doctype, DocName]" part
			if ":" in msg:
				msg = msg.split(":", 1)[1].strip()   # keep only fields list

			frappe.throw(_("Mandatory field missing: {0}".format(msg)))


		except frappe.DoesNotExistError:
			frappe.throw(_("Trade License Master with ID {0} does not exist."
							.format(self.registration_id)))

		except Exception as e:
			frappe.log_error(frappe.get_traceback(), "Trade License Master Update Error")
			frappe.throw(_("An error occurred: {0}".format(str(e))))

	