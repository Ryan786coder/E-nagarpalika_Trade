# Copyright (c) 2025, Sadikur Rahman and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from trade_license.utils.common import trade_log_error, item_calculation_detail
from frappe.utils import today
from erpnext.accounts.utils import get_fiscal_year


class TradeDemandGenerationTool(Document):

    @frappe.whitelist()
    def manauly_create_trade_demand(self):
        frappe.enqueue(
            method="trade_license.trade_license.doctype.trade_demand_generation_tool.trade_demand_generation_tool.run_trade_demand_generation",
            queue="long",
            timeout=100000,
            tool_name=self.name
        )
        frappe.msgprint("Demand generation started in background.")



def run_trade_demand_generation(tool_name):

    tool = frappe.get_doc("Trade Demand Generation Tool", tool_name)

    if not tool.assessment_year:
        frappe.throw("Assessment Year required.")

    filters = []

    if tool.ulb:
        filters.append(["ulb", "=", tool.ulb])
    if tool.ward:
        filters.append(["ward", "=", tool.ward])
    if tool.trade_registration_number:
        filters.append(["name", "=", tool.trade_registration_number])
    if tool.zone:
        filters.append(["zone", "=", tool.zone])
    if tool.exclude_trade_registration_number:
        exclude_list = [x.strip() for x in tool.exclude_trade_registration_number.split(",") if x.strip()]
        if exclude_list:
            filters.append(["name", "not in", exclude_list])

    batch_size = 2000
    start = 0

    total_processed = 0
    total_success = 0
    total_failed = 0

    while True:

        registrations = frappe.get_all(
            "Trade License Master",
            filters=filters,
            fields=["name", "status"],
            start=start,
            page_length=batch_size
        )

        if not registrations:
            break

        batch_success_ids = []
        batch_failed_ids = []

        for reg in registrations:

            try:
                if reg.status == "Permanent Freeze":
                    batch_failed_ids.append(reg.name)
                    total_failed += 1
                    total_processed += 1
                    continue

                status = create_demand_safe(tool, reg.name)

                if status == "success":
                    batch_success_ids.append(reg.name)
                    total_success += 1

                elif status == "failed":
                    batch_failed_ids.append(reg.name)
                    total_failed += 1

                elif status == "skipped":
                    # Optional: track separately if needed
                    pass

            except Exception:
                trade_log_error(
                    "run_trade_demand_generation",
                    frappe.get_traceback(),
                    trade_id=reg.name
                )
                batch_failed_ids.append(reg.name)
                total_failed += 1

            total_processed += 1

        #  Append IDs safely
        append_ids(tool.name, "completed_registration_numbers", batch_success_ids)
        append_ids(tool.name, "failed_registration_numbers", batch_failed_ids)

        # Update counters
        tool.db_set("total_count", total_processed, update_modified=False)
        tool.db_set("success_count", total_success, update_modified=False)
        tool.db_set("failed_count", total_failed, update_modified=False)

        frappe.db.commit()
        start += batch_size

    frappe.db.commit()

def append_ids(docname, fieldname, id_list):

    if not id_list:
        return

    existing = frappe.db.get_value(
        "Trade Demand Generation Tool",
        docname,
        fieldname
    ) or ""

    new_value = ", ".join(id_list)

    if existing:
        updated = existing + ", " + new_value
    else:
        updated = new_value

    frappe.db.set_value(
        "Trade Demand Generation Tool",
        docname,
        fieldname,
        updated,
        update_modified=False
    )
    
    
def create_demand_safe(tool, license_name):

    try:
        reg_doc = frappe.get_doc("Trade License Master", license_name)
    except Exception:
        trade_log_error("reg fetch failed", frappe.get_traceback(), trade_id=license_name)
        return "failed"

    final_price_data = item_calculation_detail(
        reg_doc.license_item_details,
        reg_doc.trade_type,
        reg_doc.ulb
    )
    if not final_price_data:
        return "failed"

    summary = final_price_data.get("summary", {})

    item_fees = summary.get("item_fees", 0)
    service_charge = summary.get("service_charge", 0)
    form_fees = summary.get("form_fees", 0)

    demand_list = []
    if item_fees > 0:
        demand_list.append(("F", item_fees))
    if service_charge > 0:
        demand_list.append(("G", service_charge))
    if form_fees > 0:
        demand_list.append(("FF", form_fees))

    if not demand_list:
        return "skipped"

    fiscal_year = tool.assessment_year or get_fiscal_year(today())[0]

    inserted = 0
    duplicates = 0

    for demand_type, amount in demand_list:
        try:

            if frappe.db.exists("Trade Demand", {
                "trade_license": license_name,
                "assessment_year": fiscal_year,
                "demand_type": demand_type
            }):
                duplicates += 1
                continue

            demand = frappe.new_doc("Trade Demand")
            demand.ulb = reg_doc.ulb
            demand.posting_date = today()
            demand.is_system_generated = 1
            demand.ward = reg_doc.ward
            demand.zone = reg_doc.zone
            demand.demand_generation_method = "Auto Generated"
            demand.trade_license = license_name
            demand.assessment_year = fiscal_year
            demand.demand_type = demand_type
            demand.demand_amount = amount
            demand.status = "Active"
            demand.insert(ignore_permissions=True)

            inserted += 1

        except Exception:
            trade_log_error("insert failed", frappe.get_traceback(), trade_id=license_name)
            return "failed"

    if inserted > 0:
        return "success"

    if duplicates == len(demand_list):
        return "skipped"

    return "failed"