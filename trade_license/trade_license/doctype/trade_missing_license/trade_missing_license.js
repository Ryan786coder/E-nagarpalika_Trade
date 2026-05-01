// Copyright (c) 2025, Pratik Mane and contributors
// For license information, please see license.txt

frappe.ui.form.on("Trade Missing License", {
    onload: function (frm) {
        child_table_filters(frm);
        frappe.meta.get_docfield('Trade Joint Partner Details', 'otp', frm.doc.name).fieldstyle = 'background-color: #007bff; color: white; border: none;';
        append_attachments(frm);
    },
    refresh: function (frm) {

        frm.fields_dict.add_additional_documents.$input.addClass('btn-primary btn-md').removeClass("btn-xs btn-default");
        frm.fields_dict.delete_additional_documents.$input.addClass('btn-danger btn-md').removeClass("btn-xs btn-default");
        frappe.run_serially([
  
            () => trade_license.openGhumastaIdDialogButton(frm),
            () => append_attachments(frm),
            () => child_table_filters(frm),
            () => field_validation(frm),
            () => trade_license.set_ward_filter(frm, "ward", "ulb"),
            () => trade_license.set_zone_filter(frm, "zone", "ulb"),
            () => trade_license.set_colony_filter(frm, "colony", "ulb"),
            () => trade_license.set_ward_filter(frm, "firm_ward", "ulb"),
            () => trade_license.set_zone_filter(frm, "firm_zone", "ulb"),
            () => trade_license.set_colony_filter(frm, "firm_colony", "ulb"),
            () => trade_license.validate_pincode(frm),
            () => frm.set_df_property("application_status", "cannot_add_rows", true),
            () => frm.set_df_property("application_status", "cannot_delete_rows", true),
            () => disable_form(frm),
        ]);

        frm.set_df_property("partner_details", "cannot_add_rows", true)
        frm.set_df_property("partner_details", "cannot_delete_rows", true)
        frm.set_df_property("upload_documents", "cannot_add_rows", true)
        frm.set_df_property("upload_documents", "cannot_delete_rows", true)

        if(frappe.session.user!="Administrator" && frm.is_new()) {
		frappe.call({
		  method: 'frappe.client.get_value',
		  args: {
		  'doctype': 'User Permission',
		  'filters': {'user': frappe.session.user, 'allow': "ULB"},
		  'fieldname': [
			'for_value'
		  ]
		  },
		  callback: function(r) {
		  if (!r.exc) {
			frm.set_value("ulb",r.message.for_value);
            frm.refresh_field("ulb");
		  }
		  }
		  });
	  }
    },

    firm_type: function (frm) {
        frappe.db.get_value("Type of firms",{ "firm_type_id": frm.doc.firm_type}, "is_other_firm_type").then(response => {
        const is_firm_other = response.message.is_other_firm_type;
        
        if (is_firm_other === 1){
            frm.set_df_property('other_firm_type', 'hidden', 0);
        }
        else {
        frm.set_df_property('other_firm_type', 'hidden', 1);
        }
    });
    },

    ulb: function (frm) {
        frm.call({
            method: "set_details",
            doc: frm.doc,
            callback: function (r) {
                set_firm_type_filter(frm)
            }
        })
    },

    trade_firm_type:  function (frm) {
        frm.call({
            method: "set_firm_rate_data",
            doc: frm.doc,
            callback: function (r) {
                firm_calculations(frm)
            }
        })
    },

    firm_size_in_sq_feet: function(frm){
        firm_calculations(frm)
    },

    async ward(frm) {
        let zone = (await frappe.db.get_value("ULB Ward Zone Mapping",
            { "ulb_city_code": frm.doc.ulb, "ward": frm.doc.ward }, "zone")).message
            .zone;
        frm.set_value("zone", zone);

        if (zone) {
            frm.set_df_property('zone', 'read_only', 1);
        } else {
            frm.set_df_property('zone', 'read_only', 0);
        }
    },

    async firm_ward(frm) {
        let firm_zone = (await frappe.db.get_value("ULB Ward Zone Mapping",
            { "ulb_city_code": frm.doc.ulb, "ward": frm.doc.firm_ward }, "zone")).message
            .zone;
        frm.set_value("firm_zone", firm_zone);
        
        if (!firm_zone) {
            frm.set_df_property('firm_zone', 'read_only', 0);
        }
    },

    async colony(frm) {
        if (frm.doc.colony !== "Others") {
            const filters = {
                ulb_city_code: frm.doc.ulb,
                colony: frm.doc.colony,
            };
            const pincode = await frappe.db.get_value("ULB Ward Zone Mapping", filters, [
                "pincode"
            ]).message.pincode;
            if (pincode) {
                frm.set_value("pin_code", pincode);
            }
        }
    },

    async firm_colony(frm) {
        if (frm.doc.colony !== "Others") {
            const filters = {
                ulb_city_code: frm.doc.ulb,
                colony: frm.doc.firm_colony,
            };
            const pincode = await frappe.db.get_value("ULB Ward Zone Mapping", filters, [
                "pincode"
            ]).message.pincode;
            if (pincode) {
                frm.set_value("firm_pin_code", pincode);
            }
        }
    },

    firm_details_same_as_general_details: function (frm) {
        frm.call({
            method: "set_details_firm_details_same_as_general_details",
            doc: frm.doc,
            callback: function (r) {

            }
        })
    },

    validate: function (frm) {
        trade_license.validate_mobile(frm);
        trade_license.validate_email(frm);
        trade_license.validate_pincode(frm);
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
    
    delete_additional_documents: function(frm) {
        const selected_rows = frm.fields_dict.upload_documents.grid.get_selected_children();    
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
            frm.get_field("upload_documents").grid.grid_rows_by_docname[row.name].remove();
        }); 
        frm.refresh_field("upload_documents");
        frappe.msgprint(__("Selected non-mandatory documents have been deleted."));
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

            const exists = frm.doc.upload_documents?.some(doc => doc.documents === values.document);

            if (exists) {
                frappe.msgprint(__("This document already exists in the list."));
                return;
            }
            const additional_doc = frm.add_child('upload_documents');
            additional_doc.documents = values.document;
            additional_doc.gov_id = values.document;
            additional_doc.attachment = values.attachment;

            frm.refresh_field('upload_documents');
            dialog.hide();
        }
    });

    dialog.show();
}

,   

    after_save: function (frm) {
        
        if (frm.doc.registration_number) {
            
            show_success_message(
                __('Success'),
                __(`
                <div style="text-align: center;">
                    <p style="margin: 0;">${__('Trade License Created Successfully')}</p>
                    <div style="font-size: 1.2rem; font-weight: bold; margin: 10px 0;">
                         ${frm.doc.registration_number}
                    </div>
                    <p style="margin: 0;">${__('Please Save this ID for future reference!')}</p>
                </div>
            `),
                'Ok',
                function () {
                    frappe.set_route('/app/trade-license');
                }
            );
        }
    }
});


function show_success_message(title, message, action_label, callback) {

    let dialog = new frappe.ui.Dialog({
        title: __(title),
        static: true,
        fields: [{
            fieldtype: 'HTML',
            options: __(message)
        }],
        primary_action_label: __(action_label),
        primary_action: function () {
            callback();
            dialog.hide();
        }
    });
    dialog.show();
}

function disable_form(frm) {
    var invalid_states = ['Pending', 'Approved by Clerk', 'Inspection Done', 'Approved by Inspector', 'Approved by HOD']
    if (invalid_states.includes(frm.doc.workflow_state)) {
        if (!frm.doc.__islocal) {
            frm.disable_form();
        }
    }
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

    frm.fields_dict.upload_documents.grid.get_field('gov_id').get_query = function () {
        return {
            filters: {
                "active": 1
            }
        }
    }
    
}

function field_validation(frm) {
    frm.fields_dict.ulb.$wrapper.on('focusout', function () {
        frm.trigger("ulb");
    });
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


function append_attachments(frm) {
    if (frm.is_new() && frm.doc.upload_documents.length < 1) {
        frm.call({
            method: "append_attachment_configuration",
            doc: frm.doc
        });
    }
}

function item_calculations(frm) {
    frm.call({
        method: "item_calculation_detail",
        doc: frm.doc
    });
}

function firm_calculations(frm) {
    frm.call({
        method: "firm_calculat_amount",
        doc: frm.doc
    });
}

async function get_trade_itemPrice(item_code) {
    try {
        let response = await frappe.db.get_value("Trade Item Price", { 'item_code': item_code }, ['quantity', 'rate', 'service_charge']);
        return response.message;
    } catch (error) {
        console.error("Error fetching trade item price:", error);
        return null;
    }
}


frappe.ui.form.on("Trade Item", {
    item_code: async function (frm, cdt, cdn) {
        item_calculations(frm);
    },
    rate: async function (frm, cdt, cdn) {
        item_calculations(frm)
    },
    quantity: async function (frm, cdt, cdn) {
        item_calculations(frm);
    },
    trade_items_remove: function (frm) {
        item_calculations(frm)
    }
});


function attachment_event(dialog, frm) {
    const attachment_object = []
    dialog.$wrapper.find('attachment_button').addClass('btn-primary').on('click', function () {
        new frappe.ui.FileUploader({
            doctype: frm.doctype,
            docname: frm.name,
            on_success(file_doc) {
                let attachment_object = dialog.get_value('attachment_obj')
                    ? JSON.parse(dialog.get_value('attachment_obj'))
                    : [];

                attachment_object.push({
                    file_name: file_doc.file_name,
                    file_url: file_doc.file_url
                });
                dialog.set_value('attachment_obj', JSON.stringify(attachment_object));
            }
        });
    });
}

function render_attachments(dialog) {
    let attachment_object = dialog.get_value('attachment_obj')
        ? JSON.parse(dialog.get_value('attachment_obj'))
        : [];
    let html_content = `<div class="attachments-container">`;
    attachment_object.forEach((attachment, index) => {
        html_content += `
        <div class="attachment-row">
            <a href="${attachment.file_url}" target="_blank" class="attachment-link">${attachment.file_name}</a>
            <button class="btn btn-sm btn-danger delete-attachment-btn" data-index="${index}" style="border-radius: 50%; width: 20px; height: 20px; display: flex; align-items: center; justify-content: center; padding: 0; font-size: 12px; line-height: 1;">
                X
            </button>
        </div>`;
    });
    html_content += `</div>`;

    dialog.fields_dict.attachment_html.$wrapper.html(html_content);
    dialog.fields_dict.attachment_html.$wrapper.off('click', '.delete-attachment-btn');


    dialog.fields_dict.attachment_html.$wrapper.on('click', '.delete-attachment-btn', function () {
        let attachment_index = $(this).data('index');
        attachment_object.splice(attachment_index, 1);
        dialog.set_value('attachment_obj', JSON.stringify(attachment_object));

        render_attachments(dialog);
    });
}

frappe.ui.form.on('Trade Joint Partner Details', {
    otp(frm, cdt, cdn) {
        let row = locals[cdt][cdn];
        frm.call({
            method: "join_patner_otp_validation",
            doc: frm.doc,
            args: {
                row: row
            },
            callback: function (r) {
                if (r.message) {
                    trade_license.generate_otp(frm, row.mobile);
                    message = "Enter the OTP sent to your partner's mobile number to verify it."
                    let dialog = new frappe.ui.Dialog({
                        title: __("OTP Verification"),
                        static: true,
                        fields: [{
                            fieldtype: 'HTML',
                            options: __(message)
                        },
                        {
                            label: __('OTP'),
                            fieldname: 'otp',
                            fieldtype: 'Data'
                        },
                        {
                            fieldname: 'error_message',
                            fieldtype: 'HTML',
                            options: '',
                            hidden: 1
                        }
                        ],
                        primary_action_label: __("Submit"),
                        primary_action: async function (values) {
                            const submitBtn = dialog.get_primary_btn();
                            submitBtn.prop("disabled", true);
                            const otp_status = await trade_license.verify_partners_otp(row, values.otp, row.mobile, dialog);
                            if (otp_status === true) {
                                row.mobile_verified = 1;
                                refresh_field("partner_details");
                            }
                            else if (otp_status === false) {
                                submitBtn.prop("disabled", false);
                            }
                        },
                        secondary_action_label: __("Close"),
                        secondary_action: function () {
                            dialog.hide();
                        }
                    });
                    dialog.show();
                }
            }
        });
    }
});

function set_firm_type_filter(frm) {
    frm.set_query("trade_firm_type", (doc) => {
      return {
        query: "trade_license.controllers.queries.set_firm_type_data",
        filters: {
          ulb: frm.doc.ulb,
        },
      };
    });
  }