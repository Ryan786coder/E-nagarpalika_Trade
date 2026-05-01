# Copyright (c) 2025, Pratik Mane and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from trade_license.utils.common import trade_log_error,create_demand_settlement_record
from frappe import _
from datetime import datetime


class TradeModifyArrearCorrection(Document):

	def validate(self):
		self.modify_arear_corrections
		if self.create_demand == 1:
			if not self.create_demand_year:
				frappe.throw(_("Year is Mandatory"))
			
		if self.create_credit == 1:
			if not self.create_credit_year:
				frappe.throw(_("Year is Mandatory"))
			if not self.credit_receipt_date:
				frappe.throw(_("Receipt Date is Mandatory"))
			if not self.create_credit_rec_no:
				frappe.throw(_("Receipt No. is Mandatory"))
			
		if not self.arr_modi_remark:
				frappe.throw(_("Remark is Mandatory"))
		
			

	def after_insert(self):
		if self.delete_credit == 1:
			create_demand_settlement_record(self.registration_id, self.ulb)
		if self.create_credit == 1:
			create_demand_settlement_record(self.registration_id, self.ulb)
		# Settlement for deleted demand
		if self.delete_demand == 1:
			create_demand_settlement_record(self.registration_id, self.ulb)
		
		# Settlement for deleted collection
		if self.delete_credit == 1:
			create_demand_settlement_record(self.registration_id, self.ulb)
	
	@frappe.whitelist()
	def set_details(self):
		if self.registration_id:
			lic_mst_doc = frappe.get_doc("Trade License Master",self.registration_id)
			self.applicant_name = lic_mst_doc.owner_name
			self.firm_name = lic_mst_doc.firm_name
			self.ulb = lic_mst_doc.ulb

	@frappe.whitelist()
	def set_application_details(self):
		if self.application_number:
			application_no = frappe.get_doc("Trade License Application",self.application_number)
			self.applicant_name = application_no.applicant_name
			self.firm_name = application_no.firm_name
			self.ulb = application_no.ulb
	@frappe.whitelist()
	def modify_arear_corrections(self):
		if self.create_credit == 1:
			return self.create_arrear_modi_credit()
		if self.create_demand == 1:
			return self.create_arrear_modi_demand()
		if self.delete_demand == 1:
			return self.delete_arrear_modi_demand()
		if self.delete_credit == 1:
			return self.delete_arrear_modi_credit()


	@frappe.whitelist()
	def set_delete_demand_details(self):
		if self.registration_id:
			demand_details=frappe.db.get_list('Trade Demand', 
				filters={'trade_license': self.registration_id,'assessment_year': self.delete_demand_year, 'deleted':0 },
				fields=["name","demand_amount", "demand_type","remarks","cleared"]
			)
			for trade_demand in demand_details:
				self.append(
					"trade_modi_delete_demand",
					{
						"demand_id":trade_demand['name'],
						"amount": trade_demand['demand_amount'],
						"demand_cleared":trade_demand['cleared'],
						"demand_type": trade_demand["demand_type"],
						"remark":trade_demand['remarks'],
						"ulb":self.ulb,
						"registration_no":self.registration_id
					}
				)
		if self.application_number:
			demand_details=frappe.db.get_list('Trade Demand', 
				filters={'reference_document': self.application_number,'assessment_year': self.delete_demand_year, 'deleted':0 },
				fields=["name","demand_amount", "demand_type","remarks","cleared"]
			)
			for trade_demand in demand_details:
				self.append(
					"trade_modi_delete_demand",
					{
						"demand_id":trade_demand['name'],
						"amount": trade_demand['demand_amount'],
						"demand_cleared":trade_demand['cleared'],
						"demand_type": trade_demand["demand_type"],
						"remark":trade_demand['remarks'],
						"ulb":self.ulb,
						"registration_no":self.registration_id
					}
				)

		return True

	@frappe.whitelist()
	def set_delete_credit_details(self):
		credit_details=frappe.db.get_list('Trade Collection', 
			filters={'registration_no': self.registration_id,'assessment_year': self.delete_demand_year, 'deleted':0 },
			fields=["name","total_paid", "collection_type","remark"]
		)
		for trade_demand in credit_details:
			self.append(
				"trade_modi_delete_credit",
				{
					"credit_id":trade_demand['name'],
					"amount": trade_demand['total_paid'],
					"demand_type": trade_demand["collection_type"],
					"remark":trade_demand['remark'],
					"ulb":self.ulb,
					"registration_no":self.registration_id
				}
			)
		return True
	@frappe.whitelist()
	def create_arrear_modi_credit(self):
		try:
			if self.registration_id:
				lic_mst_doc = frappe.get_doc("Trade License Master",self.registration_id)

				total_amount = 0 
				current_total = 0
				item_fees=0
				service_charge=0
				penalty=0
				arrear_fees=0
				form_fees=0

				for credit_type in self.credit_type:
					if credit_type.credit_code == "F":
						item_fees += credit_type.amount
					elif credit_type.credit_code == "G":
						service_charge += credit_type.amount
					elif credit_type.credit_code == "FF":
						form_fees += credit_type.amount
					elif credit_type.credit_code == "PV":
						penalty += credit_type.amount
					elif credit_type.credit_code == "AR":
						arrear_fees += credit_type.amount

				current_total = item_fees+service_charge+penalty+form_fees
				total_amount = current_total + arrear_fees

				if total_amount <= 0:
					frappe.throw(_("Amount is required. Please enter a value greater than 0."))
					
				self.save()
				collection = frappe.new_doc("Trade Collection")
				collection.ulb = self.ulb
				collection.assessment_year = self.create_credit_year
				collection.registration_no = self.registration_id
				collection.firm_name = self.firm_name
				collection.old_receipt_no = self.create_credit_rec_no
				collection.item_fees = item_fees
				collection.service_charge = service_charge
				collection.form_fees = form_fees
				collection.penalty = penalty
				collection.grand_total = current_total
				collection.arrear_amount = arrear_fees
				collection.total_paid = total_amount  
				collection.payment_mode = "Cash"
				collection.remark = self.arr_modi_remark
				collection.credit_or_collection_record = "Credit"
				collection.reference_number = self.name
				collection.collection_status = "Completed"
				collection.ward = lic_mst_doc.ward
				collection.zone = lic_mst_doc.zone
				collection.posting_date = self.credit_receipt_date

				collection.flags.ignore_permissions = True
				collection.save()
				return {"status": "success", "message": _("Credit record created successfully.")}
		except Exception as e:
			trade_log_error("Trade License Modify Arrear Create Credit Error", frappe.get_traceback())	
	
	@frappe.whitelist()
	def create_arrear_modi_demand(self):
		try:
			if self.registration_id:
				lic_mst_doc = frappe.get_doc("Trade License Master",self.registration_id)
				if self.create_demand_amount <= 0:
					frappe.throw(_("Amount is required. Please enter a value greater than 0."))
					
				self.save()
				for demand_type_row in self.demand_type:
					trade_demand = frappe.new_doc("Trade Demand")
					trade_demand.ulb = self.ulb
					trade_demand.posting_date = datetime.today()
					trade_demand.assessment_year = self.create_demand_year
					trade_demand.demand_type = demand_type_row.type_id
					trade_demand.trader_name = self.applicant_name
					trade_demand.trade_license = self.registration_id
					trade_demand.remarks = self.arr_modi_remark
					trade_demand.demand_amount = demand_type_row.amount
					trade_demand.demand_generation_method = "Trade Arrear Modification"
					trade_demand.reference_document = self.name
					trade_demand.status = "Active"
					trade_demand.payment_mode = "Cash"
					trade_demand.zone = lic_mst_doc.zone
					trade_demand.ward = lic_mst_doc.ward
					trade_demand.is_system_generated = 1

					trade_demand.flags.ignore_permissions = True
					trade_demand.save()
			if self.application_number:
				application_doc = frappe.get_doc("Trade License Application",self.application_number)
				if self.create_demand_amount <= 0:
					frappe.throw(_("Amount is required. Please enter a value greater than 0."))
					
				self.save()
				for demand_row in self.demand_type:
					trade_demand = frappe.new_doc("Trade Demand")
					trade_demand.ulb = self.ulb
					trade_demand.posting_date = datetime.today()
					trade_demand.assessment_year = self.create_demand_year
					trade_demand.demand_type = demand_row.type_id
					trade_demand.trader_name = self.applicant_name
					# trade_demand.trade_license = self.registration_id
					trade_demand.remarks = self.arr_modi_remark
					trade_demand.demand_amount = demand_row.amount
					trade_demand.demand_generation_method = "New Trade License"
					trade_demand.reference_document = self.application_number
					trade_demand.status = "Active"
					
					trade_demand.zone = application_doc.firm_zone
					trade_demand.ward = application_doc.firm_ward
					trade_demand.is_system_generated = 1

					trade_demand.flags.ignore_permissions = True
					trade_demand.save()
					
			return {"status": "success", "message": _("Demand created successfully.")}
		except Exception as e:
			trade_log_error("Trade License Modify Arrear Create Demand Error", frappe.get_traceback())

	@frappe.whitelist()
	def delete_arrear_modi_demand(self):
		try:
			checked_rows = []
			unchecked_rows = []

			for row in self.trade_modi_delete_demand:
				if row.get("__checked"):
					demand_doc = frappe.get_doc("Trade Demand", row.demand_id)
					demand_doc.deleted = 1
					demand_doc.demand_modified = 1
					demand_doc.delete_reason = self.arr_modi_remark
					demand_doc.delete_date = datetime.today()
					demand_doc.save()
					checked_rows.append(row)
				else:
					unchecked_rows.append(row)

			if not checked_rows:
				frappe.throw(_("Please select at least one demand to delete."))
				
			# Remove unchecked rows from child table
			self.set("trade_modi_delete_demand", checked_rows)
			self.save()

			return{"status": "success", "message": _("Selected demand deleted successfully.")}
		except Exception as e:
			trade_log_error("Trade License Modify Arrear Delete Demand Error", frappe.get_traceback())

	def delete_arrear_modi_credit(self):
		try:
			credit_checked_rows = []
			credit_unchecked_rows = []

			for row in self.trade_modi_delete_credit:
				if row.get("__checked"):
					credit_doc = frappe.get_doc("Trade Collection", row.credit_id)
					credit_doc.deleted=1
					credit_doc.delete_reason=self.arr_modi_remark
					credit_doc.deletion_date=datetime.today()
					credit_doc.collection_modified=1
					credit_doc.save()
					credit_checked_rows.append(row)
				else:
					credit_unchecked_rows.append(row)

			if not credit_checked_rows:
				frappe.throw(_("Please select at least one credit to delete."))

			self.set("trade_modi_delete_credit", credit_checked_rows)
			self.save()
			return{"status": "success", "message": _("Selected credit record deleted successfully.")}
		except Exception as e:
			trade_log_error("Trade License Modify Arrear Delete Credit Error", frappe.get_traceback())

	@frappe.whitelist()
	def credit_calculation_detail(self):
		try:
			self.total_amount = sum(row.get("amount", 0) for row in self.credit_type if isinstance(row.get("amount"), (int, float)))
		except Exception as e:
			trade_log_error("credit_calculation_detail function error", frappe.get_traceback())

	@frappe.whitelist()
	def demand_calculation_detail(self):
		try:
			self.create_demand_amount = sum(row.get("amount", 0) for row in self.demand_type if isinstance(row.get("amount"), (int, float)))
		except Exception as e:
			trade_log_error("demand_calculation_detail function error", frappe.get_traceback())
