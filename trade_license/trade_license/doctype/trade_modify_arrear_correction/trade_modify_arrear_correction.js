// Copyright (c) 2025, Pratik Mane and contributors
// For license information, please see license.txt

frappe.ui.form.on("Trade Modify Arrear Correction", {
	onload(frm) {
		if (!frm.is_new()) {
			frm.disable_form();
			frm.fields_dict.save_btn.$wrapper.hide();
		}
		if (frm.doc.application_number) {
            frm.trigger("application_number");
        }
		
	},
	refresh(frm) {
		frm.disable_save()
		frm.fields_dict.save_btn.$input.addClass('btn-primary btn-md px-5').removeClass("btn-xs btn-default");
		if (!frm.doc.registration_id && !frm.doc.application_number) {
			frappe.throw(__("Registration ID not found."));
		}

		frappe.run_serially([
			() =>	frm.set_df_property("trade_modi_delete_demand", "cannot_add_rows", true),
			() =>	frm.set_df_property("trade_modi_delete_credit", "cannot_add_rows", true),
			() =>	frm.set_df_property("trade_modi_delete_demand", "cannot_delete_rows", true),
			() =>	frm.set_df_property("trade_modi_delete_credit", "cannot_delete_rows", true),
			() =>	frm.fields_dict['demand_type'].grid.get_field('type_id').get_query = function (doc, cdt, cdn) {
					return {
						query: "trade_license.controllers.queries.get_demand_type_filter",
						filters: {
							active: 1
						}
					};
			}
		]);
		
	},

	registration_id: function (frm) {
		if (frm.doc.registration_id) {
			frm.call({
				method: "set_details",
				doc: frm.doc,
				freeze: true,
                freeze_message: __("Updating....."),
				callback: function (r) {
				}
			})
		}
	},
	application_number: function (frm) {
		frm.call({
			method: "set_application_details",
			doc: frm.doc,
			freeze: true,
			freeze_message: __("Updating....."),
			callback: function (r) {
			}
		})
	},

	create_credit: function (frm) {
		if (frm.doc.create_credit) {
			frm.set_value('create_demand', 0);
			frm.set_value('delete_demand', 0);
			frm.set_value('delete_credit', 0);

			frm.set_value('create_demand_year', '');
			frm.set_value('demand_type', '');
			frm.set_value('create_demand_amount', 0);

			frm.set_value('delete_demand_year', '');
			frm.set_value('trade_modi_delete_demand', '');
			frm.set_value('trade_modi_delete_credit', '');
		}
	},

	create_demand: function (frm) {
		if (frm.doc.create_demand) {
			frm.set_value('create_credit', 0);
			frm.set_value('delete_demand', 0);
			frm.set_value('delete_credit', 0);
			frm.set_value('credit_type', 0);

			frm.set_value('create_credit_year', '');
			frm.set_value('credit_receipt_date', '');
			frm.set_value('create_credit_rec_no', '');
			frm.set_value('total_amount', 0);

			frm.set_value('delete_demand_year', '');
			frm.set_value('trade_modi_delete_demand', '');
			frm.set_value('trade_modi_delete_credit', '');
		}
	},

	delete_demand: function (frm) {
		if (frm.doc.delete_demand) {
			frm.set_value('create_credit', 0);
			frm.set_value('create_demand', 0);
			frm.set_value('delete_credit', 0);
			frm.set_value('credit_type', '');

			frm.set_value('create_demand_year', '');
			frm.set_value('demand_type', '');
			frm.set_value('create_demand_amount', 0);

			frm.set_value('create_credit_year', '');
			frm.set_value('credit_receipt_date', '');
			frm.set_value('create_credit_rec_no', '');
			frm.set_value('total_amount', 0);

			frm.set_value('delete_demand_year', '')
			frm.set_value('trade_modi_delete_credit', '');
		}
	},

	delete_credit: function (frm) {
		if (frm.doc.delete_credit) {
			frm.set_value('create_credit', 0);
			frm.set_value('create_demand', 0);
			frm.set_value('delete_demand', 0);
			frm.set_value('credit_type', 0);
			frm.set_value('delete_demand', 0);

			frm.set_value('create_demand_year', '');
			frm.set_value('demand_type', '');
			frm.set_value('create_demand_amount', 0);

			frm.set_value('create_credit_year', '');
			frm.set_value('credit_receipt_date', '');
			frm.set_value('create_credit_rec_no', '');
			frm.set_value('total_amount', 0);

			frm.set_value('create_credit_year', '');
			frm.set_value('credit_receipt_date', '');
			frm.set_value('create_credit_rec_no', '');
			frm.set_value('total_amount', 0);

			frm.set_value('delete_demand_year', '')
			frm.set_value('trade_modi_delete_demand', '');
		}
	},

	delete_demand_year: function (frm) {
		frm.set_value('trade_modi_delete_demand', '');
		frm.set_value('trade_modi_delete_credit', '');

		if (frm.doc.delete_demand) {

			frm.call({
				method: "set_delete_demand_details",
				doc: frm.doc,
				freeze: true,
                freeze_message: __("Updating....."),
				callback: function (r) {
				}
			})
		}

		if (frm.doc.delete_credit) {
			frm.call({
				method: "set_delete_credit_details",
				doc: frm.doc,
				freeze: true,
                freeze_message: __("Updating....."),
				callback: function (r) {
				}
			})
		}
	},

	save_btn: function (frm) {
		if (frm.doc.application_number && (frm.doc.create_credit || frm.doc.delete_credit)) {
			trade_license.show_completion_dialog(
				__('Not Allowed'),
        __(`
            <div style="text-align: center;">
                <p style="margin: 0;">You cannot proceed with Create Credit or Delete Credit for Trade License Application.</p>
            </div>
        `),
        'Ok',
				// () => frappe.set_route('/app/trade-license')
				() => false
			);
		}
		frm.call({
			method: "modify_arear_corrections",
			doc: frm.doc,
			freeze: true,
            freeze_message: __("Updating....."),
			callback: function (r) {
				if (r.message) {
					trade_license.show_completion_dialog(
						__('Success'),
						__(`
							<div style="text-align: center;">
								<p style="margin: 0;">${__(r.message.message)}</p>
							</div>
						`),
						'Ok',
						() => frappe.set_route('/app/trade-license')
					);
				}
			}
		});
	},
});

frappe.ui.form.on("Trade Modify Collection", {
	amount: async function (frm) {
		frm.call({
			method: "credit_calculation_detail",
			doc: frm.doc,
			freeze: true,
            freeze_message: __("Updating....."),
		});
	},
})	

frappe.ui.form.on("Trade Modify Demand", {
	amount: async function (frm) {
		frm.call({
			method: "demand_calculation_detail",
			doc: frm.doc,
			freeze: true,
            freeze_message: __("Updating....."),
		});
	},
})	

