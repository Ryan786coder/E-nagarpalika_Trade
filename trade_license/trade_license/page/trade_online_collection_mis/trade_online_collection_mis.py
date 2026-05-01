import frappe
from frappe.query_builder import DocType
from frappe.query_builder.functions import Coalesce, Sum

@frappe.whitelist()
def trade_online_collection_details(page=1, page_size=20, for_excel=False, for_pdf=False, **filters):
    page, page_size = int(page), int(page_size)
    start = 0 if for_excel or for_pdf else (page - 1) * page_size

    TradeCollection = DocType("Trade Collection")
    TradeLicense = DocType("Trade License Master")
    
    user_roles = frappe.get_roles(frappe.session.user)
    is_chicken_fish_hod = "Trade HOD - Chicken/Fish Vendor" in user_roles

    query = (
        frappe.qb
        .from_(TradeCollection)
        .join(TradeLicense)
        .on(TradeLicense.name == TradeCollection.registration_no)
        .select(
            TradeCollection.registration_no,
            TradeCollection.registration_no.as_("name"),  # Use registration_no as name for uniqueness
            Sum(TradeCollection.total_paid).as_("total_paid"),
            TradeCollection.is_first_collection,
            TradeCollection.firm_owner,
            TradeCollection.posting_date,
            TradeLicense.owner_name
        ).groupby(TradeCollection.registration_no)
    )
    conditions = (TradeLicense.ulb == filters.get("ulb_city_code"))
    conditions &= TradeCollection.payment_mode == 'NetBanking'
    
    if filters.get("from_date") and filters.get("to_date"):
        conditions &= TradeCollection.posting_date.between(filters["from_date"], filters["to_date"])
    
    if filters.get("registration_no"):
        conditions &= TradeLicense.name == filters["registration_no"]
        
    if is_chicken_fish_hod:
        conditions &= TradeLicense.trade_type == "06"

    query = query.where(conditions)
    results = query.run(as_dict=True)
    ulb = frappe.db.get_value("ULB",filters.get('ulb_city_code'),'ulb_name')
    return {
        "collection": results,
        "ulb": ulb
    }
