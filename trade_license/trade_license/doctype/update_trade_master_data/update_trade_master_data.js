// Copyright (c) 2025, Pratik Mane and contributors
// For license information, please see license.txt

frappe.ui.form.on("Update Trade Master Data", {

	onload: function (frm) {
        child_table_filters(frm);
		frappe.meta.get_docfield('Trade Joint Partner Details', 'otp', frm.doc.name).fieldstyle = 'background-color: #007bff; color: white; border: none;';
    },
	refresh(frm) {
		frm.fields_dict.add_additional_documents.$input.addClass('btn-primary btn-md').removeClass("btn-xs btn-default");
        frm.fields_dict.delete_additional_documents.$input.addClass('btn-danger btn-md').removeClass("btn-xs btn-default");

		frm.disable_save()
		frm.fields_dict.update_btn.$input.addClass('btn-primary btn-md px-5').removeClass("btn-xs btn-default");
		frappe.run_serially([
			// () => append_attachments(frm),
			() => child_table_filters(frm),
			() => field_validation(frm),
            () => trade_license.set_ward_filter(frm, "ward", "ulb"),
            () => trade_license.set_zone_filter(frm, "zone", "ulb"),
            () => trade_license.set_colony_filter(frm, "colony", "ulb"),
            () => trade_license.set_ward_filter(frm, "firm_ward", "ulb"),
            () => trade_license.set_zone_filter(frm, "firm_zone", "ulb"),
            () => trade_license.set_colony_filter(frm, "firm_colony", "ulb"),
            () => trade_license.validate_pincode(frm),
		]);
		frm.set_df_property("partner_details", "cannot_add_rows", true)
		frm.set_df_property("partner_details", "cannot_delete_rows", true)
		frm.set_df_property("up_upload_documents", "cannot_add_rows", true)
		frm.set_df_property("up_upload_documents", "cannot_delete_rows", true)


	},
	registration_id(frm) {
		if (!frm.doc.registration_id || !frm.doc.__islocal) {
			return
		}
		frappe.call({
			method: "set_connection_value",
			doc: frm.doc,
			freeze: true,
			freeze_message: __("Fetching trade connection data..."),
			callback: function (r) {
				frm.refresh_fields()
			}
		})
	},
	update_btn: function (frm) {
		sync_attachments(frm)
		frm.call({
			method: "update_applicant_master_data",
			doc: frm.doc,
			callback: function (r) {
				if (r.message) {
					trade_license.show_completion_dialog(
						__('Success'),
						__(`
							<div style="text-align: center;">
								<p style="margin: 0;">${__('Trade License Application Updated Successfully')}</p>
							</div>
						`),
						'Ok',
						() => frappe.set_route('/app/update-trade-master-data')
					);
				}
			}
		});
	},
	joint_partner_name_if_any: function (frm) {
		let selected_value = frm.doc.joint_partner_name_if_any;

		if (selected_value && selected_value !== "N/A") {
			let num_rows = parseInt(selected_value) || 0; // Convert to number
			frm.clear_table("partner_details"); // Clear existing entries

			for (let i = 0; i < num_rows; i++) {
				let child = frm.add_child("partner_details");
			}

			frm.refresh_field("partner_details"); // Refresh child table
		} else {
			frm.clear_table("partner_details"); // Clear table if 'N/A' is selected
			frm.refresh_field("partner_details");
		}
	},
	
	add_additional_documents: function(frm) {
		let dialog = new frappe.ui.Dialog({
			title: __("Additional Documents Required"),
			fields: [
				{
					fieldtype: 'Link',
					label: 'Document',
					fieldname: 'document',
					options: "Uploadable Documents",
					get_query: () => {
						return {
							query: 'trade_license.controllers.queries.append_additional_document_attachment_configuration',
						};
					}
				},
				{
					fieldtype: 'Column Break'
				},
				{
					fieldtype: 'Attach',
					label: 'Attachment',
					fieldname: 'attachment',
					reqd: 1
				}
			],
			primary_action_label: __("Submit"),
			primary_action(values) {
				if (!values.document || !values.attachment) {
					frappe.msgprint(__("Please fill all required fields."));
					return;
				}
	
				const exists = frm.doc.up_upload_documents?.some(doc => doc.documents === values.document);
	
				if (exists) {
					frappe.msgprint(__("This document already exists in the list."));
					return;
				}
				const additional_doc = frm.add_child('up_upload_documents');
				additional_doc.documents = values.document;
				additional_doc.gov_id = values.document;
				additional_doc.attachment = values.attachment;
	
				frm.refresh_field('up_upload_documents');
				dialog.hide();
			}
		});
	
		dialog.show();
	},
	
	delete_additional_documents: function(frm) {
        const selected_rows = frm.fields_dict.up_upload_documents.grid.get_selected_children();    
        if (!selected_rows.length) {
            frappe.msgprint(__("Please select at least one document to delete."));
            return;
        }
        const deletable_rows = selected_rows.filter(row => !row.mandatory);
        if (!deletable_rows.length) {
            frappe.msgprint(__("Selected documents are mandatory and cannot be deleted."));
            return;
        }
        deletable_rows.forEach(row => {
            frm.get_field("up_upload_documents").grid.grid_rows_by_docname[row.name].remove();
        }); 
        frm.refresh_field("up_upload_documents");
        frappe.msgprint(__("Selected non-mandatory documents have been deleted."));
    },
});

frappe.ui.form.on("Trade Item", {
	item_code: function (frm, cdt, cdn) {
		item_calculations(frm)
	},
	rate: function (frm, cdt, cdn) {
		item_calculations(frm)
	},
	quantity: function (frm, cdt, cdn) {
		item_calculations(frm);
	},
	trade_items_remove: function (frm) {
		item_calculations(frm)
	}
});

frappe.ui.form.on("fees and value tables", {
	year: function (frm, cdt, cdn) {
		item_amount_calculations(frm)
	},
	penalty: function (frm, cdt, cdn) {
		item_amount_calculations(frm)
	},
	credit_amount: function (frm, cdt, cdn) {
		item_amount_calculations(frm)
	}
});

function item_calculations(frm) {
	frm.call({
		method: "item_calculation_detail_for_missing",
		doc: frm.doc
	});
}

function item_amount_calculations(frm) {
	frm.call({
		method: "item_amount_calculation",
		doc: frm.doc
	});
}

function field_validation(frm) {
	frm.fields_dict.email.$wrapper.on('focusout', function () {
		trade_license.validate_email(frm);
	});
	frm.fields_dict.mobile.$wrapper.on('focusout', function () {
		trade_license.validate_mobile(frm);
	});
	frm.fields_dict.pin_code.$wrapper.on('focusout', function () {
		trade_license.validate_pincode(frm);
	});
}

function child_table_filters(frm) {
	frm.fields_dict['trade_items'].grid.get_field('item_code').get_query = function (doc, cdt, cdn) {
		return {
			query: "trade_license.controllers.queries.get_ulb_wise_items",
			filters: {
				ulb: frm.doc.ulb,
				trade_type: frm.doc.trade_type,
				application_date: frm.doc.date_of_application
			}
		};
	};
	frm.fields_dict.up_upload_documents.grid.get_field('gov_id').get_query = function () {
		return {
			filters: {
				"active": 1
			}
		}
	}
}

// function append_attachments(frm) {
// 	frm.call({
// 		method: "append_attachment_configuration",
// 		doc: frm.doc
// 	});
// }
function sync_attachments(frm) {
	frappe.call({
		method: 'trade_license.trade_license.doctype.trade_license_application.trade_license_application.update_file_attachments',
		args: {
			doc: frm.doc
		}
	});
}