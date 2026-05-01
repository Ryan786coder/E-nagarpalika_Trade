// Copyright (c) 2025, Sadikur Rahman and contributors
// For license information, please see license.txt

frappe.ui.form.on("Trade Developer Tool", {
    refresh(frm) {
        /**let btn = frm.add_custom_button('Check Deleted Certificate', () => {
            if (!frm.doc.trade_license_no || !frm.doc.assessment_year || !frm.doc.receipt_no) {
                frappe.msgprint("Please fill all required fields first.");
                return;
            }

            frappe.call({
                method: "trade_license.trade_license.doctype.trade_developer_tool.trade_developer_tool.remove_certificate",
                args: {
                    license: frm.doc.trade_license_no,
                    year: frm.doc.assessment_year,
                    receipt_no: frm.doc.receipt_no
                },
                freeze: true,
                callback(r) {
                    if (r.message && r.message.success) {
                        frappe.msgprint("Certificate removed.");
                        frm.reload_doc();
                    } else {
                        frappe.msgprint("Failed to remove certificate.");
                    }
                }
            });
        });

        // Add 'btn-primary' class to the custom button
        $(btn).addClass('btn-primary');**/
    },
});

