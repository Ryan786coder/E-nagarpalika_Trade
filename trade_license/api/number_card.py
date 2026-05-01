import frappe
from frappe.utils import cint
from water_tax.water_tax.page.water_action_item.water_action_item import get_ulb_missing_data
from frappe.utils import format_datetime, get_datetime
from datetime import datetime
from trade_license.utils.workflow import get_workflow_state

@frappe.whitelist()
def get_action_type_and_method_mapping_trade(roles):
    return {
        "New Application": {
            "method":get_new_applications,
            "role_conditions": get_workflow_state(roles),
            "count": get_new_connection_count
        }
    }

 
@frappe.whitelist()
def get_combined_action_counts():
    result = {}
    roles = frappe.get_roles(frappe.session.user)
    merged_states = get_workflow_state(roles)
    if merged_states:
        counts = fetch_admin_combined_counts(merged_states)
        dgs_counts = fetch_dgs_pending_counts()
        result = {state: counts.get(state, 0) for state in merged_states}
        # result["Rejected Applications"] = counts.get("Rejected Applications", 0)  
        # result["Total Application"] = counts.get("Total Application", 0)   
        if "Trade HOD" in roles:
            result["Digital Signature Pending"] = counts.get("Digital Signature Pending", dgs_counts)
    return result 

def get_allowed_action_state(roles):
    allowed_state = frappe.get_all(
        "Workflow Transition",
        filters={
            "parent": "Trade Registration",
            "allowed": ["in", roles]
        },
        fields=["state"]
    )
    
    return list({d["state"] for d in allowed_state}) 


def get_states_based_on_role(roles):
    """Determine workflow states to count based on the user's roles."""
    from trade_license.utils.workflow import get_action

    """Determine workflow states based on the user's roles."""
    if "System Manager" in roles:
        return [
            "Pending", "Approved by Clerk", "Inspection Done", 
            "Approved by HOD", "Rejected by HOD","Digital Signature Pending"
        ]
    elif "Trade Clerk" in roles:
        return ["Pending", "Approved by Clerk"]
    elif "Trade Inspector" in roles:
        return ["Approved by Clerk", "Inspection Done"]
    elif "Trade HOD" in roles:
        return ["Approved by HOD", "Rejected by HOD", "Digital Signature Pending"]
    else:
        return []
     
def fetch_admin_combined_counts(states):
    """Fetch counts based on workflow state and total count of applications."""
    doc_types = [
        "Trade License Application"
    ]
 
    admin_counts = {}
    total_count = 0  
    for doctype in doc_types:
        # Fetch counts grouped by workflow_state
        counts = frappe.get_list(
            doctype,
            filters={"workflow_state": ["in", states]},
            fields=["workflow_state", "count(name) as state_count"],
            group_by="workflow_state",
        )
        total_count += frappe.db.count(doctype)
        
        for row in counts:
            state = row["workflow_state"]
            admin_counts[state] = admin_counts.get(state, 0) + cint(row["state_count"])

    admin_counts["Rejected Applications"] = admin_counts.get("Rejected by HOD", 0)
    admin_counts["Total Application"] = total_count 
    return admin_counts

@frappe.whitelist()
def get_new_applications(role_conditions=None, **filters ):
    page = int(filters.get("page", 1))
    page_size = int(filters.get("page_size", 20))
    start = (page - 1) * page_size

    roles = set(frappe.get_roles(frappe.session.user))

    role_state_map = {
        "Trade Clerk": ["Pending"],
        "Trade Inspector": ["Approved by Clerk", "Inspection Done"],
        "Trade HOD": ["Inspection Done"],
    }

    if roles & set(role_state_map.keys()):
        states = list({
            state for role, role_states in role_state_map.items() 
            if role in roles for state in role_states
        })
        trade_license_condition = [["workflow_state", "in", states]]
    else:
        all_states = [s for states in role_state_map.values() for s in states]
        trade_license_condition = [["workflow_state", "in", all_states]]

    if filters.get("ulb", False):
        trade_license_condition.append(["ulb", "=", filters.get("ulb")])

    trade_license_records = frappe.get_list(
        "Trade License Application",
        filters=trade_license_condition,
        fields=["applicant_name", "name", "creation", "trade_type", "workflow_state"],
        order_by="creation desc",
        start=start,
        limit=page_size
    )

    # Prefetch trade type mapping (avoid N+1 queries)
    trade_types = {
        t.name: t.type for t in frappe.get_all("Trade Type", fields=["name", "type"])
    }

    for record in trade_license_records:
        record["full_name"] = (record.get("applicant_name") or "").strip()
        record["url"] = f"/app/trade-license-application/{record['name']}"
        record["trade_type"] = trade_types.get(record.get("trade_type"))
        if record["workflow_state"] != "Approved by HOD": 
            sla_days = (datetime.now() - get_datetime(record["creation"])).days
        else:
            sla_days = (get_datetime(record["modified"]) - get_datetime(record["creation"])).days # asumming modified > creation

        record["sla_status"] = "Breached" if sla_days > 30 else "Within SLA"
        # if record.get("sla_status", False):
        #     record.rowColor = get_css_clas_on_sla_status_map(record.get("sla_status"))

        record["sla_days"] = sla_days

    return trade_license_records


@frappe.whitelist()
def get_trade_license_action_items():
    roles = set(frappe.get_roles(frappe.session.user))
    role_state_map = {
        "Trade Clerk": ["Pending"],
        "Trade Inspector":["Approved by Clerk","Inspection Done"],
        "Trade HOD":["Inspection Done"],
    }
    
    trade_license_condition = []

    if roles & {"Trade Clerk", "Trade Inspector", "Trade HOD"}:
        # Build role-specific condition
        states = [
            state for role, role_states in role_state_map.items() 
            if role in roles for state in role_states
        ]
        trade_license_condition = [["workflow_state", "in", states]]
    else:
        # Admin or other roles see all states
        trade_license_condition = [["workflow_state", "in", sum(role_state_map.values(), [])]]

    def fetch_docs(doctype, conditions, fields):
        return frappe.get_list(
            doctype=doctype,
            filters=conditions,
            fields=fields,
            order_by="creation desc",
            limit=5
        )
    
    trade_license_records = fetch_docs(
        "Trade License Application",
        trade_license_condition,
        ["applicant_name", "name", "creation", "trade_type", "workflow_state"]
    )
    for record in trade_license_records:
        record["full_name"] = f"{record['applicant_name']}".strip()
        record["url"] = f"/app/trade-license-application/{record['name']}"
        record["trade_type"] = frappe.db.get_value("Trade Type",record.get("trade_type"),"type")
    return trade_license_records

# def fetch_dgs_pending_counts():
#     from collections import defaultdict

#     trade_license_names = frappe.get_list("Trade License Master", pluck="name")
#     if not trade_license_names:
#         return {"first": 0, "renewed": 0}

#     # Fetch all active, unsigned, undeleted certificates
#     certificates = frappe.get_all(
#         "Trade Certificate",
#         filters={
#             "parent": ["in", trade_license_names],
#             "certificate_status": "Active",
#             "digital_signature": 0,
#             "deleted": 0
#         },
#         fields=["name", "parent", "creation"]
#     )

#     parent_map = defaultdict(list)
#     for cert in certificates:
#         parent_map[cert["parent"]].append(cert)

#     first_count = 0
#     renewed_count = 0

#     for cert_list in parent_map.values():
#         if not cert_list:
#             continue
#         # Sort by creation date (or issue_date if available)
#         cert_list.sort(key=lambda x: x["creation"])
#         first_count += 1
#         renewed_count += len(cert_list) - 1

#     return {"first": first_count, "renewed": renewed_count}

def fetch_dgs_pending_counts():
    trade_license_names = frappe.get_list(
        "Trade License Master",
        pluck="name"
    )

    if not trade_license_names:
        return 0

    pending_count = frappe.db.count(
        "Trade Certificate",
        filters={
            "parent": ["in", trade_license_names],
            "certificate_status": "Active",
            "digital_signature": 0  # Digital signature not done
        }
    )
    return pending_count

def get_new_connection_count(group_by = None,ulb_list=None):
    group_by_condn = ""
    ulb_field = ""
    condn = ""

    if group_by:
        group_by_condn = f"GROUP BY {group_by}" 
        ulb_field = "ulb as ulb_city_code,"

    if ulb_list and len(ulb_list) > 0:
        ulb_str = "', '".join(ulb_list)
        condn = f"WHERE ulb IN ('{ulb_str}')"


    results = frappe.db.sql(
        f"""
        SELECT 
            {ulb_field}
            COUNT(*) as total,
            COUNT(CASE WHEN WC.workflow_state = 'Approved by HOD' THEN 1 END) AS approved,
            COUNT(CASE WHEN WC.workflow_state = 'Rejected by HOD' THEN 1 END) AS rejected,
            COUNT(CASE WHEN WC.workflow_state NOT IN ('Approved by HOD', 'Rejected by HOD') THEN 1 END) AS pending,
            AVG(
                    CASE 
                        WHEN WC.workflow_state NOT IN ('Approved by HOD', 'Rejected by HOD') 
                        THEN TIMESTAMPDIFF(DAY, WC.creation, NOW())
                        ELSE NULL
                    END
                ) AS avg_pending_days,
            SUM(
                    CASE 
                        WHEN WC.workflow_state NOT IN ('Approved by HOD', 'Rejected by HOD') 
                        AND TIMESTAMPDIFF(DAY, WC.creation, NOW()) > 30
                        THEN 1
                        ELSE 0
                    END
                ) AS pending_sla_breached_count,
            AVG(
                CASE 
                    WHEN WC.workflow_state = 'Approved by HOD' 
                    THEN TIMESTAMPDIFF(DAY, WC.creation, WC.modified)
                    ELSE NULL
                END
            ) AS avg_approval_days,
            SUM(
                CASE 
                    WHEN WC.workflow_state = 'Approved by HOD'
                    AND TIMESTAMPDIFF(DAY, WC.creation, WC.modified) > 30
                    THEN 1
                    ELSE 0
                END
                ) AS approved_sla_breached_count
        FROM `tabTrade License Application` WC {group_by_condn}
        """,
        as_dict=True,
    )

    if group_by:
        results = get_ulb_missing_data(results)

    return results
 