import frappe
from frappe.query_builder.functions import Concat, Locate, Sum, Cast_, Now
from frappe import qb
from trade_license.utils.common import trade_log_error

@frappe.whitelist()
def get_ulb_wise_items(doctype, txt, searchfield, start, page_len, filters):
    filters = frappe._dict(filters)
    item_price = frappe.qb.DocType("Trade Item Price")
    query = (
		frappe.qb.from_(item_price)
		.select(item_price.item_code, item_price.item_detail)
		.distinct()
        .where(item_price.item_code.like("%%%s%%" % txt) | (item_price.item_name.like(f"%{txt}%")))
		.where(item_price.ulb == filters.ulb)
		.where(item_price.trade_type == filters.trade_type)
        .where(
            (filters.application_date >= item_price.valid_from) &
            (filters.application_date <= item_price.valid_to)
        )
	)
    return query.run()


@frappe.whitelist()
def set_firm_type_data(doctype, txt, searchfield, start, page_len, filters):
	filters = frappe._dict(filters)
	firm_type=frappe.qb.DocType('Trade Firm Type Rate')
	type_data = (
		frappe.qb.from_(firm_type)
		.select(firm_type.type, firm_type.rate)
		.distinct()
		.where(firm_type.parent == filters.ulb)
		.orderby((firm_type.type), order=frappe.qb.asc)
		)
	return type_data.run()

@frappe.whitelist()
def append_additional_document_attachment_configuration(doctype, txt, searchfield, start, page_len, filters):
    try:
        optional_documents = frappe.get_all("Document Mapping",{"parent":"Trade License","mandatory":0},["document"])
        return [[doc.get("document")] for doc in optional_documents]

    except Exception as e:
        trade_log_error("append_additional_document_attachment_configuration", frappe.get_traceback())
        return []


@frappe.whitelist()
def get_username_filter(doctype, txt, searchfield, start, page_len, filters):
	User = frappe.qb.DocType("User")
	UserPermission = frappe.qb.DocType("User Permission")

	user_ulbs = frappe.get_all(
		"User Permission",
		filters={"user": frappe.session.user, "allow": "ULB"},
		pluck="for_value"
	)

	if not user_ulbs:
		frappe.throw("No ULB permissions found for the current user")


	query = (
		frappe.qb
		.from_(User)
		.left_join(UserPermission)
		.on(User.name == UserPermission.user)
		.select(User.name, User.username)
		.where(
			(
				(User.name.like(f"%{txt}%")) |
				(User.username.like(f"%{txt}%"))
			) &
			(UserPermission.allow == "ULB") &
			(UserPermission.for_value.isin(user_ulbs))
		)
	)
	results = query.run()
	return results

@frappe.whitelist()
def get_demand_type_filter(doctype, txt, searchfield, start, page_len, filters):
    filters = frappe._dict(filters)
    DemandType=frappe.qb.DocType('Trade Demand Type')
    query = (
		frappe.qb
		.from_(DemandType)
        .select(DemandType.demand_type, DemandType.description)
        .where(
			(
				(DemandType.demand_type.like(f"%{txt}%")) |
				(DemandType.description.like(f"%{txt}%"))
			)  &
			(DemandType.active == 1)
		)
	)
    return query.run()
    