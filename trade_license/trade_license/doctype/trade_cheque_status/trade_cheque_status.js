// Copyright (c) 2025, Pratik Mane and contributors
// For license information, please see license.txt

frappe.ui.form.on("Trade Cheque Status", {
	refresh(frm) {
		frm.disable_save();
		frm.page.set_title(__("Cheque Approval"));
		frm.set_df_property("cheque_collection_details", "cannot_add_rows", true);
		frm.set_df_property("cheque_collection_details", "cannot_delete_rows", true);
		get_cheque_collection_details(frm);
	},
});

function get_cheque_collection_details(frm) {
	if(frm.is_new()) {
		frm.call({
			method: "trade_license.trade_license.doctype.trade_cheque_status.trade_cheque_status.get_trade_cheque_collection_details",
			args: {
				cheque_date: frm.doc.cheque_reference_date,
				user_id: frm.doc.user_id,
				cheque_no: frm.doc.cheque_reference_number,
				registration_no: frm.doc.registration_number
			},
			freeze: true,
			freeze_message: __("Fetching Cheque Collection Details..."),
			callback: function (r) {
				if (r.message && r.message.length > 0) {
                    
					load_cheque_collection_details_table(frm, r.message);
					render_action_buttons(frm);
					initializeDownloadButton(frm);
				}
			},
		});
	}
}

function load_cheque_collection_details_table(frm, data) {
	if (data && data.length > 0) {
		frm.clear_table("cheque_collection_details");

		data.forEach(detail => {
			let new_row = frm.add_child("cheque_collection_details");
            for (let key in detail) {
            	frappe.model.set_value(new_row.doctype, new_row.name, key, detail[key]);
			}
		});
		frm.refresh_field("cheque_collection_details");
	}
	else {
		frappe.msgprint(__("No Cheque Collection Details Found"));
	}
}

function render_action_buttons(frm) {
	frm.set_df_property("button_html", "options", `
		<div style="margin-top: 10px; display: flex; justify-content: flex-end;">
			<button type="button" class="btn btn-primary btn-sm confirm-btn" style="margin-right: 10px;">${__('Confirm Cheque')}</button>
			<button type="button" class="btn btn-danger btn-sm reject-btn">${__('Reject Cheque')}</button>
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
	let selected_rows = frm.doc.cheque_collection_details.filter(row => row.__checked);

	if (selected_rows.length === 0) {
		frappe.msgprint({
			title: __("No Rows Selected"),
			message: __("Please select at least one row to proceed."),
			indicator: "red"
		});
		return;
	}

	trade_license.show_confirmation_dialog(
		`${action} Cheque`,
		__(`Are you sure you want to ${action} the selected cheques? This action cannot be undone.`),
		'Confirm',
		() => {
            frm.save().then(function () {
				frappe.call({
					method: "trade_license.trade_license.doctype.trade_cheque_status.trade_cheque_status.update_cheque_collection_status",
					args: {
						rows_data: selected_rows,
						action: action
					},
					freeze: true,
					freeze_message: __("Updating Selected Cheques..."),
					callback: function (r) {
						if (r.message === 'success') {
							trade_license.show_confirmation_dialog(
								`Update Successful`,
								__(`Selected cheques have been successfully updated.`),
								'OK',
								() => {
									frappe.set_route('app/tl-cheque-payment-status');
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
	let selected_rows = frm.doc.cheque_collection_details.filter(row => row.__checked);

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
	let selected_rows = frm.doc.cheque_collection_details.filter(row => row.__checked);

	for (let row of selected_rows) {
		if (!row.cheque_clearance_date) {
			frappe.msgprint({
				title: __("Missing Information"),
				message: __("Cheque Clearance Date is mandatory selected rows."),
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
        open_url_post('/api/method/trade_license.trade_license.doctype.trade_cheque_status.trade_cheque_status.generate_file', {
            cheque_collections: JSON.stringify({
                cheque_collection_details: frm.doc.cheque_collection_details
            })
        });
    });
}

// cheque_clearance_date validation
frappe.ui.form.on("Cheque Collection Details", {
	cheque_clearance_date: function (frm, cdt, cdn) {
		let row = locals[cdt][cdn];
		if (row.cheque_clearance_date && row.cheque_reference_date) {
			if (row.cheque_clearance_date < row.cheque_reference_date) {
				frappe.msgprint({
					title: __("Invalid Date"),
					message: __("Cheque Clearance Date must be greater than Cheque Reference Date"),
					indicator: "red"
				});
				frappe.model.set_value(cdt, cdn, "cheque_clearance_date", null);
			}
		}
	}
});