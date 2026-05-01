# Copyright (c) 2025, Pratik Mane and contributors
# For license information, please see license.txt

import frappe


def execute(filters=None):
	columns = [
        {"label": "ULB", "fieldname": "ulb", "fieldtype": "Data", "width": 100},
        {"label": "ULB Name", "fieldname": "ulb_name", "fieldtype": "Data", "width": 250},
        {"label": "Division Name", "fieldname": "division_name", "fieldtype": "Data", "width": 250},
        {"label": "Pending", "fieldname": "pending", "fieldtype": "Int", "width": 120},
		{"label": "Returned", "fieldname": "returned", "fieldtype": "Int", "width": 120},
		{"label": "Resubmitted", "fieldname": "resubmitted", "fieldtype": "Int", "width": 120},
		{"label": "Approved by Clerk", "fieldname": "approved_by_clerk", "fieldtype": "Int", "width": 120},
		{"label": "Rejected by Clerk", "fieldname": "rejected_by_clerk", "fieldtype": "Int", "width": 120},
        {"label": "Inspectin Done", "fieldname": "inspection_done", "fieldtype": "Int", "width": 120},
        {"label": "Approved by HOD", "fieldname": "approved_by_hod", "fieldtype": "Int", "width": 120},
		{"label": "Rejected by HOD", "fieldname": "rejected_by_hod", "fieldtype": "Int", "width": 120},
		{"label": "Approved 7 days", "fieldname": "approved_by_hod_before_8_days", "fieldtype": "Int", "width": 120},
		{"label": "Approved 30 days", "fieldname": "approved_by_hod_before_30_days", "fieldtype": "Int", "width": 120},
		{"label": "Paid Applications", "fieldname": "paid_in_date_range", "fieldtype": "Int", "width": 120},
        {"label": "Total Applications", "fieldname": "total_applications", "fieldtype": "Int", "width": 120}
    ]
	license_conditions = "WHERE 1=1" 
	if filters.get("from_date") and filters.get("to_date"):
		license_conditions += " AND tla.creation BETWEEN %(from_date)s AND %(to_date)s"

	if filters.get("ulb"):
		license_conditions += " AND tla.ulb = %(ulb)s"
	
	query = f"""
        SELECT 
			tla.ulb,
			u.ulb_name,
			d.division_name,
			SUM(CASE WHEN tla.workflow_state = 'Pending' THEN 1 ELSE 0 END) AS `pending`,
			SUM(CASE WHEN tla.workflow_state = 'Returned' THEN 1 ELSE 0 END) AS `returned`,
			SUM(CASE WHEN tla.workflow_state = 'Resubmitted' THEN 1 ELSE 0 END) AS `resubmitted`,
			SUM(CASE WHEN tla.workflow_state = 'Approved by Clerk' THEN 1 ELSE 0 END) AS `approved_by_clerk`,
			SUM(CASE WHEN tla.workflow_state = 'Rejected by Clerk' THEN 1 ELSE 0 END) AS `rejected_by_clerk`,
			SUM(CASE WHEN tla.workflow_state = 'Inspection Done' THEN 1 ELSE 0 END) AS `inspection_done`,
			SUM(CASE WHEN tla.workflow_state = 'Approved by HOD' THEN 1 ELSE 0 END) AS `approved_by_hod`,
			SUM(CASE WHEN tla.workflow_state = 'Rejected by HOD' THEN 1 ELSE 0 END) AS `rejected_by_hod`,
			SUM(
				CASE
					WHEN tas.status = 'Approved by HOD'
					AND tas.creation < DATE_SUB(CURDATE(), INTERVAL 8 DAY)
					THEN 1 ELSE 0
				END
			) AS approved_by_hod_before_8_days,
			SUM(
				CASE
					WHEN tas.status = 'Approved by HOD'
					AND tas.creation < DATE_SUB(CURDATE(), INTERVAL 30 DAY)
					THEN 1 ELSE 0
				END
			) AS approved_by_hod_before_30_days,
			SUM(
				CASE 
					WHEN tla.paid = 1 
					AND tla.paid_date BETWEEN %(from_date)s AND %(to_date)s
					THEN 1 ELSE 0
				END
			) AS paid_in_date_range,
			COUNT(*) AS total_applications
		FROM `tabTrade License Application` tla
		LEFT JOIN `tabULB` u 
			ON u.ulb_code = tla.ulb
		LEFT JOIN `tabDivision` d
			ON d.name = u.division   -- assuming u.division stores division_id/name
		LEFT JOIN `tabTrade Application Status` tas
			ON tas.parent = tla.name 
		{license_conditions}
		GROUP BY tla.ulb, u.ulb_name, d.division_name
		ORDER BY tla.ulb;
    """

	data = frappe.db.sql(query.format(license_conditions=license_conditions), filters, as_dict=True)

    # Totals
	total_row = {
		"ulb": "Total",
		"ulb_name": "",
		"division_name": "",
		"pending": sum(d.get("pending", 0) for d in data),
		"returned": sum(d.get("returned", 0) for d in data),
		"resubmitted": sum(d.get("resubmitted", 0) for d in data),
		"approved_by_clerk": sum(d.get("approved_by_clerk", 0) for d in data),
		"rejected_by_clerk": sum(d.get("rejected_by_clerk", 0) for d in data),
		"inspection_done": sum(d.get("inspection_done", 0) for d in data),
		"approved_by_hod": sum(d.get("approved_by_hod", 0) for d in data),
		"rejected_by_hod": sum(d.get("rejected_by_hod", 0) for d in data),
		"approved_by_hod_before_8_days": sum(d.get("approved_by_hod_before_8_days", 0) for d in data),
		"approved_by_hod_before_30_days": sum(d.get("approved_by_hod_before_30_days", 0) for d in data),
		"total_applications": sum(d.get("total_applications", 0) for d in data)
	}

	data.append(total_row)
	return columns, data
