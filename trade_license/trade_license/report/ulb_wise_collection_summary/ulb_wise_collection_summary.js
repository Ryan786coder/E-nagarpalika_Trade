frappe.query_reports["ULB Wise Collection Summary"] = {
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
        },
        {
            "fieldname": "enp_type",
            "label": "System Type",
            "fieldtype": "Select",
            "options": "\nEnp2\nOverall"
        }
    ]
};
