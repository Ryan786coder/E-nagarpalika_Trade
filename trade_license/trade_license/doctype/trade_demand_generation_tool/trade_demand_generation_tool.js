// Copyright (c) 2025, Pratik Mane and contributors
// For license information, please see license.txt

frappe.ui.form.on("Trade Demand Generation Tool", {
	refresh(frm) {
		frm.disable_save();
		frm.fields_dict.start_renewal.$input.addClass('btn-primary');
		// if (!frm.is_new()) {
		// 	frm.disable_form();
		// }
	},
	start_renewal(frm) {
		manauly_create_trade_demand(frm);
	}
});

function manauly_create_trade_demand(frm) {
	trade_license.show_confirmation_dialog(
		'Confirm Demand Creation',
		__('Are you sure you want to create demand for selected filters? This action cannot be undone.'),
		'Create',
		() => {
			trade_license.save_and_call(frm, "manauly_create_trade_demand").then(function (r) {
				if (r.message) {
					trade_license.show_completion_dialog(
						'Success',
						__('Demand Generation has been queued'),
						'Ok',
						() => frappe.set_route('app/trade-license')
					);
				}
			}).catch(function () {
				frappe.msgprint(__('Error saving document. Please try again.'));
			});
		}
	);
}