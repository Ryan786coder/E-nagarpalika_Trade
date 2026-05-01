// Copyright (c) 2025, Sadikur Rahman and contributors
// For license information, please see license.txt

frappe.ui.form.on("Trade All ULBs Demand Generation Tool", {
 	refresh(frm) {
        frm.disable_save();
		frm.fields_dict.generate.$input.addClass('btn-primary');
		property_tax.disable_form(frm);
 	},
    generate(frm) {
		generate_demand_for_ulbs(frm);
	},
 });

 function generate_demand_for_ulbs(frm) {
	sewerage_connection.show_confirmation_dialog(
		'Confirm Demand Generation',
		__('Are you sure you want to start demand generation for selected ulb? This action cannot be undone.'),
		'Start',
		() => {
			sewerage_connection.save_and_call(frm, "generate_demand_for_ulbs").then(function (r) {
				sewerage_connection.show_completion_dialog(
					'Success',
					__('Demand Generation has been queued'),
					'Ok',
					() => frappe.set_route('/app/trade-license')
				)
			})
		}
	)
}
