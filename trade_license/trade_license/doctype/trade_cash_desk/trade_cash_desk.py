# Copyright (c) 2025, Pratik Mane and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from trade_license.utils.common import (
    trade_log_error, get_logo, fetch_address_details,certificate_exists, update_trade_details,
	download_collection_receipt, get_trade_values, create_demand_settlement_record,next_assessment_year)
from trade_license.controllers.trade_certificate_generator import generate_certificate_pdf
from frappe.utils import getdate, nowdate,get_fullname, money_in_words
from frappe import _
from datetime import datetime, timedelta, date
from frappe.utils.pdf import get_pdf
from enp_integration.modules.payment import create_payment_request
from erpnext.accounts.utils import get_fiscal_year
from frappe.utils import format_date
from trade_license.utils.cashdesk_calculation import demand_details_trade_id
from frappe.model.mapper import get_mapped_doc

class TradeCashDesk(Document):
	def validate(self):
		# self.confirm_collection()
		self.validate_payment()
		self.validate_advance_amount()

	def validate_advance_amount(self):
		if self.advance_amount:
			try:
				float(self.advance_amount)
			except ValueError:
				frappe.throw(_("Only numeric values are allowed in Currency field"))
	def validate_payment(self):

		if self.is_new() and self.mode_of_collection == "ULB":
			if self.application_no:
				ref_doc = "Trade License Application"
				ref_name = self.application_no
			else:
				ref_doc = "Trade License Master"
				ref_name = self.consumer_number
			if self.payment_mode == "NetBanking":
				self.validate_upi_payment(ref_doc,ref_name)
			
			# if self.payment_mode == "POS":
			# 	self.validate_pos_payment(ref_doc,ref_name)
		
	def validate_upi_payment(self,ref_doc,ref_name):
		payment_request = create_payment_request(self.consumer_name, self.epay_mobile_number,
			self.total_payable, self.email_id, ref_doc, ref_name, self.doctype, self.name, self.ulb, self.consumer_address
		,enp_payment_gateway=self.enp_payment_gateway)
		if payment_request.get('status') == "Failed":
			self.set('payment_mode', "")
			frappe.throw(payment_request.get('message'))
	def validate_pos_payment(self,ref_doc,ref_name):
		payment_request = create_payment_request(self.consumer_name, self.epay_mobile_number,
				self.total_payable, self.email_id, ref_doc, ref_name, self.doctype, self.name, self.ulb, self.consumer_address,payment_type="POS",method=self.pos_collection_type
			)
		if payment_request.get('status') == "Failed":
			self.set('payment_mode', "")
			frappe.throw(payment_request.get('message'))

	@frappe.whitelist()
	def set_rate_details(self):
		try:
			if self.application_no:
				trade_items = frappe.get_doc("Trade License Application",self.application_no)
				valid_ulb = frappe.db.exists("Trade ULB Rate Template",trade_items.ulb)
				if valid_ulb:
					result={
						"firm_size_in_sq_feet":trade_items.firm_size_in_sq_feet,
						"trade_firm_type":trade_items.trade_firm_type,
						"form_fees":trade_items.form_fees,
						"total_amount":trade_items.total_amount,
						"firm_type_wise_rate":trade_items.firm_type_wise_rate,
					}
					return{"status": "success", "result": result}
				else:
					return{"status": "faild", "result": {}}
			if self.consumer_number:
				reg_doc = frappe.get_doc("Trade License Master",self.consumer_number)
				valid_ulb = frappe.db.exists("Trade ULB Rate Template",reg_doc.ulb)
				if valid_ulb:
					result={
						"firm_size_in_sq_feet":reg_doc.firm_size_in_sq_feet,
						"trade_firm_type":reg_doc.trade_firm_type,
						"form_fees":reg_doc.form_fees,
						"total_amount":reg_doc.total_amount,
						"firm_type_wise_rate":reg_doc.firm_type_wise_rate,
					}
					return{"status": "success", "result": result}
				else:
					return{"status": "faild", "result": {}}
		except Exception as e:
			frappe.db.rollback()
			id = self.consumer_number if self.consumer_number else self.application_no
			trade_log_error("Trade Cash Desk set_rate_details function Error", frappe.get_traceback(),trade_id=id,ulb=self.ulb)

	@frappe.whitelist()
	def set_cash_desk_details(self):
		try:
			if self.application_no:
				trade_items = frappe.db.get_value("Trade License Application",
					filters={
						"name":self.application_no,
						"paid": 0,
						"workflow_state":"Approved by HOD"
					},
					fieldname=[
						"ulb","applicant_name","mobile","email","firm_name",
						"firm_type","other_firm_type","firm_ward","firm_zone","firm_ward_name",
						"firm_colony", "firm_houseplotbuilding_no", "firm_street","city","firm_pin_code"
					],
					as_dict=True
				)
				self.ulb = trade_items.ulb
				self.consumer_name = trade_items.applicant_name
				self.mobile_number = trade_items.mobile
				self.email_id = trade_items.email
				self.firm_name = trade_items.firm_name
				self.firm_type = trade_items.firm_type
				self.other_firm_type = trade_items.other_firm_type
				self.consumer_address = fetch_address_details(trade_items)
				self.get_demands()
				self.calculate_total_amount()
			if self.consumer_number:
				reg_doc = frappe.db.get_value("Trade License Master",
					filters= {
						"name":self.consumer_number
					},
					fieldname= [
						"ulb", "owner_name", "mobile", "email", "firm_name", "firm_type", "other_firm_type",
						"ward_name", "zone_name", "colony", "houseplotbuilding_no", "street","city","pincode"
					],
					as_dict=True
				)
				create_demand_settlement_record(self.consumer_number, reg_doc.ulb)
				self.ulb = reg_doc.ulb
				self.consumer_name = reg_doc.owner_name
				self.mobile_number = reg_doc.mobile
				self.email_id = reg_doc.email
				self.firm_name = reg_doc.firm_name
				self.firm_type = reg_doc.firm_type
				self.other_firm_type = reg_doc.other_firm_type
				self.consumer_address = fetch_address_details(reg_doc)
				self.get_demands()
				self.calculate_total_amount()

			result = self.is_katta_enable()
			return result
		except Exception as e:
			id = self.consumer_number if self.consumer_number else self.application_no
			trade_log_error("Failed to fetch application details CashDesk", frappe.get_traceback(),trade_id=id,ulb=self.ulb)


	@frappe.whitelist()
	def is_katta_enable(self):
		if self.ulb:
			if frappe.db.exists("ULB wise Trade License Configuration", self.ulb):
				katta_enable = frappe.get_doc("ULB wise Trade License Configuration", self.ulb)

				if katta_enable.get("katta_enable") == 1:
					return True
				else:
					return False

	@frappe.whitelist()
	def get_demands(self):
		if self.application_no:
			demand_list = frappe.get_all("Trade Demand",{"reference_document":self.application_no,"status":"Active","cleared":0,"deleted":0},
								 ["demand_type","demand_amount","assessment_year"],order_by="idx asc")
			self.assessment_year = get_fiscal_year(nowdate())[0]
			self.current_year_amount = 0
			arrear_demands = []
			for demand in demand_list:
				if demand.assessment_year >= get_fiscal_year(nowdate())[0]:
					self.append("cashdesk_demands", {
								"demand_type": demand.demand_type,
								"demand": frappe.db.get_value("Trade Demand Type", {"demand_type": demand.demand_type, "active": 1}, "description"),
								"demand_amount": demand.demand_amount
							})
					self.current_year_amount += demand.demand_amount
				else:
					arrear_demands.append({
						"demand_type": demand.demand_type,
						"demand_name": frappe.db.get_value("Trade Demand Type", {"demand_type": demand.demand_type, "active": 1}, "description"),
						"assessment_year": demand.assessment_year,
						"demand_amount": demand.demand_amount
					})
			
			arrear_demands.sort(key=lambda x: x["assessment_year"])

			self.arrear_amount = 0
			# Append sorted arrears
			for arrear in arrear_demands:
				self.append("arrear_details", arrear)
				self.arrear_amount += arrear["demand_amount"]
    

		if self.consumer_number:
			ref_doc = [self.consumer_number]
			application_no = frappe.db.get_value("Trade License Master",self.consumer_number,"application_no")
			if application_no:
				ref_doc.append(application_no)
			demand_list = frappe.get_all(
				"Trade Demand",
				filters={
					"status": "Active",
					"cleared":0,
					"deleted":0
				},
				or_filters=[
					["reference_document", "in", ref_doc],
					["trade_license", "=", self.consumer_number]
				],
				fields=["demand_type", "demand_amount", "assessment_year"],
				order_by="idx asc"
			)
			
			self.assessment_year = get_fiscal_year(nowdate())[0]
			self.current_year_amount = 0
			# arrear_amount = get_arrear_amount(self.consumer_number,self.ulb)
			arrear_demands = []

			for demand in demand_list:
				if demand.assessment_year >= get_fiscal_year(nowdate())[0]:
					self.append("cashdesk_demands", {
						"demand_type": demand.demand_type,
						"demand": frappe.db.get_value("Trade Demand Type", {"demand_type": demand.demand_type, "active": 1}, "description"),
						"demand_amount": demand.demand_amount
					})
					self.current_year_amount += demand.demand_amount
				else:
					arrear_demands.append({
						"demand_type": demand.demand_type,
						"demand_name": frappe.db.get_value("Trade Demand Type", {"demand_type": demand.demand_type, "active": 1}, "description"),
						"assessment_year": demand.assessment_year,
						"demand_amount": demand.demand_amount
					})

			# Sort arrears by assessment_year ascending
			arrear_demands.sort(key=lambda x: x["assessment_year"])

			self.arrear_amount = 0
			# Append sorted arrears
			for arrear in arrear_demands:
				self.append("arrear_details", arrear)
				self.arrear_amount += arrear["demand_amount"]
    
	


	@frappe.whitelist()
	def calculate_total_amount(self):
		total_amount = 0
		for i in self.cashdesk_demands:
			total_amount += i.demand_amount
		self.total_payable = round(max(0, self.current_year_amount + self.advance_amount + self.arrear_amount))
		


	@frappe.whitelist()
	def set_total_payable(self):
		self.calculate_total_amount()


	@frappe.whitelist()
	def is_katta_details_correct(self):
		katta_enable = frappe.get_doc("Trade Katta Details", {'katta_book_number':self.katta_book_no, 'parent':self.ulb})

		if katta_enable.get("katta_enable") == 1:
			collection_data = frappe.get_all(
				"Trade Collection",
				filters={
					"ulb": self.ulb,
					"is_katta_payment": 1,
					"deleted": 0,
					"katta_book_no": self.katta_book_no
				},
				pluck="katta_receipt_no"
			)
			if int(self.katta_receipt_no) not in collection_data:
				if int(katta_enable.page_number_from) <= int(self.katta_receipt_no) <= int(katta_enable.page_number_to):

					if self.payment_mode == katta_enable.payment_mode:
						return True
					elif not self.payment_mode:
						frappe.throw(_(
							f"Please Select payment mode."
						))
					elif self.katta_collection_user != katta_enable.user:
						frappe.throw(_(
							f"The Katta Book Number '{self.katta_book_no}' is not assigned to your user ID."
						))
					else:
						frappe.throw(_(
							f"This Katta Book Number {self.katta_book_no} is only registered for '{katta_enable.payment_mode}' payment mode."
						))
				else:
					frappe.throw(_(
						f"The Katta Receipt Number {self.katta_receipt_no} is not available in the Katta Book {self.katta_book_no}."
					))
			else:
				frappe.throw(_(
					f"The Katta Receipt Number {self.katta_receipt_no} has already been used from the Katta Book {self.katta_book_no}. Please try a different one."
				))
		else:
			frappe.throw(_(
				f"The Katta Book Number '{self.katta_book_no}' is currently not enabled."
			))

		return False
	
	@frappe.whitelist()
	def confirm_collection(self):
		self.payment_status = "Completed"
		is_first_collection = 0

		try:
			if self.application_no:
				is_first_collection = 1
				demands = self.get_demand_details()
				demand_type, demand_ids = self.set_demand_generation_method(demands)

				collection = self.create_trade_collection(
					demands, demand_type, demand_ids, is_first_collection
				)
				if not collection:
					frappe.throw(_("Failed to create Trade Collection"))

				license = self.generate_license()
				if not license:
					frappe.throw(_("Failed to generate Trade License"))

				self.update_trade_application()

				if collection.get("collection_status") == "Completed":
					# generate_certificate_pdf(license, collection.name, "en")
					generate_certificate_pdf(
						license, collection.name, "en",
						assessment_year=self.assessment_year
					)

				self.update_trade_demands(demand_ids, collection, license)

				# Cheque payment — pending state
				if collection.collection_status == "Pending":
					return True

				return True

			elif self.consumer_number:
				is_first_collection = self.check_first_collection()
				demands = self.get_demand_details()
				demand_type, demand_ids = self.set_demand_generation_method(demands)

				collection = self.create_trade_collection(
					demands, demand_type, demand_ids, is_first_collection
				)
				if not collection:
					frappe.throw(_("Failed to create Trade Collection"))

				# FIX: Get license BEFORE using it in update_trade_demands
				license = self.update_license()
				if not license:
					frappe.throw(_("Failed to update Trade License"))

				self.update_trade_demands(demand_ids, collection, license)

				# Cheque payment — pending state, skip certificate generation
				if collection.collection_status == "Pending":
					return True

				if collection.get("collection_status") == "Completed":
					# Generate current year certificate if not already exists
					certificate = certificate_exists(
						self.consumer_number,
						assessment_year=self.assessment_year
					)
					if not certificate:
						generate_certificate_pdf(license, collection.name, "en")

					# Check if next year demand is also paid → generate that certificate too
					next_year_paid = self.check_next_year_demand(self.consumer_number)
					if next_year_paid:
						# self._generate_next_year_certificate(license,collection)
						try:
							self._generate_next_year_certificate(license, collection)
						except Exception:
							trade_log_error(
								"Next Year Certificate Generation Failed",
								frappe.get_traceback(),
								trade_id=self.consumer_number,
								ulb=self.ulb
							)
				return True

		except Exception as e:
			self.payment_status = "Failed"
			id = self.consumer_number if self.consumer_number else self.application_no
			trade_log_error(
				"Trade CashDesk : confirm_collection",
				frappe.get_traceback(),
				trade_id=id,
				ulb=self.ulb
			)
			raise

	def _generate_next_year_certificate(self, license,current_collection):
		"""Generate certificate for next assessment year if not already exists."""
		next_year = next_assessment_year()

		# Skip if certificate already exists for next year
		if certificate_exists(self.consumer_number, assessment_year=next_year):
			return

		next_year_demand = frappe.db.get_value(
            "Trade Demand",
            {
                "trade_license": str(self.consumer_number),
                "assessment_year": next_year,
                "cleared": 1
            },
            ["receipt_number", "name"],
            as_dict=True
        )

		if not next_year_demand:
			return

		# Use the receipt from demand if available, else current collection
		receipt_no = next_year_demand.get("receipt_number") or current_collection.name
		# Step 2: Check if Trade Certificate child record exists for next year
		cert_child = frappe.db.get_value(
			"Trade Certificate",
			{
				"parent": license.name,
				"certificate_year": next_year,
				"certificate_status": "Active"
			},
			["name", "receipt_no"],
			as_dict=True
		)

		if not cert_child:
			self._create_next_year_certificate_record(
				license, next_year, receipt_no
			)
			license.reload()
		elif not cert_child.receipt_no:
			# Certificate exists but receipt is blank — update it
			frappe.db.set_value(
				"Trade Certificate",
				cert_child.name,
				"receipt_no",
				receipt_no
			)
			license.reload()

		# Step 3: Generate the PDF
		generate_certificate_pdf(
			license,
			receipt_no,
			"en",
			assessment_year=next_year
		)

		frappe.logger().info(
			f"Next year certificate generated: {self.consumer_number}, "
			f"year: {next_year}, receipt: {receipt_no}"
		)

	# @frappe.whitelist()
	# def confirm_collection(self):
	# 	self.payment_status = "Completed"
	# 	is_first_collection = 0
		
	# 	try:
	# 		# frappe.db.savepoint("confirm_collection")
	# 		if(self.application_no):
	# 			is_first_collection = 1
	# 			demands = self.get_demand_details()
	# 			demand_type, demand_ids = self.set_demand_generation_method(demands)
	# 			collection = self.create_trade_collection(demands, demand_type, demand_ids, is_first_collection)
	# 			if not collection:
	# 				frappe.throw(_("Failed to create Trade Collection"))
	# 			license = self.generate_license()
	# 			if not license:
	# 				frappe.throw(_("Failed to generate Trade License"))
	# 			self.update_trade_application()
	# 			if collection.get("collection_status") == "Completed":
	# 				response = generate_certificate_pdf(license,collection.name,"en")
	# 			self.update_trade_demands(demand_ids, collection, license)
	# 			if collection.collection_status == "Pending":
	# 				return True
	# 			return True

	# 		elif(self.consumer_number):
	# 			is_first_collection = self.check_first_collection()
	# 			demands = self.get_demand_details()
	# 			demand_type, demand_ids = self.set_demand_generation_method(demands)
	# 			collection = self.create_trade_collection(demands, demand_type, demand_ids, is_first_collection)
	# 			if not collection:
	# 				frappe.throw(_("Failed to create Trade Collection"))
	# 			certificate = certificate_exists(self.consumer_number,assessment_year=self.assessment_year)
	# 			self.update_trade_demands(demand_ids, collection, license)
	# 			certificate_next_year = self.check_next_year_demand(self.consumer_number)
	# 			if certificate:
	# 				return True
	# 			license = self.update_license()
	# 			if not license:
	# 				frappe.throw(_("Failed to update Trade License"))
	# 			if collection.get("collection_status") == "Completed":
	# 				response = generate_certificate_pdf(license,collection.name,"en")
				
				
	# 			if collection.collection_status == "Pending":
	# 				return True
	# 			return True

	# 	except Exception as e:
	# 		self.payment_status = "Failed"
	# 		# frappe.db.rollback(save_point="confirm_collection")
	# 		id = self.consumer_number if self.consumer_number else self.application_no
	# 		trade_log_error("Trade CashDesk : confirm_collection", frappe.get_traceback(), trade_id=id, ulb=self.ulb)
	# 		raise

	def _create_next_year_certificate_record(self, license, next_year, receipt_no):
		"""Create Trade Certificate child record for next year."""
		fy = frappe.db.get_value(
			"Fiscal Year",
			{"name": next_year},
			["year_start_date", "year_end_date"],
			as_dict=True
		)

		if not fy:
			frappe.logger().warning(
				f"Fiscal Year {next_year} not found. "
				f"Cannot create certificate for {license.name}"
			)
			return

		# Generate dispatch number (adjust based on your dispatch logic)
		dispatch_no = self._generate_dispatch_no()

		license.append("license_certificate", {
			"certificate_year": next_year,
			"certificate_status": "Active",
			"receipt_no": receipt_no,
			"dispatch_no": dispatch_no,
			"issue_date": frappe.utils.nowdate(),
			"end_date": fy.year_end_date
		})
		license.save(ignore_permissions=True)
		frappe.db.commit()

	def check_next_year_demand(self, consumer_number):
		"""Check if next year's demand exists and is fully paid."""
		
		next_year = next_assessment_year()

		demand = frappe.db.exists("Trade Demand", {
			"trade_license": str(consumer_number),
			"assessment_year": next_year
		})
		if not demand:
			return False
		
		paid_demand = frappe.db.exists("Trade Demand", {
			"trade_license": str(consumer_number),
			"assessment_year": next_year,
			"cleared": 1
		})
		if not paid_demand:
			return False
		
		return True
	# Step 1: Fetch active demands
	def get_demand_details(self):
		if self.application_no:
			demands = frappe.get_all(
					"Trade Demand",
					filters={"reference_document": self.application_no, "status": "Active","cleared":0,"deleted":0},
					fields=["name", "demand_amount", "demand_generation_method","demand_type","demand_amount","ward","zone"]
				)
		if self.consumer_number:
			ref_doc = [self.consumer_number]
			application_no = frappe.db.get_value("Trade License Master",self.consumer_number,"application_no")
			if application_no:
				ref_doc.append(application_no)
			demands = frappe.get_all(
				"Trade Demand",
				filters={
					"status": "Active",
					"cleared":0,
					"deleted":0
				},
				or_filters=[
					["reference_document", "in", ref_doc],
					["trade_license", "=", self.consumer_number]
				],
				fields=["name","demand_type", "demand_amount", "assessment_year","ward","zone","demand_generation_method"],
				order_by="idx asc"
			)
		return demands
	# Step 2: Set demand generation method and demand ids
	def set_demand_generation_method(self,demands):
		demand_type = None
		demand_ids = []
		demand_type = "Auto Generated"
		for demand in demands:
			if demand.demand_generation_method == "New Trade License":
				demand_type = "New Trade License"
			demand_ids.append(demand.name)
		return demand_type, demand_ids
	
	# Step 3: Create Trade Collection
	def create_trade_collection(self,demands, demand_type, demand_ids, is_first_collection):
		demand_amounts = {
				"F": 0,  	# Item Fees
				"G": 0,  	# Service Charge
				"FF": 0, 	# Form Fees
				"P": 0,   	#Penalty Arrear
				"AR":0,		#Arrear
				"PV":0,		#penalty 
				"UC":0,		#User Charges	
				"IF":0		#Infrastructure Fees	
			}

		total_amount = 0 
		for demand in self.cashdesk_demands:
			if (demand.demand_type in demand_amounts):
				demand_amounts[demand.demand_type] += demand.demand_amount
		item_fees = demand_amounts["F"]
		service_charge = demand_amounts["G"]
		penalty =  demand_amounts["P"] + demand_amounts["PV"] 
		form_fees = demand_amounts.get("FF", 0)
		infrastructure_fees=demand_amounts.get("IF", 0)
		try:
			existing_collection = frappe.db.exists("Trade Collection", {"cashdesk_id": self.name,"deleted":0})
			if existing_collection:
				frappe.throw(_(f"A Trade Collection already exists for Cashdesk ID: {self.name}"))

			collection = frappe.new_doc("Trade Collection")
			collection.ulb = self.ulb
			collection.is_first_collection=is_first_collection
			collection.assessment_year = self.assessment_year
			collection.registration_no = self.consumer_number
			collection.firm_name = self.firm_name
			collection.firm_owner = self.consumer_name
			collection.cashdesk_id = self.name
			collection.item_fees = item_fees
			collection.service_charge = service_charge
			collection.form_fees = form_fees
			collection.infrastructure_fees = infrastructure_fees
			collection.penalty = penalty
			collection.grand_total = self.current_year_amount
			collection.arrear_details = self.arrear_details
			collection.arrear_amount = self.arrear_amount
			collection.advance_amount = self.advance_amount
			collection.total_paid = self.current_year_amount  + (self.advance_amount if self.advance_amount else 0) + (self.arrear_amount if self.arrear_amount else 0)
			collection.payment_mode = self.payment_mode
			collection.remark = self.remark
			collection.collection_status = self.payment_status
			collection.mode_of_collection = self.mode_of_collection
			collection.posting_date = datetime.today()
			collection.credit_or_collection_record = "Collection"
			collection.ward = demands[0].ward if demands else ""
			collection.zone = demands[0].zone if demands else ""
			if self.mode_of_collection == "ULB":
				collection.cashier_id = get_fullname(frappe.session.user)

			if self.payment_mode == "Cheque":
				collection.cheque_no = self.cheque_number
				collection.cheque_date = self.cheque_issue_date
				collection.cheque_issued_bank = self.bank_name
				collection.account_holder_name = self.account_holder_name
				collection.collection_status = "Pending"
			elif self.payment_mode == "POS":
				collection.pos_bank_name = self.bank_name
				collection.pos_reference_no = self.pos_reference_number
				collection.transaction_date = self.transaction_date
				collection.last_4_digits_of_card = self.last_4_digits_of_card
			elif self.payment_mode == "NetBanking":
				collection.upi_transaction_no = self.epay_transaction_number
				collection.transaction_date = self.epay_bank_date
				collection.upi_bank = self.epay_bank_name
				collection.organisation_name = self.organisation_name
			elif self.payment_mode == "NEFT":
				collection.neft_payment_details = self.neft_payment_details
				collection.neft_ref_number = self.neft_ref_number
				collection.neft_account_holder_name = self.neft_account_holder_name
				collection.neft_bank_name = self.neft_bank_name
				collection.collection_status = "Pending"
			elif self.payment_mode == "RTGS":
				collection.rtgs_payment_details = self.rtgs_payment_details
				collection.rtgs_ref_number = self.rtgs_ref_number
				collection.rtgs_account_holder_name = self.rtgs_account_holder_name
				collection.rtgs_bank_name = self.rtgs_bank_name
				collection.collection_status = "Pending"
			elif self.payment_mode == "DD":
				collection.dd_number = self.dd_number
				collection.dd_date = self.dd_date
				collection.dd_bank = self.dd_bank
				collection.dd_branch = self.dd_branch
				collection.dd_applicant_name = self.dd_applicant_name
				collection.dd_payee_name = self.dd_payee_name
				collection.collection_status = "Pending"
			if self.katta_posting == 1:
				collection.katta_collection_user = self.katta_collection_user
				collection.katta_book_no = self.katta_book_no
				collection.katta_receipt_no = self.katta_receipt_no
				collection.katta_receipt_date = self.katta_receipt_date
				collection.is_katta_payment = True

			collection.flags.ignore_permissions = True
			collection.insert()
			return collection
		except Exception as e:
			id = self.consumer_number if self.consumer_number else self.application_no
			trade_log_error("Trade Cashdesk : create_trade_collection", frappe.get_traceback(),trade_id=id, ulb=self.ulb)
			raise
	# Step 4: Update Trade Demands
	def update_trade_demands(self, demand_ids, collection, license):
		try:
			for demand_id in demand_ids:
				# if collection.collection_status == "Completed":
				demand_details = {
					"cleared": 1,
					"cleared_date": nowdate(),
					"receipt_number": collection.name
				}
				if license:
					demand_details["trade_license"] = license.name
				frappe.db.set_value("Trade Demand", demand_id, demand_details)
		except Exception as e:
			id = self.consumer_number if self.consumer_number else self.application_no
			trade_log_error("Trade Cashdesk : update_trade_demands", frappe.get_traceback(),trade_id=id,ulb=self.ulb)
	
	def check_first_collection(self):
		existing_collection = frappe.get_all(
			"Trade Collection",
			filters={
				"registration_no": self.consumer_number,
				# "is_first_collection": 1,
				"deleted": 0
			}
		)
		if existing_collection:
			return False
		else:
			return True
		
	def update_trade_application(self):
		try:
			frappe.db.set_value("Trade License Application", self.application_no, {
				"paid": 1,
				"paid_date": nowdate()
			})
		except Exception as e:
			trade_log_error("Failed to update Trade License Application", frappe.get_traceback())	

	def update_license(self):
		try:
			existing_license = frappe.get_doc("Trade License Master", self.consumer_number)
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
			
		except Exception as e:
			trade_log_error("Failed to update Trade License from CashDesk", frappe.get_traceback())	

	def generate_license(self):
		try:
			existing_license = frappe.get_all(
				"Trade License Master", {"application_no": self.application_no}
			)
			if existing_license:
				trade_log_error("Failed to generate Trade License from CashDesk", ulb=self.ulb)	
				raise Exception("Trade License already exists for this application number.")
			try:
				application_data = frappe.get_doc("Trade License Application",self.application_no)
				license_doc = frappe.new_doc("Trade License Master")
				license_doc.ulb = application_data.get('ulb')
				license_doc.application_no = self.application_no
				license_doc.application_date = application_data.get("date_of_application")
				license_doc.status = "Active"
				license_doc.owner_name = self.consumer_name
				license_doc.owner_relationship = application_data.get('applicant_relationship')
				license_doc.father_name = application_data.get('father_name')
				license_doc.firm_name = application_data.get('firm_name')
				license_doc.firm_type = application_data.get('firm_type')
				license_doc.other_firm_type = application_data.get('other_firm_type')
				license_doc.ward = application_data.get('firm_ward')
				license_doc.zone = application_data.get('firm_zone')
				license_doc.pincode = application_data.get('firm_pin_code')
				license_doc.applicant_ward = application_data.get('ward')
				license_doc.applicant_zone = application_data.get('zone')
				license_doc.applicant_pincode = application_data.get('pin_code')
				license_doc.city = application_data.get('city')
				license_doc.property_id = application_data.get('property_id')
				license_doc.samagra_id = application_data.get('samagra_id')
				license_doc.ghumasta_id = application_data.get('ghumasta_id')
				license_doc.mobile = self.mobile_number
				license_doc.email = self.email_id
				license_doc.street = application_data.get('firm_street')
				license_doc.applicant_street = application_data.get('street')
				license_doc.trade_type = application_data.get('trade_type')
				license_doc.houseplotbuilding_no = application_data.get('firm_houseplotbuilding_no')
				license_doc.applicant_houseplotbuilding_no = application_data.get('houseplotbuilding_no')
				license_doc.applicant_colony = application_data.get("colony")
				license_doc.colony = application_data.get("firm_colony")
				license_doc.joint_partner = application_data.get('joint_partner_name_if_any')
				license_doc.ownership_type = application_data.get('ownership_type')

				valid_ulb = frappe.db.exists("Trade ULB Rate Template",self.ulb)
				if valid_ulb:
					license_doc.firm_size_in_sq_feet = application_data.get("firm_size_in_sq_feet")
					license_doc.trade_firm_type = application_data.get("trade_firm_type")
					license_doc.form_fees = application_data.get("form_fees")
					license_doc.total_amount = application_data.get("total_amount")
					license_doc.firm_type_wise_rate = application_data.get("firm_type_wise_rate")
				
				else:
					for row in application_data.trade_items:
						license_doc.append("license_item_details", {
							"item_code": row.get('item_code'),
							"quantity": row.get('quantity'),
							"rate": row.get('rate'),
							"ulb": application_data.get('ulb'),
							"description" : row.get('description'),
							"total_amount": row.get('total_amount'),
						})

				for partner_detail in application_data.get("partner_details", []):
					license_doc.append("partner_details", {
						"partner_name": partner_detail.get('partner_name'),
						"document": partner_detail.get('document'),
						"partner_photo":partner_detail.get('partner_photo'),
						"mobile":partner_detail.get('mobile'),
						"mobile_verified":partner_detail.get('mobile')
					})
				owner_image_url = [document.attachment for document in application_data.upload_documents if document.gov_id =="Owner Photograph" ]
				license_doc.owner_profile_picture = owner_image_url[0] if len(owner_image_url)>0 else ''
				license_doc.upload_documents = application_data.get('upload_documents')
				
				license_doc.flags.ignore_permissions = True
				license_doc.insert()
			except Exception as e:
				trade_log_error("Failed to generate Trade License from Application", frappe.get_traceback(),trade_id=self.application_no,ulb=self.ulb)
				return False
			license_data = self.get_license_details(license_doc)

			if (license_data.get('dispatch_no')):
				license_doc.append('license_certificate',license_data)
				license_doc.save(ignore_permissions=True)
				self.db_set("consumer_number", license_doc.name)
				frappe.db.set_value(
					"Trade Collection",
					{"cashdesk_id": self.name, "assessment_year": self.assessment_year},
					"registration_no",
					license_doc.name
				)
				# frappe.db.commit()
				return license_doc
			else:
				trade_log_error("generate_license dispatch number not found", frappe.get_traceback(),trade_id=self.application_no)
				return False
		except Exception as e:
			trade_log_error("generate_license", frappe.get_traceback(),trade_id=self.application_no)	

	def _generate_dispatch_no(self):
		from frappe.utils import nowdate, getdate
		date = getdate(self.creation)
		year = date.year
		month = date.month

		latest_dispatch = frappe.get_all(
			"Trade Certificate",
			filters={
				"dispatch_no": ["like", f"{self.ulb}-{month}-{year}-%"]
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
		dispatch_no = f"{self.ulb}-{month}-{year}-{formatted_seq}"

		while frappe.db.exists("Trade Certificate", {"dispatch_no": dispatch_no}):
			new_sequence += 1
			formatted_seq = f"{new_sequence:08d}"
			dispatch_no = f"{self.ulb}-{month}-{year}-{formatted_seq}"
		return dispatch_no
		
	def get_license_details(self,license_doc):
		try:
			from frappe.utils import nowdate, getdate
			date = getdate(self.creation)
			year = date.year
			month = date.month

			result = {}
   
			receipt = frappe.db.get_value(
				"Trade Collection",
				filters={
					"assessment_year": self.assessment_year,
					"ulb": self.ulb,
					"registration_no": self.consumer_number
				},
				fieldname="name"
			)
			receipt_no = receipt

			# Step 1: Check if certificate already exists
			# if :
			existing_cert = certificate_exists(registration_no=self.consumer_number, assessment_year=self.assessment_year)
			if existing_cert:
				cert = existing_cert

				result['name'] = cert["name"]
				result['dispatch_no'] = cert["dispatch_no"]
				result['certificate_year'] = self.assessment_year
				result['issue_date'] = self.creation
				result['certificate_status'] = "Active"
				result['receipt_no'] = receipt_no
				result['ulb'] = license_doc.ulb
				result['end_date'] = get_fiscal_year(nowdate(), verbose=1)[2]
				result['is_nonveg'] = cert.get("is_nonveg", 0)

				return result

			# Step 2: Generate new certificate data
			
			result['dispatch_no'] = self._generate_dispatch_no()
			result['certificate_year'] = self.assessment_year
			result['issue_date'] = self.creation
			result['certificate_status'] = "Active"
			result['receipt_no'] = receipt_no
			result['ulb'] = license_doc.ulb
			result['end_date'] = get_fiscal_year(nowdate(), verbose=1)[2]
			result['is_nonveg'] = self.get_is_nonveg_license(license_doc)

			return result
		except Exception as e:
			trade_log_error("Failed to add license data for license certificate", frappe.get_traceback(),trade_id=self.consumer_number)	


	def get_is_nonveg_license(self,license_doc):
		is_nonveg = frappe.db.get_value("Trade Type",license_doc.trade_type,"is_nonveg") or 0
		return is_nonveg
	
	@frappe.whitelist()
	def update_mobile_number(self, mobile_number):
		try:
			self.set("mobile_number", mobile_number)
			update_trade_details(trade_id=self.consumer_number,mobile_number=mobile_number)
		except Exception as e:
			frappe.throw(_("Failed to update mobile number: {0}").format(str(e)))


	

@frappe.whitelist()
def get_trade_items(application_no=None,consumer_number=None):
	if application_no:
		application_doc = frappe.get_doc("Trade License Application",application_no)
		trade_items = application_doc.get("trade_items")
	if consumer_number:
		registration_doc = frappe.get_doc("Trade License Master",consumer_number)
		trade_items = registration_doc.get("license_item_details")
	return trade_items


@frappe.whitelist()
def generate_ledger_pdf(**kwargs):
	"""Generate and download a ledger PDF for the selected trade license based on registration number."""
	try:
		registration_no = kwargs.get("registration_no")
		language = kwargs.get("language")
		data = kwargs.get("data")
		katta_receipt_date = format_date(kwargs.get("katta_receipt_date"),"dd-mm-yyyy")
		if not registration_no:
			frappe.throw(_("No registration number provided to generate the PDF."))

		data = frappe.parse_json(data)
		if not data:
			frappe.throw(_("No data received from frontend."))
		item_table = frappe.get_all( 'Trade License Master',{"name": registration_no},"*")
		if not item_table:
			frappe.throw(_("No Trade License found for the registration number {0}.").format(registration_no))

		frappe.local.lang = language.lower() if language and language.lower() in ["en", "hi"] else "en"
		ledger_data = demand_details_trade_id(registration_no)
		trade_items = frappe.get_all(
			"Trade Item",
			filters={"parent": ["in", registration_no], "item_code": ["!=", ""]},
			fields=["parent", "item_code", "description"]
		)

		seen = set()
		item_map = []
		for item in trade_items:
			key = (item["parent"], item["item_code"])
			if item["item_code"] and key not in seen:
				seen.add(key)
				code_desc = f"{item['item_code']}-{item.get('description') or ''}"
				item_map.append(code_desc)

		result = ", ".join(item_map)
		item_table = item_table[0]
		registration_date = format_date(item_table.creation,"dd-mm-yyyy")
		application_date = format_date(item_table.application_date,"dd-mm-yyyy")
		ulb_code =item_table.ulb
		ulb_name = frappe.db.get_value("ULB", {"name": ulb_code}, "ulb_name") or ulb_code
		data['ulb_name'] =  ulb_code+" - "+ulb_name    
		ward_value = frappe.db.get_value("Ward", {"name": item_table.ward}, "ward_name") or item_table.ward
		zone_value = frappe.db.get_value("Zone", {"name": item_table.zone}, "zone_name") or item_table.zone
		data["registration_no"] = registration_no
		data['ward'] = ward_value
		data['zone'] = zone_value
		if katta_receipt_date:
			data['creation'] = katta_receipt_date
		else:
			data['creation'] = datetime.today().strftime('%d-%m-%Y')
		data['old_registration_no'] = item_table.old_registration_no
		data['application_date'] = application_date
		data['registration_date'] = str(registration_date)	
		data['item_map'] = result
		logo_url = get_logo(ulb_code)
		template_file = "trade_ledger.html"
		template_data = {"doc": data ,"ledger_table": ledger_data , "logo_photo":logo_url }

		html = frappe.render_template(
			f"trade_license/trade_license/doctype/trade_cash_desk/{template_file}",
			{"template_data": template_data},
		)
		pdf = get_pdf(html)
		if not pdf:
			frappe.throw(_("PDF could not be generated. Please check your data or template."))

		filename = f"trade_license_receipt_{registration_no}_{frappe.local.lang}.pdf"
		frappe.local.response.update({
			"filename": filename,
			"filecontent": pdf,
			"type": "download",
			"content_type": "application/pdf",
		})

	except Exception as e:
		trade_log_error("Receipt PDF Generation Error", frappe.get_traceback(),trade_id=registration_no)
		frappe.throw(_("An error occurred while generating the PDF. Please try again."))

def get_arrear_amount(license_number,ulb):
	result = get_trade_values(license_number,ulb)
	return result.get("total_demand_amount") - result.get("total_collection")

@frappe.whitelist()
def duplicate_receipt_pdf(doc,language="en",doctype="Trade Cash Desk", katta_receipt_date=None):
	""" Function used to download receipt pdf from Cashdesk or Collection"""

	doc_data = frappe.parse_json(doc)
	if doctype == "Trade Cash Desk":
		report_pdf = download_cashdesk_receipt(doc_data, language=language, katta_receipt_date=katta_receipt_date)
	if doctype == "Trade Collection":
		report_pdf = download_collection_receipt(doc_data, language=language)
	
	if report_pdf:
		frappe.local.response.filename = f"{doc_data['name']}.pdf"
		frappe.local.response.filecontent = report_pdf
		frappe.local.response.type = "download"
	else:
		frappe.throw(_("Could not generate PDF for the selected report type."))

def download_cashdesk_receipt(data,language, katta_receipt_date=None):
	try:
		registration_no = data.get("consumer_number")
		if not registration_no:
			frappe.throw(_("No registration number provided to generate the PDF."))
		if not data:
			frappe.throw(_("No data received from frontend."))	
		collection_data = frappe.get_all("Trade Collection",
			filters = {"cashdesk_id":data.get("name"),"registration_no":data.get("consumer_number")},
			fields=[
			"registration_no", "cashdesk_id", "name", "service_charge","ulb_name",
			"firm_name", "creation", "grand_total", "owner", "total_paid", "item_fees", "penalty",
			"form_fees", "payment_mode","consumer_address", "mobile_number"
			]
			)
		col_data = frappe.parse_json(collection_data[0])
		item_table = frappe.get_doc( 'Trade License Master',{"name": registration_no})
		col_data["owner_name"] = item_table.owner_name

		if katta_receipt_date:
			data['creation'] = katta_receipt_date
		else:
			data['creation'] = datetime.today().strftime('%d-%m-%Y')
		
		col_data["creation"] = col_data["creation"].strftime('%d-%m-%Y')
		col_data["registration_date"] = item_table.application_date or ""
		col_data["mobile_number"] = item_table.mobile
		col_data["amount_in_words"] = money_in_words(col_data.total_paid)
		col_data['owner'] = get_fullname(col_data.owner) if col_data.mode_of_collection == "ULB" else ""
		logo_url = get_logo(item_table.ulb)
		frappe.local.lang = language.lower() if language and language.lower() in ["en", "hi"] else "en"
		template_file = "trade_duplicate_receipt.html"
		template_data = {"doc": col_data , "table_data":item_table.license_item_details , "logo_photo": logo_url}
		
		html = frappe.render_template(
			f"trade_license/templates/pdf_template/{template_file}",
			{"template_data": template_data},
		)
		pdf = get_pdf(html)
		if not pdf:
			frappe.throw(_("PDF could not be generated. Please check your data or template."))
		filename = f"trade_license_receipt_{registration_no}_{frappe.local.lang}.pdf"
		frappe.local.response.update({
			"filename": filename,
			"filecontent": pdf,
			"type": "download",
			"content_type": "application/pdf",
		})

	except Exception as e:
                trade_log_error("download_cashdesk_receipt", frappe.get_traceback(),request_data=col_data)
                frappe.throw(_("An error occurred while generating the PDF. Please try again."))

	
 
 
@frappe.whitelist()
def fetch_payment_receipt_data(registration_no):
    if not registration_no:
        frappe.throw(_("Please select a valid Consumer ID before proceeding."))


    credit_records = frappe.get_list(
        'Trade Collection',
        filters={
            'registration_no': registration_no,
            'deleted': 0,
            'cashdesk_id': ['is', 'set']
        },
        fields=['*']
    )

    if not credit_records:
        return {"success": False, "message": _("No transactions found for the selected Consumer ID.")}

    combined_data = []

    for credit_data in credit_records:
        merged_data = {
            'collection_id': credit_data.get('name'),
            'consumer_number': credit_data.get('registration_no'),
            'formatted_date': frappe.utils.formatdate(credit_data['creation']),
            'amount': credit_data.get('total_paid'),
            'total_payable': credit_data.get('total_paid'),
        }

        # Fetch consumer details
        connection_details = credit_connection_details(credit_data['ulb'], credit_data['registration_no'])
        merged_data.update({
            'consumer_name': connection_details.get("owner_name"),
            'mobile_number': connection_details.get("mobile"),
            'application_date': connection_details.get("application_date")
        })

        cashdesk_id = credit_data.get('cashdesk_id')

        # Ensure the cashdesk record exists
        if not frappe.db.exists("Trade Cash Desk", cashdesk_id):
            frappe.log_error(
                message=f"Cashdesk record not found for ID: {cashdesk_id}, Registration No: {registration_no}",
                title="Missing Cashdesk Record"
            )
            continue  # Skip this record safely

        # Fetch the existing cashdesk record
        cashdesk = frappe.get_doc("Trade Cash Desk", cashdesk_id)

        merged_data.update({
            'cashdesk_id': cashdesk.name,
            'name': cashdesk.name,
            'firm_name': cashdesk.firm_name,
            'consumer_address': cashdesk.consumer_address,
            'email_id': cashdesk.email_id,
            'creation': cashdesk.creation,
            'payment_status': cashdesk.payment_status,
            'payment_date': frappe.utils.formatdate(cashdesk.creation),
            'owner': cashdesk.owner,
            'payment_mode': cashdesk.payment_mode,
            'cheque_number': cashdesk.cheque_number,
            'cheque_issue_date': cashdesk.cheque_issue_date,
            'bank_name': cashdesk.bank_name,
            'neft_ref_number': cashdesk.neft_ref_number,
            'neft_payment_details': cashdesk.neft_payment_details,
            'neft_bank_name': cashdesk.neft_bank_name,
            'rtgs_ref_number': cashdesk.rtgs_ref_number,
			'rtgs_payment_details': cashdesk.rtgs_payment_details,
   			'rtgs_bank_name': cashdesk.rtgs_bank_name,
			'dd_number': cashdesk.dd_number,
			'dd_date': cashdesk.dd_date,
			'dd_bank': cashdesk.dd_bank,
			'pos_reference_number': cashdesk.pos_reference_number,
			'transaction_date': cashdesk.transaction_date,
			'pos_bank_name': cashdesk.pos_bank_name,
			'epay_transaction_number': cashdesk.epay_transaction_number,
			'epay_bank_date': cashdesk.epay_bank_date,
			'epay_bank_name': cashdesk.epay_bank_name
            
        })

        # Fetch linked demands and arrears
        merged_data['cashdesk_demands'] = frappe.get_all(
            'Trade Charges',
            filters={'parent': cashdesk.name},
            fields=['*']
        )

        merged_data['arrear_details'] = frappe.get_all(
            'Trade Cashdesk Arrear',
            filters={'parent': cashdesk.name},
            fields=['*']
        )

        combined_data.append(merged_data)

    return {"success": True, "data": combined_data}






def credit_connection_details(ulb,registration_no):
	con_data = frappe.get_list(
	"Trade License Master",
	filters={"name": registration_no, "ulb": ulb},
	fields=["*"],
	)
 
	return con_data[0] if con_data else {}



@frappe.whitelist()
def check_pending_trade_collection(ulb, total_paid, consumer_number):
    exists = frappe.db.exists(
        "Trade Collection",
        {
            "ulb": ulb,
            "registration_no": consumer_number,
            "total_paid": total_paid,
            "collection_status": "Pending"
        }
    )

    return bool(exists)
