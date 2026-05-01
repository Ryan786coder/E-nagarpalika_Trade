# Copyright (c) 2024, pranjal and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document  
import json
import datetime
from erpnext.accounts.utils import get_fiscal_year
from frappe.utils import nowdate,now
from trade_license.utils.common import trade_log_error,send_sms_template_trade_license
from frappe import _
import re
from frappe.model.workflow import apply_workflow
from trade_license.utils.workflow import update_document_status, update_document_status_for_ulb

class TradeLicenseApplication(Document):
		
	def validate(self):
		if self.self_declaration == False:
			frappe.throw(_("Please Accept Terms and Conditions"))
		if self.get("__islocal"):
			self.validate_documents()
			self.validate_item_code()
		if self.workflow_state == "Approved by HOD":
			self.generate_demands()
		self.set_item_hindi_description()
		if self.partner_details:
			self.partner_details_validation()
		if self.owner == "DBT" : 
			if self.item_fees == 0 and self.total_amount == 0:
				if self.workflow_state == "Approved by HOD":
					self.demand_generated = 0
				self.item_calculation_detail()
				frappe.db.commit()
    

	def after_insert(self):
		update_attachment = update_file_attachments(self)
		'''self.append(
			"application_status",
			{
				"attachment": "",
				"remark": "",
				"user_id": frappe.session.user,
				"submittedcomment_datetime": now(),
				"status": self.workflow_state,
				"updated_date": datetime.datetime.now()
			},
		)
		self.save()'''
		try:
			sms_content=f"प्रिय {self.applicant_name} जी,आपके व्यवसाय मेसर्स {self.firm_name} के व्यापार अनुज्ञप्ति प्रमाण-पत्र (ट्रेड लाइसेंस) हेतु आवेदन संख्या {self.name} को सफलतापूर्वक प्राप्त किया गया है| आपके द्वारा जमा किये गए आवेदन की जांच पूर्ण होने की प्रतीक्षा करें|- नगरीय विकास एवं आवास विभाग, म.प्र. शासन द्वारा सूचनार्थ|",
			sms_template_id="1007483601128462615"
			send_sms_template_trade_license(self.mobile,sms_content,sms_template_id,"Error Send SMS Template for Trade New Application")
		except Exception as e:
			trade_log_error(" Error Trade Application", frappe.get_traceback(),self.ulb)	
		if self.applied_by == "ULB":
			update_document_status_for_ulb(
				doctype=self.doctype,
				doc_name=self.name, 	
				action="Approve",
				attachments=None,
				remarks="Auto Approve from ULB"
			)
		else:
			self.append(
					"application_status",
					{
						"attachment": None,
						"remark": "Applied by Citizen",
						"user_id": frappe.session.user,
						"action_by" : frappe.db.get_value("User",frappe.session.user,"mobile_no") or "",
						"submittedcomment_datetime": now(),
						"status": "Pending",
						"updated_date": datetime.datetime.now()
					},
				)

			self.save()
   
    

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
			self.city,self.firm_pin_code = frappe.db.get_value("ULB Ward Zone Mapping",{'ulb_city_code':self.ulb},['city','pincode'])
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
	def set_ward_zone(self, type=None):
		if type == "firm":
			return frappe.db.get_value(
				"ULB Ward Zone Mapping",
				{"ulb_city_code": self.ulb, "ward": self.firm_ward},
				"zone"
			)
		else:
			return frappe.db.get_value(
				"ULB Ward Zone Mapping",
				{"ulb_city_code": self.applicant_ulb, "ward": self.ward},
				"zone"
			)
		
	@frappe.whitelist()
	def set_details_firm_details_same_as_general_details(self):
		if self.firm_details_same_as_general_details == 1 :
			self.applicant_ulb = self.ulb
			self.houseplotbuilding_no = self.firm_houseplotbuilding_no
			self.street = self.firm_street
			self.pin_code = self.firm_pin_code or self.pin_code
			self.ward = self.firm_ward
			self.zone = self.firm_zone
			self.colony = self.firm_colony or self.colony
		else:
			self.applicant_ulb = None
			self.houseplotbuilding_no = None
			self.street = None
			self.pin_code = None
			self.ward = None
			self.zone = None
			self.colony = None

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
	def set_item_hindi_description(self):
		for child in self.trade_items:
			item_code = child.item_code
			ulb = child.ulb

			trade_item_price = frappe.get_all(
				'Trade Item Price', 
				filters={'item_code': item_code, 'ulb': ulb},
				fields=['description_in_hindi']
			)
			
			if trade_item_price:
				child.description_in_hindi = trade_item_price[0].get('description_in_hindi')
			
		
		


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
				attachment_name=is_image.get('documents')

				if is_image.get('is_img'):
					if document_path:
						file_extension = document_path.split('.')[-1].lower()

						if file_extension not in ['jpg', 'png']:
							frappe.throw(_("""Only JPG or PNG files are allowed for {0} as attachment.""".format(attachment_name)))
							trade_log_error("Only JPG or PNG files are allowed for Photograph documents", frappe.get_traceback(),self.ulb)
					else:
						frappe.throw(_("Please upload a file for Attachment document."))
				else:
					if document_path:
						file_extension = document_path.split('.')[-1].lower()

						if file_extension not in ['pdf', 'svg']:
							frappe.throw(_("""Only PDF or SVG files are allowed for {0} as attachment.""".format(attachment_name)))
							trade_log_error("Only PDF or SVG files are allowed for Photograph documents", frappe.get_traceback(),self.ulb)
					else:
						frappe.throw(_("Please upload a file for Attachment document."))
      
			if self.partner_details:
				for pd in self.partner_details:
					if not pd.partner_name and not pd.document and not pd.partner_photo and not pd.mobile:
						frappe.throw(_("Please filled the Partner Details."))
					elif pd.mobile_verified==0:
						frappe.throw(_("OTP not verified."))
						
			return "Success"
		except Exception as e:
			trade_log_error("failed to validate documents", frappe.get_traceback() ,self.ulb)

	def generate_demands(self):
		total_demand_amount = 0

		try:
			if self.demand_generated:
				return
			total_demand_amount=0
			for demand_data in self.trade_charges:
				demand = frappe.new_doc("Trade Demand")
				demand.ulb = self.ulb
				demand.is_system_generated = 1
				demand.reference_document = self.name
				demand.demand_generation_method = "New Trade License"
				demand.posting_date = datetime.datetime.now()
				demand.assessment_year = get_fiscal_year(nowdate())
				demand.trader_name = self.applicant_name
				demand.demand_type = demand_data.get("demand_type")
				demand.demand_amount = demand_data.get("demand_amount")
				demand.status = "Active"
				demand.remarks = "New Trade license is being processed."
				demand.insert(ignore_permissions=True)
				total_demand_amount += demand_data.get("demand_amount") or 0
			self.db_set("demand_generated", 1)
			self.demand_generated = 1
			try:
				ulb_name=frappe.db.get_value("ULB", self.ulb, "ulb_name") if self.ulb else None
				sms_content=f"प्रिय {self.applicant_name} जी, आपके व्यवसाय मेसर्स {self.firm_name} के व्यापार अनुज्ञप्ति प्रमाण-पत्र (ट्रेड लाइसेंस) हेतु किये गए आवेदन क्रमांक {self.name} की शुल्क राशि रुपए {total_demand_amount} है| कृपया भुगतान करने हेतु {ulb_name} नगरीय निकाय कार्यालय से संपर्क करें अथवा {'enagarpalika.mp.gov.in'} पर क्लिक करें| सफलतापूर्वक भुगतान होने की स्थिति में संदेश पर ध्यान ना देवें| -नगरीय विकास एवं आवास विभाग, म.प्र. शासन द्वारा सूचनार्थ|"
				sms_template_id="1007867100945681416"
				send_sms_template_trade_license(self.mobile,sms_content,sms_template_id,"Error Send SMS Template for Demand Amount")
			except Exception as e:
				trade_log_error(" Error Trade Application", frappe.get_traceback(),self.ulb)				
		except Exception as e:
			trade_log_error(" generate_demands Failed Demand Generation for new Trade Application", frappe.get_traceback(),self.ulb)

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
			elif not row.get("mobile"):
				frappe.throw(_("Please Enter Mobile No. first."))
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
					row.description_in_hindi = rate_details.get("description_in_hindi", "")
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

	@frappe.whitelist()
	def set_trade_connection_value_from_property(self, property_id):
		try:
			property_data = frappe.get_doc("Property", property_id)
			# Filter and prioritize owners
			filtered_owners = sorted(
				[owner for owner in property_data.property_owner_details if owner.get("mobile_no")],
				key=lambda x: x.get("is_main_owner", 0),
				reverse=True
			)
			if not filtered_owners:
				return {"status": "Error", "message": "No valid owner found with a mobile number."}
			
			relation_list = frappe.get_list("Relation", fields=["name"])
			relation_names = [rel["name"] for rel in relation_list]
			relation_ship=""
			owner_data = filtered_owners[0]
			if owner_data.get("relation") in relation_names:
				relation_ship=owner_data.get("relation","S/O")
			# Select the primary owner (or first available)
			# Set values from property and owner details
			fields_to_set = {
				"property_owner_name": owner_data.get("owner_name"),
				"property_owner_mobile": owner_data.get("mobile_no"),
				"property_owner_father": owner_data.get("father_husband_name_in_english"),
				"email": owner_data.get("email_id"),
				"firm_ward": property_data.ward_no,
				"firm_zone": property_data.zone,
				"firm_colony": property_data.colony,
				"firm_houseplotbuilding_no": property_data.house_no,
				"firm_street": property_data.locality,
				"firm_pin_code": property_data.postal_code,
				"samagra_id": owner_data.get("samagarh_id"),
				"aadhar_id": owner_data.get("aadhar"),
				"property_id": property_data.name,
				"data_sync_form":"Property"
			}
			for field, value in fields_to_set.items():
				setattr(self, field, value)

			return {"status": "Success"}

		except Exception as e:
			trade_log_error("set_trade_connection_value_from_property", frappe.get_traceback(), self.ulb)
			return {"status": "Error", "message": str(e)}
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

	@frappe.whitelist()
	def property_owner_mobile_number(self,property_id):
		try:
			property_owner_details = frappe.get_all(
				'Property Owner Details',
				filters={'parent': ['in', property_id], 'idx': ['in', [0, 1]]},
				fields=['parent', 'owner_name', 'mobile_no', 'is_main_owner'],
				order_by='is_main_owner desc'  # Prioritize main owner
			)
			for owner in property_owner_details:
				if owner.get("mobile_no"):  # Return the first valid mobile number found
					return owner["mobile_no"]
			return None
		except Exception as e:
			trade_log_error("property_owner_mobile_number", frappe.get_traceback())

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


@frappe.whitelist()
def get_item_codes(ulb, trade_type, application_date):
    if isinstance(application_date, str):
        application_date = frappe.utils.getdate(application_date)
    
    item_codes = frappe.get_all(
        'Trade Item Price', 
        fields=['item_code'],
        filters={
            'ulb': ulb,  
            'trade_type': trade_type,  
            'valid_from': ['<=', application_date],  
            'valid_to': ['>=', application_date]  
        }
    )
    
    return item_codes

@frappe.whitelist()
def get_item_selected_details(item_code):
    
    item_codes = frappe.get_all(
        'Trade Item Price', 
        fields=['item_code','item_name','description_in_hindi','rate','service_charge'],
        filters={
            'item_code': item_code
        }
    )
    
    return item_codes
