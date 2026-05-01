import frappe
def get_permission_query_conditions(user):
    if not user:
        return ""

    # System Managers can see everything
    if "System Manager" in frappe.get_roles(user):
        return ""

    conditions = get_conditions()
    if conditions:
        return "trade_type != '06'"
    return ""


def get_conditions():
    conditions = {}
    
    # roles allowed for trade type "06"
    allowed_roles_for_meat_vendor = [
        "Trade Clerk - Chicken/Fish Vendor",
        "Trade Inspector - Chicken/Fish Vendor",
        "Trade HOD - Chicken/Fish Vendor"
    ]

    # get current user roles
    user_roles = frappe.get_roles(frappe.session.user)
    if not any(role in user_roles for role in allowed_roles_for_meat_vendor):
        # if not in allowed roles, exclude trade type "06"
        conditions["trade_type"] = ["!=", "06"]
    return conditions