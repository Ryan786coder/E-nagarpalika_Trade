import frappe
from trade_license.utils.common import trade_log_error

def execute():
    print("Updating Currency fileds in Trade Application")
    table = 'tabTrade License Application'
    application_fields = ["service_charge","form_fees"]
    alter_application_fields = ", ".join([f"MODIFY COLUMN `{field}` DECIMAL(18,2)" for field in application_fields])
    try:
        if frappe.db.exists("Doctype",table):
            frappe.db.sql(f"ALTER TABLE `{table}` {alter_application_fields};")
            frappe.db.commit()
            print(f"Successfully modified columns {alter_application_fields} in Trade Cash Desk.")
        
    except Exception as e:
        print(f"Failed to modify columns in Trade Cash Desk: {str(e)}")
        trade_log_error("Failed to Update ", frappe.get_traceback())