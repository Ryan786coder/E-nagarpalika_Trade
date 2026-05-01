// Copyright (c) 2025, Pratik Mane and contributors
// For license information, please see license.txt

frappe.query_reports["ULB Wise Application Summary"] = {
	"filters": [
        {
            "fieldname": "from_date",
            "label": "From Date",
            "fieldtype": "Date",
            "default": frappe.datetime.add_months(frappe.datetime.nowdate(), -1),
            "reqd": 1
        },
        {
            "fieldname": "to_date",
            "label": "To Date",
            "fieldtype": "Date",
            "default": frappe.datetime.nowdate(),
            "reqd": 1
        },
        {
            "fieldname": "ulb",
            "label": "ULB",
            "fieldtype": "Link",
            "options": "ULB"
        }
    ]
};
