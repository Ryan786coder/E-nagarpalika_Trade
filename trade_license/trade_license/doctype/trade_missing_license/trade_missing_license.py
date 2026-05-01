# Copyright (c) 2025, Pratik Mane and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document  
import json
from trade_license.utils.common import trade_log_error
from frappe import _
import re

class TradeMissingLicense(Document):
	def validate(self):
		if self.get("__islocal"):
			self.validate_documents()
			self.validate_item_code()
		if self.partner_details:
			self.partner_details_validation()

		update_file_attachments(self)

	def after_insert(self):
		try:
			registration_number = self.generate_license()
			if registration_number:
				self.db_set("registration_number", registration_number)
			
		except Exception as e:
			trade_log_error("after_insert error", frappe.get_traceback(), self.ulb)
	@frappe.whitelist()
	def validate_item_code(self):
		valid_ulb = frappe.db.exists("Trade ULB Rate Template",self.ulb)
		if(len(self.trade_items)>0 and not valid_ulb):
			for item in self.trade_items:
				if not item.item_code : 
					frappe.throw(_("Item Is not added"))


	@frappe.whitelist()
	def set_details(self):
		if self.ulb:
			self.form_fees = get_form_fees(self.ulb,self.date_of_application)
			self.city,self.pin_code = frappe.db.get_value("ULB Ward Zone Mapping",{'ulb_city_code':self.ulb},['city','pincode'])
			self.firm_pin_code = self.pin_code

			is_firm_type_ulb=frappe.db.get_all('Trade ULB Rate Template', filters={'ulb' : self.ulb}, fields=["name","form_fees"])
			self.append_attachment_configuration()
			if is_firm_type_ulb:
				for firm_data in is_firm_type_ulb:
					self.is_firm_rate_type=1
					self.form_fees=firm_data.form_fees
			else:
				self.is_firm_rate_type=0

	@frappe.whitelist()
	def firm_calculat_amount(self):
		try:
			is_firm_type_ulb=frappe.db.get_all('Trade ULB Rate Template', filters={'ulb' : self.ulb}, fields=["max_range"])
			max_amount=is_firm_type_ulb[0]['max_range']
			if self.is_firm_rate_fix == 1:
				self.total_amount = self.firm_type_wise_rate + self.form_fees
			else:
				self.total_amount = self.firm_size_in_sq_feet * self.firm_type_wise_rate + self.form_fees
			if self.total_amount > max_amount:
				self.total_amount = max_amount
			self.update_trade_charges()
		except Exception as e:
			trade_log_error("firm_calculat_amount", frappe.get_traceback())


	@frappe.whitelist()
	def set_details_firm_details_same_as_general_details(self):
		if self.firm_details_same_as_general_details == 1:
			self.firm_houseplotbuilding_no=self.houseplotbuilding_no
			self.firm_street=self.street
			self.firm_pin_code=self.pin_code
			self.firm_ward=self.ward
			self.firm_zone=self.zone
			self.firm_colony=self.colony
		else:
			self.firm_houseplotbuilding_no=None
			self.firm_street=None
			self.firm_pin_code=None
			self.firm_ward=None
			self.firm_zone=None
			self.firm_colony=None

	@frappe.whitelist()
	def partner_details_validation(self):
		required_rows = int(self.joint_partner_name_if_any) if self.joint_partner_name_if_any.isdigit() else 0
		actual_rows = len(self.partner_details) if self.partner_details else 0

		if self.joint_partner_name_if_any != "N/A" and actual_rows != required_rows:
			frappe.throw(_(f"Please add exactly {required_rows} partner details."))

		if self.joint_partner_name_if_any != "N/A":
			for row in self.partner_details:
				if not row.partner_name or not row.document or not row.mobile:  # Add your required fields here
					frappe.throw(_("Please fill in all required fields for each partner."))


	@frappe.whitelist()
	def validate_documents(self):
		try:
			mandatory_documents = [doc.get('gov_id') for doc in self.upload_documents if doc.get('mandatory')]
			missing_documents = [
				doc for doc in mandatory_documents 
				if not any(upload.gov_id == doc and upload.attachment for upload in self.upload_documents)
			]
			if missing_documents:
				missing_items = ''
				for i in missing_documents:
					missing_items += "<li>" + i + "</li>"
				msg  = (_("""Attachments missing for mandatory documents: {0}""".format(missing_items)))
				frappe.throw(msg)
				trade_log_error("Mandatory documents missing", frappe.get_traceback(),self.ulb)
			for is_image in self.upload_documents :

				document_path=is_image.get('attachment')

				if is_image.get('is_img'):
					if document_path:
						file_extension = document_path.split('.')[-1].lower()

						if file_extension not in ['jpg', 'jpeg', 'png']:
							frappe.throw(_("Only JPG, JPEG, or PNG files are allowed for Photograph documents."))
							trade_log_error("Only JPG, JPEG, or PNG files are allowed for Photograph documents", frappe.get_traceback(),self.ulb)
					else:
						frappe.throw(_("Please upload a file for Photograph document."))
			return "Success"
		except Exception as e:
			trade_log_error("failed to validate documents", frappe.get_traceback() ,self.ulb)
	
	@frappe.whitelist()
	def append_attachment_configuration(self):
		try:
			self.set("upload_documents", [])
			if frappe.db.exists("ULB wise Trade License Configuration", self.ulb):
				trade_attachments = frappe.get_doc("ULB wise Trade License Configuration", self.ulb)
				for document_types in trade_attachments.get("attachment_config", []):
					if document_types.get('mandatory'):
						star = "<span style='color: red;'>*</span>" if document_types.get('mandatory') else ""
						self.append('upload_documents',{
							"gov_id": document_types.get('document'),
							"documents":f"{document_types.get('document')} {star}",
							"mandatory": document_types.get('mandatory'),
							"is_img": document_types.get('is_img')
						})
					else:
						self.append('upload_documents',{
							"gov_id": document_types.get('document'),
							"documents":f"{document_types.get('document')}",
							"is_img": document_types.get('is_img')
						})

			else:
				trade_attachments = frappe.get_doc("Attachment Configuration", "Trade License")
				for document_types in trade_attachments.get("documents", []):
					if document_types.get('mandatory'):
						star = "<span style='color: red;'>*</span>" if document_types.get('mandatory') else ""
						self.append('upload_documents',{
							"gov_id": document_types.get('document'),
							"documents":f"{document_types.get('document')} {star}",
							"mandatory": document_types.get('mandatory'),
							"is_img": document_types.get('is_img')
						})

		except Exception as e:
			trade_log_error("append_attachment_configuration", frappe.get_traceback(), self.ulb)
		
	@frappe.whitelist()
	def set_firm_rate_data(self):
		try:
			firm_type=frappe.qb.DocType('Trade Firm Type Rate')
			type_data = (
				frappe.qb.from_(firm_type)
				.select(firm_type.rate,firm_type.is_fixed_rate)
				.distinct()
				.where(firm_type.parent == self.ulb)
				.where(firm_type.type == self.trade_firm_type)
				)
			rate_data=type_data.run(as_dict=True)
			self.firm_type_wise_rate=rate_data[0]["rate"]
			self.is_firm_rate_fix=rate_data[0]["is_fixed_rate"]
			return type_data.run()
		except Exception as e:
			trade_log_error("set_firm_rate_data", frappe.get_traceback(), self.ulb)
		
	@frappe.whitelist()
	def join_patner_otp_validation(self, row):
		try:
			if row.get("mobile_verified") == 1:
				frappe.throw(_("Mobile number already verified."))
			elif not row.get("partner_name"):
				frappe.throw(_("Please Enter Partner Name first."))
			elif not row.get("document"):
				frappe.throw(_("Please Upload Valid Partner Documents."))
			elif not row.get("partner_photo"):
				frappe.throw(_("Please Upload Partner Photo."))
			elif row.get("mobile"):
				# Check if mobile number is a 10-digit number
				if not re.fullmatch(r"\d{10}", row["mobile"]):
					frappe.throw(_("Mobile number must be exactly 10 digits and contain only numbers."))
			else:
				frappe.throw(_("Please Enter Mobile number first."))
			document_path=row.get("partner_photo")
			if document_path:
				file_extension = document_path.split('.')[-1].lower()
				if file_extension not in ['jpg', 'jpeg', 'png']:
					frappe.throw(_("Only JPG, JPEG, or PNG files are allowed for Photograph documents."))
			return "Success"
		except Exception:
			trade_log_error("join_patner_otp_validation", frappe.get_traceback())

	@frappe.whitelist()
	def item_calculation_detail(self):
		try:
			self.service_charge = 0
			self.item_fees  = 0

			for row in self.trade_items:
				row.ulb=self.ulb
				rate_details = get_rate_details(row.get("item_code"), self.trade_type, self.ulb, self.date_of_application)
				if rate_details:
					if not row.get("quantity"):
						row.quantity = rate_details.get("quantity", 1)
					row.rate = rate_details.get("rate", 0)
					row.price_per_unit = rate_details.get("price_per_unit", 0)
					row.description = rate_details.get("item_name", "")
					row.service_charge = rate_details.get("service_charge", 0)

				# Calculate row-specific service amount and update totals
				row.service_amount = (row.get("quantity")) * row.get("service_charge")
				row.total_amount = (row.get("quantity")) * row.get("rate")
				self.service_charge += row.get("service_amount") 
				self.item_fees  += row.get("total_amount")

			# Set totals on the document
			self.update_trade_charges()
			self.total_amount = self.item_fees + self.service_charge + self.form_fees
			

		except Exception as e:
			trade_log_error("item_calculation_detail", frappe.get_traceback())


	@frappe.whitelist()
	def validate_property_id_with_ulb(self, property_id):
		if not (property_id and self.ulb):
			frappe.throw(_("Property ID and ULB is required to fetch connection details."))

		valid_property_data=frappe.db.get_all("Property", filters={"ulb_city_code" : self.ulb, "name": property_id}, pluck="name")
		if not valid_property_data:
			frappe.throw(_("Invalid Property ID for the entered ULB. Please correct and try again."))
		return True
	

	def update_trade_charges(self):
		try:
			if self.is_firm_rate_type ==1:
				demands = {
					"IF": self.total_amount - self.form_fees,
					"FF": self.form_fees
				}
			else:
				demands = {
					"F": self.item_fees,
					"G": self.service_charge,
					"FF": self.form_fees
				}
			if any(demands.values()):  
				existing_entries = {row.demand_type: row for row in self.trade_charges}
				for demand_type, amount in demands.items():
					if amount > 0:
						if demand_type in existing_entries:
							existing_entries[demand_type].demand_amount = amount
						else:
							self.append("trade_charges", {
								"demand_type": demand_type,
								"demand": frappe.db.get_value("Trade Demand Type", {"demand_type": demand_type, "active": 1}, "description"),
								"demand_amount": amount
							})
			else:
				self.set("trade_charges", [])
		except Exception as e:
			trade_log_error("update_trade_charges", frappe.get_traceback(), self.ulb)

	def generate_license(self):

		try:
			license_doc = frappe.new_doc("Trade License Master")
			license_doc.ulb = self.ulb
			license_doc.application_no = self.name
			license_doc.is_missing_connection = 1
			license_doc.application_date = self.date_of_application
			license_doc.status = "Active"
			license_doc.old_registration_no = self.enp_1_registration_number
			license_doc.owner_name = self.applicant_name
			license_doc.owner_relationship = self.applicant_relationship
			license_doc.father_name = self.father_name
			license_doc.firm_name = self.firm_name
			license_doc.firm_type = self.firm_type
			license_doc.ward = self.firm_ward
			license_doc.zone = self.firm_zone
			license_doc.pincode = self.firm_pin_code
			license_doc.applicant_ward = self.ward
			license_doc.applicant_zone = self.zone
			license_doc.applicant_pincode = self.pin_code
			license_doc.mobile = self.mobile
			license_doc.email = self.email
			license_doc.street = self.firm_street
			license_doc.applicant_street = self.street
			license_doc.trade_type = self.trade_type
			license_doc.houseplotbuilding_no = self.firm_houseplotbuilding_no
			license_doc.applicant_houseplotbuilding_no = self.houseplotbuilding_no
			license_doc.applicant_colony = self.colony
			license_doc.colony = self.firm_colony
			license_doc.joint_partner = self.joint_partner_name_if_any

			valid_ulb = frappe.db.exists("Trade ULB Rate Template", self.ulb)
			if valid_ulb:
				license_doc.firm_size_in_sq_feet = self.firm_size_in_sq_feet
				license_doc.trade_firm_type = self.trade_firm_type
				license_doc.form_fees = self.form_fees
				license_doc.total_amount = self.total_amount
				license_doc.firm_type_wise_rate = self.firm_type_wise_rate
			else:
				for row in self.trade_items:
					license_doc.append("license_item_details", {
						"item_code": row.get('item_code'),
						"quantity": row.get('quantity'),
						"rate": row.get('rate'),
						"ulb": self.ulb,
						"description": row.get('description'),
						"total_amount": row.get('total_amount'),
					})

			for partner_detail in self.get("partner_details", []):
				license_doc.append("partner_details", {
					"partner_name": partner_detail.get('partner_name'),
					"document": partner_detail.get('document'),
					"partner_photo": partner_detail.get('partner_photo'),
					"mobile": partner_detail.get('mobile'),
					"mobile_verified": partner_detail.get('mobile_verified')
				})
			
			owner_image_url = [document.attachment for document in self.upload_documents if document.gov_id == "Owner Photograph"]
			license_doc.owner_profile_picture = owner_image_url[0] if len(owner_image_url) > 0 else ''
			license_doc.upload_documents = self.upload_documents
			
			license_doc.flags.ignore_permissions = True
			license_doc.insert()
			frappe.db.commit()

			
			return license_doc.name
			
		except Exception as e:
			trade_log_error("Failed to generate Trade License from Application", frappe.get_traceback(), trade_id=self.name)
			return False


@frappe.whitelist()
def update_file_attachments(doc):
	try:
		if isinstance(doc, str):
			doc = json.loads(doc)

		result_url_list = []

		if doc.get("upload_documents"):
			
			for document in doc.get("upload_documents"):
				file_url = document.get("attachment")
				attached_to_doctype = document.get("parenttype")
				attached_to_name = document.get("parent")
				if file_url:
					result_url = update_file_attached_doc_name(file_url, attached_to_doctype, attached_to_name)
					if result_url:
						result_url_list.append(result_url)

		if doc.get("partner_details"):
			for document in doc.get("partner_details"):
				document_url = document.get("document")
				attached_to_doctype = document.get("parenttype")
				attached_to_name = document.get("parent")
				if file_url:
					result_url = update_file_attached_doc_name(document_url, attached_to_doctype, attached_to_name)
					if result_url:
						result_url_list.append(result_url)
				partner_photo_url = document.get("partner_photo")
				if file_url:
					result_url = update_file_attached_doc_name(partner_photo_url, attached_to_doctype, attached_to_name)
					if result_url:
						result_url_list.append(result_url)
				


		if result_url_list:
			result_url_string = "\n".join(result_url_list)
			result = "Attached Name of File doctype has been successfully changed for \n" + result_url_string
			return result

	except Exception as e:
		trade_log_error("update_file_attachments", frappe.get_traceback())
			
def update_file_attached_doc_name(file_url, attached_to_doctype, attached_to_name):
	File = frappe.qb.DocType("File")
	if frappe.db.exists("File", {"file_url": file_url, "attached_to_doctype": attached_to_doctype}):
		try:
			(
				frappe.qb.update(File)
				.set(File.attached_to_name, attached_to_name)
				.where((File.file_url == file_url) & (File.attached_to_doctype == attached_to_doctype))
			).run()
			return file_url

		except Exception as e:
			trade_log_error("Error updating File attached_to_name",frappe.get_traceback())

	else:
		trade_log_error("File doesn't exists")

@frappe.whitelist()
def get_rate_details(item_code,trade_type,ulb,date):
	filters = [
		["ulb","=",ulb],
		["trade_type","=",trade_type],
		["item_code","=",item_code],
		["valid_from","<=",date],
		["valid_to",">=",date]
	]
	trade_item_details = frappe.get_all(
		"Trade Item Price",filters=filters,fields=["*"]
	)

	if len(trade_item_details)>=1:
		return trade_item_details[0]
	else:
		frappe.throw(_("Rate not configured for the selected item"))

def get_form_fees(ulb,date):
	filters = [
		["ulb","=",ulb],
		["valid_from","<=",date],
		["valid_to",">=",date]
	]
	form_fees = frappe.get_all(
		"Trade Form Fee Config",
		filters=filters,
		fields=["form_fee"]
	)
	if len(form_fees)>=1:
		return form_fees[0].form_fee or 0.0
	else:
		return 0.0

