// Copyright (c) 2025, Sadikur Rahman and contributors
// For license information, please see license.txt

frappe.ui.form.on("Trade NEFT Status", {
 	refresh(frm) {
        frm.disable_save();
		frm.page.set_title(__("NEFT/RTGS/DD Approval"));
		frm.set_df_property("payment_details", "cannot_add_rows", true);
		frm.set_df_property("payment_details", "cannot_delete_rows", true);
		get_neft_collection_details(frm);
 	},
 });

 function get_neft_collection_details(frm) {
	if(frm.is_new()) {
        if(frm.doc.payment_mode=="NEFT") {
            frm.call({
                method: "trade_license.trade_license.doctype.trade_neft_status.trade_neft_status.get_trade_neft_collection_details",
                args: {
                    neft_payment_details: frm.doc.payment_date,
                    owner: frm.doc.user_id,
                    neft_ref_number: frm.doc.reference_number,
                    registration_no: frm.doc.trade_registration_id
                },
                freeze: true,
                freeze_message: __("Fetching NEFT Collection Details..."),
                callback: function (r) {
                    if (r.message && r.message.length > 0) {
                        
                        load_payment_collection_details_table(frm, r.message);
                        render_action_buttons(frm);
                        initializeDownloadButton(frm);
                    }
                },
            });
        }else if (frm.doc.payment_mode=="RTGS") {
            frm.call({
                method: "trade_license.trade_license.doctype.trade_neft_status.trade_neft_status.get_trade_rtgs_collection_details",
                args: {
                    rtgs_payment_details: frm.doc.payment_date,
                    owner: frm.doc.user_id,
                    rtgs_ref_number: frm.doc.reference_number,
                    registration_no: frm.doc.trade_registration_id
                },
                freeze: true,
                freeze_message: __("Fetching RTGS Collection Details..."),
                callback: function (r) {
                    if (r.message && r.message.length > 0) {
                        
                        load_payment_collection_details_table(frm, r.message);
                        render_action_buttons(frm);
                        initializeDownloadButton(frm);
                    }
                },
            });
        }else{
            frm.call({
                method: "trade_license.trade_license.doctype.trade_neft_status.trade_neft_status.get_trade_dd_collection_details",
                args: {
                    dd_date: frm.doc.payment_date,
                    owner: frm.doc.user_id,
                    dd_number: frm.doc.reference_number,
                    registration_no: frm.doc.trade_registration_id
                },
                freeze: true,
                freeze_message: __("Fetching DD Collection Details..."),
                callback: function (r) {
                    if (r.message && r.message.length > 0) {
                        
                        load_payment_collection_details_table(frm, r.message);
                        render_action_buttons(frm);
                        initializeDownloadButton(frm);
                    }
                },
            });
        }
	}
}

function load_payment_collection_details_table(frm, data) {
	if (data && data.length > 0) {
		frm.clear_table("payment_details");

		data.forEach(detail => {
			let new_row = frm.add_child("payment_details");
            for (let key in detail) {
            	frappe.model.set_value(new_row.doctype, new_row.name, key, detail[key]);
			}
		});
		frm.refresh_field("payment_details");
	}
	else {
		frappe.msgprint(__("No Payment Collection Details Found"));
	}
}

function render_action_buttons(frm) {
	frm.set_df_property("button_html", "options", `
		<div style="margin-top: 10px; display: flex; justify-content: flex-end;">
			<button type="button" class="btn btn-primary btn-sm confirm-btn" style="margin-right: 10px;">${__('Confirm')} ${frm.doc.payment_mode}</button>
			<button type="button" class="btn btn-danger btn-sm reject-btn">${__('Reject')} ${frm.doc.payment_mode}</button>
		</div>`);

	frm.fields_dict.button_html.$wrapper.find(".confirm-btn").off("click").on("click", function () {
		if (!mandatory_validation_for_confirm(frm)) {
			return;
		}
		update_trade_collection_status(frm, "Confirm");
	});

	frm.fields_dict.button_html.$wrapper.find(".reject-btn").off("click").on("click", function () {
		if (!mandatory_validation_for_reject(frm)) {
			return;
		}
		update_trade_collection_status(frm, "Reject");
	});
}

function update_trade_collection_status(frm, action) {
	let selected_rows = frm.doc.payment_details.filter(row => row.__checked);

	if (selected_rows.length === 0) {
		frappe.msgprint({
			title: __("No Rows Selected"),
			message: __("Please select at least one row to proceed."),
			indicator: "red"
		});
		return;
	}

	trade_license.show_confirmation_dialog(
		`${action} ${frm.doc.payment_mode}`,
		__(`Are you sure you want to ${action} the selected ${frm.doc.payment_mode}? This action cannot be undone.`),
		'Confirm',
		() => {
            frm.save().then(function () {
				frappe.call({
					method: "trade_license.trade_license.doctype.trade_neft_status.trade_neft_status.update_neft_collection_status",
					args: {
						rows_data: selected_rows,
						action: action,
                        category: frm.doc.payment_mode
					},
					freeze: true,
					freeze_message: __("Updating Selected Payment..."),
					callback: function (r) {
						if (r.message === 'success') {
							trade_license.show_confirmation_dialog(
								`Update Successful`,
								__(`Selected payment have been successfully updated.`),
								'OK',
								() => {
									frappe.set_route('app/trade-neft-rtgs-dd-a');
								}
							);
						}
					},
					error: function (error) {
						// Handle unexpected errors during the server call
						frappe.msgprint(__('An unexpected error occurred. Please try again.'));
					}
				});
			}).catch(function () {
				// Show an error message if save fails
				frappe.msgprint(__('Error saving document. Please try again.'));
			});
		});
}

function mandatory_validation_for_reject(frm) {
	let selected_rows = frm.doc.payment_details.filter(row => row.__checked);

	for (let row of selected_rows) {
		if (!row.remark) {
			frappe.msgprint({
				title: __("Missing Information"),
				message: __("Token No./Rejection Remark is mandatory selected rows."),
				indicator: "red"
			});
			return false;
		}
	}
	return true;
}

function mandatory_validation_for_confirm(frm) {
	let selected_rows = frm.doc.payment_details.filter(row => row.__checked);

	for (let row of selected_rows) {
		if (!row.payment_clear_date) {
			frappe.msgprint({
				title: __("Missing Information"),
				message: __("Payment Clearance Date is mandatory selected rows."),
				indicator: "red"
			});
			return false;
		}
		if (!row.remark) {
			frappe.msgprint({
				title: __("Missing Information"),
				message: __("Token No./Rejection Remark is mandatory selected rows."),
				indicator: "red"
			});
			return false;
		}
	}
	return true;
}

function initializeDownloadButton(frm) {
    frm.fields_dict.download_button.$wrapper.html(`
        <div class="button-group" align="right">
            <button class="btn btn-default" id="download-excel">
                ${__('Download Excel')}
            </button>
        </div>
    `);

    frm.fields_dict.download_button.$wrapper.find('#download-excel').on('click', () => {
        open_url_post('/api/method/trade_license.trade_license.doctype.trade_neft_status.trade_neft_status.generate_file', {
            cheque_collections: JSON.stringify({
                payment_details: frm.doc.payment_details,
                category: frm.doc.payment_mode
            })
        });
    });
}

// clearance_date validation
frappe.ui.form.on("Trade NEFT Collection Details", {
	payment_clear_date: function (frm, cdt, cdn) {
		let row = locals[cdt][cdn];
		if (row.payment_clear_date && row.payment_date) {
			if (row.payment_clear_date < row.payment_date) {
				frappe.msgprint({
					title: __("Invalid Date"),
					message: __("Payment Clearance Date must be greater than Payment Date"),
					indicator: "red"
				});
				frappe.model.set_value(cdt, cdn, "payment_clear_date", null);
			}
		}
	}
});