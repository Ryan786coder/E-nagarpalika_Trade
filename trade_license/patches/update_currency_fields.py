import frappe
from trade_license.utils.common import trade_log_error

def execute():
    print("Updating Currency fileds in Trade Cash Desk")
    table = 'tabTrade Cash Desk'
    cash_desk_fields = ["item_fees", "service_charge", "form_fees","penalty","grand_total","arrear_amount","advance_amount","total_payable"]
    alter_statements = ", ".join([f"MODIFY COLUMN `{field}` DECIMAL(18,2)" for field in cash_desk_fields])

    try:
        if frappe.db.exists("Doctype",table):
            frappe.db.sql(f"ALTER TABLE `{table}` {alter_statements};")
            frappe.db.commit()
            print(f"Successfully modified columns {', '.join(cash_desk_fields)} in Trade Cash Desk.")
    except Exception as e:
        print(f"Failed to modify columns in Trade Cash Desk: {str(e)}")
        trade_log_error("Failed to Update ", frappe.get_traceback())
    