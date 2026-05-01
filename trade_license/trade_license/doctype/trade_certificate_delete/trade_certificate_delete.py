from frappe.model.document import Document
import frappe
from frappe import _
from frappe.utils import format_date
from trade_license.utils.common import trade_log_error,get_address_from_registration_no


class TradeCertificateDelete(Document):
    @frappe.whitelist()
    def delete_certificate(self):
        try:
            matching_certificate = frappe.db.get_value(
                "Trade Certificate", 
                {"dispatch_no": self.certificate_no},  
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
    def validate_certificate_log(self):
        try:
            if self.registration_no:
                trade_value = frappe.get_doc("Trade License Master", self.registration_no)
                total_amount_sum = sum(item.total_amount for item in trade_value.get("license_item_details", []))
                ulb = trade_value.ulb
                certificate_no = self.certificate_no
                owner_name = trade_value.owner_name
                renewal_date = None
                for license in trade_value.get("license_certificate", []):
                    if license.get("deleted") == 0:
                            renewal_date = format_date(license.get("issue_date"), "yyyy-MM-dd")
                            start_date = format_date(trade_value.get("creation"), "yyyy-MM-dd")
                            ward = frappe.db.get_value('Ward', trade_value.get("ward"), 'ward_name') if trade_value.get("ward") else None
                            zone = frappe.db.get_value('Zone', trade_value.get("zone"), 'zone_name') if trade_value.get("zone") else None
                            firm_address = get_address_from_registration_no(self.registration_no)
                setattr(self, "owner_name", owner_name)
                setattr(self, "start_date", start_date)
                setattr(self, "renewal_date", renewal_date)
                setattr(self, "firm_address", firm_address)
                setattr(self, "total_amount", total_amount_sum)
                setattr(self, "certificate_no",certificate_no)
                setattr(self, "ulb", ulb)
                setattr(self, "ulb_name", frappe.db.get_value("ULB", ulb, "ulb_name") )
        except Exception as e:
            trade_log_error( "Error in validate_certificate_log", frappe.get_traceback())
            frappe.throw("An error occurred while validating the certificate log.")

