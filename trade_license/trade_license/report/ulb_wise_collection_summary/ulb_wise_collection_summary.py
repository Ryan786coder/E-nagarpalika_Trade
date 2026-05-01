import frappe

def execute(filters=None):
    columns = [
        {"label": "ULB", "fieldname": "ulb", "fieldtype": "Data", "width": 100},
        {"label": "ULB Name", "fieldname": "ulb_name", "fieldtype": "Data", "width": 250},
        {"label": "Division Name", "fieldname": "division_name", "fieldtype": "Data", "width": 250},
        {"label": "Cash", "fieldname": "cash", "fieldtype": "Currency", "width": 150},
        {"label": "Cheque", "fieldname": "cheque", "fieldtype": "Currency", "width": 150},
        {"label": "POS", "fieldname": "pos", "fieldtype": "Currency", "width": 150},
        {"label": "NetBanking", "fieldname": "netbanking", "fieldtype": "Currency", "width": 150},
        {"label": "Total Amount", "fieldname": "totalamount", "fieldtype": "Currency", "width": 200},
        {"label": "Transaction Count", "fieldname": "transactioncounts", "fieldtype": "Int", "width": 120}
    ]

    collection_conditions = """
        Where tc.deleted = 0
        AND tc.collection_status = 'Completed'
    """
    
    if filters.get("enp_type")== "Enp2":
        collection_conditions += " AND DATE(tc.posting_date) BETWEEN %(from_date)s AND %(to_date)s"
    if filters.get("enp_type")== "Overall":
        collection_conditions += " AND DATE(tc.creation) BETWEEN %(from_date)s AND %(to_date)s"
    if filters.get("ulb"):
        collection_conditions += " AND tlm.ulb = %(ulb)s"


    query = f"""
        SELECT 
            tc.ulb, 
            u.ulb_name,
            d.division_name,
            SUM(CASE WHEN tc.payment_mode = 'Cash' THEN tc.total_paid ELSE 0 END) AS cash,
            SUM(CASE WHEN tc.payment_mode = 'Cheque' THEN tc.total_paid ELSE 0 END) AS cheque,
            SUM(CASE WHEN tc.payment_mode = 'POS' THEN tc.total_paid ELSE 0 END) AS pos,
            SUM(CASE WHEN tc.payment_mode = 'NetBanking' THEN tc.total_paid ELSE 0 END) AS netbanking,
            SUM(tc.total_paid) AS totalamount,
            COUNT(tc.name) AS transactioncounts
        FROM `tabTrade Collection` tc
        LEFT JOIN `tabULB` u 
            ON u.ulb_code = tc.ulb
        LEFT JOIN `tabDivision` d
            ON d.name = u.division
        INNER JOIN `tabTrade License Master` tlm
            ON tlm.name = tc.registration_no
        {collection_conditions}
        GROUP BY tc.ulb, u.ulb_name
        ORDER BY tc.ulb;
    """
#     query = f"""
#         SELECT 
#     c.ulb,
#     c.ulb_name,
#     c.cash,
#     c.cheque,
#     c.pos,
#     c.netbanking,
#     c.totalamount,
#     c.transactioncounts

# FROM (
#     SELECT 
#         ulb, ulb_name,
#         SUM(CASE WHEN payment_mode = 'Cash' THEN total_paid ELSE 0 END) AS cash,
#         SUM(CASE WHEN payment_mode = 'Cheque' THEN total_paid ELSE 0 END) AS cheque,
#         SUM(CASE WHEN payment_mode = 'POS' THEN total_paid ELSE 0 END) AS pos,
#         SUM(CASE WHEN payment_mode = 'NetBanking' THEN total_paid ELSE 0 END) AS netbanking,
#         SUM(total_paid) AS totalamount,
#         COUNT(*) AS transactioncounts
#     FROM `tabTrade Collection`
#     {collection_conditions}
#     GROUP BY ulb, ulb_name
# ) AS c

# ORDER BY c.ulb;
#     """

    data = frappe.db.sql(query, filters, as_dict=True)

    # Totals
    total_row = {
        "ulb": "Total",
        "cash": sum(d.get("cash", 0) for d in data),
        "cheque": sum(d.get("cheque", 0) for d in data),
        "pos": sum(d.get("pos", 0) for d in data),
        "netbanking": sum(d.get("netbanking", 0) for d in data),
        "totalamount": sum(d.get("totalamount", 0) for d in data),
        "transactioncounts": sum(d.get("transactioncounts", 0) for d in data)
    }

    data.append(total_row)
    return columns, data
