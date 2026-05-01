import frappe
import json
from frappe import _
from trade_license.utils.common import trade_log_error,get_address_from_registration_no
from frappe.utils import money_in_words ,format_date
from frappe.utils import get_fullname

@frappe.whitelist()
def get_receipt_details(filters):
    """Fetch filtered trade license data based on input filters, using Trade Collection linkage.
    Includes Trade Collection records even if no associated Trade Cash Desk (receipt) exists."""
    try:
        
        filters = json.loads(filters)
        page = filters.get("page", 1)
        page_size = filters.get("page_size", 10)
        limit_start = (page - 1) * page_size
        limit_page_length = page_size

        
        trade_collection_filters = {}

        if filters.get("registration_no"):
            trade_collection_filters["registration_no"] = filters["registration_no"]

        
        trade_collections = frappe.get_all(
            "Trade Collection",
            filters=trade_collection_filters,
            fields=["name", "cashdesk_id", "registration_no", "total_paid", "creation","posting_date","owner","payment_mode","item_fees","service_charge","penalty","infrastructure_fees","form_fees"],
            limit_start=limit_start,
            limit_page_length=limit_page_length,
            order_by="creation desc"
        )

        if not trade_collections:
            return {
                "results": [],
                "total_results": 0
            }

        receipt_list = []

        for tc in trade_collections:
            cashdesk_id = tc.cashdesk_id
            
           

            receipt = {
                "collection_name": tc.name, 
                "cashdesk_id": cashdesk_id,
                "consumer_number": tc.registration_no,
                "total_payable": tc.total_paid,
                "creation": tc.posting_date or tc.creation,
                "owner": tc.owner,
                "payment_mode": tc.payment_mode,
                "item_fees": tc.item_fees,
                "service_charge": tc.service_charge,
                "penalty": tc.penalty,
                "infrastructure_fees": tc.infrastructure_fees,
                "form_fees": tc.form_fees,
                "receipt_status": "PENDING" if not cashdesk_id else "COLLECTED"
            }

            if cashdesk_id:
                try:
                    if frappe.db.exists("Trade Cash Desk", cashdesk_id):
                        cash_desk_doc = frappe.get_doc("Trade Cash Desk", cashdesk_id)
                        receipt.update(cash_desk_doc.as_dict())
                        receipt["receipt_status"] = "PAID"
                    else:
                        receipt["receipt_status"] = "MISSING_RECEIPT"
                except Exception as e:
                    receipt["receipt_status"] = f"ERROR: {str(e)}"
            else:
                receipt["receipt_status"] = "PENDING"

            receipt_list.append(receipt)

            


        if receipt_list:
            
           
            reg_no = receipt_list[0].get("consumer_number")
            if reg_no:
               
                master_data = frappe.get_value(
                    "Trade License Master",
                    {"name": reg_no},
                    ["owner_name", "ulb_name", "ulb", "creation", "email", "mobile", "firm_name", "application_date"],
                    as_dict=True
                )
                
               
                address = get_address_from_registration_no(reg_no) 

                for receipt in receipt_list:
                   
                    if master_data:
                        receipt_date = format_date(receipt.get("creation"), "dd-mm-yyyy")
                        registration_date = master_data.get("creation") or master_data.get("application_date")
                        registration_date = format_date(registration_date, "dd-mm-yyyy") if registration_date else None
                        
                        total_payable = receipt.get("total_payable")
                        
                        receipt.update({
                            "owner_name": master_data.owner_name,
                            "ulb_name": master_data.ulb_name,
                            "ulb": master_data.ulb,
                            "registration_date": registration_date,
                            "email": master_data.email,
                            "mobile": master_data.mobile,
                            "firm_name": master_data.firm_name,
                            "firm_address": address,
                            "creation": receipt_date,
                            "total_paid": total_payable,
                            "amount_in_words": money_in_words(total_payable) if total_payable is not None else ""
                        })

        return {
            "results": receipt_list,
            "total_results": min(len(receipt_list), 500)
        }

    except Exception as e:
        trade_log_error("Trade License Fetch Error", frappe.get_traceback()) 
        frappe.throw(_("An error occurred while fetching trade license data."))