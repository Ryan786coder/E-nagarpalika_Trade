import frappe
from frappe.model.document import Document
from trade_license.utils.common import trade_log_error, get_address_from_registration_no
from frappe import _




class TradeFreeze(Document):

	@frappe.whitelist()
	def set_freeze_details(self):
		lic_mst_doc = frappe.get_doc("Trade License Master",self.trade_license)
		self.applicant_name = lic_mst_doc.owner_name
		self.firm_name = lic_mst_doc.firm_name
		self.ulb = lic_mst_doc.ulb
		self.mobile_number = lic_mst_doc.mobile
		self.freeze_status = lic_mst_doc.status
		self.address = get_address_from_registration_no(self.trade_license)

	@frappe.whitelist()
	def save_freeze_details(self, status):
		try:
			trade_doc = frappe.get_doc("Trade License Master", self.trade_license)
			valid_statuses = ["Active", "Temporary Freeze", "Permanent Freeze"]

			if status not in valid_statuses:
				frappe.throw(_("Invalid status: {0}").format(status))

			trade_doc.status = status
			trade_doc.flags.ignore_permissions = True
			trade_doc.save(ignore_permissions=True)

			self.freeze_status = status  # sync status if needed in your Freeze Doc
			self.save(ignore_permissions=True)

			frappe.db.commit()  # make sure changes are committed

			return f"Trade License Application {self.trade_license} has been {status}"

		except Exception as e:
			trade_log_error("Trade License Freeze Error function save_freeze_details", str(e), trade_id=self.trade_license)
			frappe.throw(_("An error occurred while saving freeze details."))
