from frappe.model.document import Document
import frappe
from frappe import _
from frappe.utils import format_date
from trade_license.utils.common import trade_log_error,get_address_from_registration_no, create_demand_settlement_record

class TradeReceiptDelete(Document):
	def after_insert(self):
		try:
			if self.registration_no and self.ulb:
				create_demand_settlement_record(self.registration_no, self.ulb)

		except Exception as e:
			trade_log_error( "Settlement tool failed after trade collection delete", frappe.get_traceback())

	@frappe.whitelist()
	def delete_receipt(self):    
			try:
				frappe.db.set_value("Trade Collection", self.receipt_number, {
						"deleted": 1
					})
				self.delete_certificate()  #also delete related certificate
				frappe.db.commit() 
				return {"message": _("Receipt Deleted Successfully")}
			except frappe.DoesNotExistError:
				frappe.msgprint(_("Trade Collection not found"))
			except Exception as e:
				frappe.msgprint(_("Error while deleting receipt: {0}").format(str(e)))	
    
	@frappe.whitelist()
	def delete_certificate(self):
		try:
			matching_certificate = frappe.db.get_value(
				"Trade Certificate", 
				{"receipt_no": self.receipt_number},  
				"name"  
			)
			if not matching_certificate:
				frappe.throw(_("No Trade Certificate found with Dispatch Number matching Certificate Number."))
			frappe.db.set_value("Trade Certificate", matching_certificate, {
				"deleted": 1,
				"certificate_status": "Expired"
			})
			frappe.db.commit()
			return {"message": _("Certificate Deleted Successfully")}
		
		except Exception as e:
			return {"message": _("Error while deleting certificate: " + str(e))}


	@frappe.whitelist()
	def validate_receipt_log(self):
		try:
			if self.registration_no:
				trade_details = frappe.db.get_value("Trade License Master", self.registration_no, ["creation", "owner_name", "ulb"])
				receipt_number = self.receipt_number
				if not trade_details:
					return {"error": _("Trade License Master not found for the given Registration Number.")}

				trade_start_date, owner_name, ulb = trade_details
				trade_start_date = format_date(trade_start_date, "yyyy-MM-dd")

				trade_receipt_list = frappe.db.get_list("Trade Collection",
					filters={"name": receipt_number, "deleted": 0},
					fields=["creation", "total_paid"],
				)
				address = get_address_from_registration_no(self.registration_no)

				if trade_receipt_list:
					trade_receipt = trade_receipt_list[0]  
					renewal_date = format_date(trade_receipt["creation"], "yyyy-MM-dd")

			setattr(self, "owner_name", owner_name)
			setattr(self, "start_date", trade_start_date)
			setattr(self, "renewal_date", renewal_date)
			setattr(self, "firm_address", address )
			setattr(self, "total_amount", trade_receipt["total_paid"])
			setattr(self, "receipt_number",receipt_number)
			setattr(self, "ulb", ulb)
			setattr(self, "ulb_name", frappe.db.get_value("ULB", ulb, "ulb_name") )
		except Exception as e:
			trade_log_error( "Error in validate_certificate_log", frappe.get_traceback())
			frappe.throw("An error occurred while validating the certificate log.")