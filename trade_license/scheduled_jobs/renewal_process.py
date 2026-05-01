import frappe
from datetime import datetime
from frappe.utils import now_datetime, get_datetime, date_diff, today
from erpnext.accounts.utils import get_fiscal_year
from frappe.utils.background_jobs import enqueue
from trade_license.utils.common import trade_log_error,item_calculation_detail

def expire_registration_license(assessment_year=None, ulb=None, ward = None, zone = None, trade_license_number=None):
    """Schedules the update_license_status job to run asynchronously."""
    try:
        if not assessment_year:
            assessment_year = get_fiscal_year(today())[0]

        trade_filters = {}
        if ulb:
            trade_filters["ulb"] = ulb
        if ward:
            trade_filters["ward"] = ward
        if zone:
            trade_filters["zone"] = zone
        if trade_license_number:
            trade_filters["name"] = trade_license_number
        
        all_registrations = frappe.db.get_all(
                "Trade License Master",
                filters=trade_filters,
                fields=["name"],
                pluck="name"
            )
        total_registrations = len(all_registrations)

        if total_registrations == 0:
            return 0

        batch_size = 500

        for start in range(0, total_registrations, batch_size):
            end = min(start + batch_size, total_registrations)
            trade_batch = all_registrations[start:end]
            # update_license_status(trade_batch,assessment_year)
            enqueue(
                update_license_status,
                trade_ids=trade_batch,
                assessment_year=assessment_year,
                queue="long",
                timeout=6000
            )
    except Exception as e:
        trade_log_error("get_expired_certificates demand generation failed", frappe.get_traceback())

def create_demand_for_expired_license():
    """Schedules the update_license_status job to run asynchronously."""
    frappe.enqueue(
        get_expired_certificates,
        now=False,
        queue="short",
        timeout=1000,
        is_async=True,
    )

def update_license_status(trade_ids,assessment_year):
    """Updates all active Trade Certificates to expired if they are more than 1 day old."""
    
    for i in trade_ids:
        certificates = frappe.get_all(
            "Trade Certificate",
            filters={"parent": i, "certificate_status": "Active"},
            fields=["name", "issue_date"]
        )

        for cert in certificates:
            issue_date = get_datetime(cert.issue_date)
            current_date = now_datetime()
            if date_diff(current_date, issue_date) > 0:
                frappe.db.set_value("Trade Certificate", cert.name, "certificate_status", "Expired")
                
        frappe.db.commit()
        

def check_existing_demands(registration_no,assessment_year):
    return frappe.get_list("Trade Demand",
                           {"trade_license":registration_no,
                            "assessment_year":assessment_year,
                            "demand_generation_method":"Auto Generated"})

def get_expired_certificates(assessment_year=None, ulb=None, ward = None, zone = None, trade_license_number=None):
    """Fetch expired trade certificates and generate demands dynamically."""
    try:
        expired_certificates = frappe.get_all(
            "Trade Certificate",
            filters={"certificate_status": "Expired"},
            fields=["name", "parent"],
            as_list=False
        )

        if not expired_certificates:
            return {"status": "No expired certificates found.", "data": []}

        results = []
        demands = []

        for cert in expired_certificates:
            parent_id = cert.get("parent")
            if not parent_id:
                continue

            existing_demands = check_existing_demands(parent_id,assessment_year)

            if existing_demands:
                return {"status": "Demands already created for selected assessment year.", "data": existing_demands}
            
            reg_doc = frappe.get_doc("Trade License Master", parent_id)
            trade_items = reg_doc.license_item_details
            trade_type = reg_doc.trade_type
            ulb = reg_doc.ulb

            final_price_data = item_calculation_detail(trade_items, trade_type, ulb)
            if "error" in final_price_data:
                continue
            
            summary = final_price_data.get("summary", {})
            item_fees = summary.get("item_fees", 0)
            service_charge = summary.get("service_charge", 0)
            form_fees = summary.get("form_fees", 0)
            total_amount = summary.get("total_amount", 0)
            demand_list = []
            if item_fees > 0:
                demand_list.append({
                    "demand_type" : "F",
                    "demand_amount" : item_fees
                })
            if service_charge > 0 :
                demand_list.append({
                    "demand_type" : "G",
                    "demand_amount" : service_charge
                })
            if form_fees > 0:
                demand_list.append({
                    "demand_type" : "FF",
                    "demand_amount" : form_fees
                })
            for demand_type in demand_list:
                demand = frappe.new_doc("Trade Demand")
                demand.ulb = ulb
                demand.reference_document = parent_id
                demand.demand_generation_method = "Auto Generated"
                demand.trade_license = parent_id
                demand.posting_date = today()
                demand.assessment_year = assessment_year or get_fiscal_year(today())[0]
                demand.demand_type = demand_type.get('demand_type')
                demand.demand_amount = demand_type.get('demand_amount')
                demand.amount_payable = total_amount
                
                demand.trader_name = reg_doc.owner_name
                demand.status = "Open"
                demand.remarks = "New Trade license is being processed."

                demands.append(demand)
                results.append({
                    "certificate_id": cert["name"],
                    "parent_id": parent_id,
                    "trade_type": trade_type,
                    "ulb": ulb,
                    "owner_name": reg_doc.owner_name,
                    "calculated_price": total_amount
                })

            

        # Insert all demands in bulk
        for demand in demands:
            demand.insert(ignore_permissions=True)

        frappe.db.commit()  # Commit once for efficiency
        for demand in demands:
            frappe.msgprint(f"Demand created successfully for Trade License ID: <b>{demand.reference_document}</b>. Demand Number: <b>{demand.name}</b>")

        return {"status": "Demands created successfully", "data": results}
    except Exception as e:
        trade_log_error("get_expired_certificates demand generation failed", frappe.get_traceback())

@frappe.whitelist()    
def fetch_trade_ids_without_certificate():
    from frappe.utils import today
    from erpnext.accounts.utils import get_fiscal_year
    final_trade_list = []
    trade_id_paid_in_current_assessment_year = frappe.get_all("Trade Collection",
        {"assessment_year":get_fiscal_year(today())[0],"collection_status":"Completed"},
        pluck="registration_no")
    trade_id_with_certificate = frappe.get_all("Trade Certificate",
        filters = [
            ["parent","in",trade_id_paid_in_current_assessment_year],
            ["certificate_year","=",get_fiscal_year(today())[0]],
            ["digital_signature","=","0"],
            ["certificate_with_signature","=",""]],
        pluck="parent")
    from collections import Counter
    parent_list = trade_id_with_certificate

    parent_counts = Counter(parent_list)
    unique_parents = [p for p in parent_list if parent_counts[p] == 1]
    non_unique_parents = [p for p in parent_list if parent_counts[p] > 1]
    final_trade_list.extend(unique_parents)
    trade_id_without_certificate = frappe.get_all("Trade Certificate",
        filters = [
            ["parent","in",trade_id_paid_in_current_assessment_year],["certificate_year","!=",get_fiscal_year(today())[0]],
            ["certificate_with_signature","=",""]],
        pluck="parent")

    parent_list = trade_id_without_certificate

    parent_counts = Counter(parent_list)
    unique_parents = [p for p in parent_list if parent_counts[p] == 1]
    non_unique_parents = [p for p in parent_list if parent_counts[p] > 1]
    final_trade_list.extend(unique_parents)  
    frappe.logger().info(f"Processing parent: {str(final_trade_list)}")
    enqueue_in_batches(final_trade_list)


@frappe.whitelist()
def generate_certificate(final_trade_list):
    if isinstance(final_trade_list, str):
        import json
        final_trade_list = json.loads(final_trade_list)

    for parent in final_trade_list:
        try:
            latest_cashdesk_id = frappe.get_all(
                "Trade Collection",
                filters={
                    "registration_no": parent,
                    "deleted": 0,
                    "assessment_year": get_fiscal_year(today())[0]
                },
                fields=["cashdesk_id"],
                order_by="creation desc",
                limit=1
            )
            create_certificate = frappe.new_doc("Trade Developer Tool")
            create_certificate.trade_license_no = parent
            create_certificate.receipt_no = latest_cashdesk_id[0].get("cashdesk_id") or ""
            create_certificate.assessment_year = get_fiscal_year(today())[0]
            create_certificate.save(ignore_permissions=True)
            # Replace with real logic like generate_certificate(parent)
            frappe.logger().info(f"Processing parent: {parent}")
            
        except Exception:
            frappe.log_error(frappe.get_traceback(), f"Error processing parent: {parent}")
            trade_log_error("get_expired_certificates demand generation failed", frappe.get_traceback(),trade_id=parent)

def enqueue_in_batches(trade_ids, batch_size=100):
    if not trade_ids:
        return

    for i in range(0, len(trade_ids), batch_size):
        batch = trade_ids[i:i + batch_size]
        frappe.enqueue(
            "trade_license.scheduled_jobs.renewal_process.generate_certificate",
            final_trade_list=batch,
            queue="default",
            timeout=600
        )