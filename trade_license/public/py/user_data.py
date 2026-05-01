import frappe
import datetime
from trade_license.utils.common import trade_log_error

@frappe.whitelist()
def update_boot(boot):
    try:
        # user = frappe.get_doc('User',frappe.session.user)
        if frappe.session.user == "Administrator":
            data ={'role_profile':'Administrator'}
            boot.update({"trade":data})
        else:
            ulb = frappe.get_value("User Permission",{"user":frappe.session.user,"allow":"ULB"},["for_value"])
            ulb_name = frappe.get_value("ULB",{"name":ulb},["ulb_name"])
            user_name = frappe.get_value("User",frappe.session.user,["full_name"])
            data ={
                'ulb_code':ulb or "",
                'ulb_name': ulb_name,
                'ulb_user_name' : user_name
                }
            boot.update({"trade":data})
    except Exception as e:
        trade_log_error("Trade Update Boot", frappe.get_traceback())