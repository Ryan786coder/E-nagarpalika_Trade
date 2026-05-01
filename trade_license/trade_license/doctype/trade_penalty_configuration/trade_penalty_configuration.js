// Copyright (c) 2025, Pratik Mane and contributors
// For license information, please see license.txt

frappe.ui.form.on("Trade Penalty Configuration", {
	refresh(frm) {
        frm.set_query("penalty_account", function () {
            if (frm.doc.ulb) {    
                return {
                    filters: {
                        company: frm.doc.ulb
                    }
                };
            } 
        });
	},
});
