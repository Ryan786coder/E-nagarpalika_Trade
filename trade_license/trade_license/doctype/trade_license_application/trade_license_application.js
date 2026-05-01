// Copyright (c) 2024, pranjal and contributors
// For license information, please see license.txt
frappe.ui.form.on("Trade License Application", {
    onload: function (frm) {
        child_table_filters(frm);
        button_html_fields(frm);
        frappe.meta.get_docfield('Trade Joint Partner Details', 'otp', frm.doc.name).fieldstyle = 'background-color: #007bff; color: white; border: none;';
        append_attachments(frm);
    },
    refresh: function (frm) {

        frm.fields_dict.add_additional_documents.$input.addClass('btn-primary btn-md').removeClass("btn-xs btn-default");
        frm.fields_dict.delete_additional_documents.$input.addClass('btn-danger btn-md').removeClass("btn-xs btn-default");
        frappe.run_serially([
            () => confirmation_dialog_box(frm),
            () => trade_license.openGhumastaIdDialogButton(frm),
            () => trade_license.openSamagraIdDialogTrade(frm),
            () => propertyIdDialogTrade(frm),
            () => append_attachments(frm),
            () => child_table_filters(frm),
            () => field_validation(frm),
            () => apply_ulb_based_filters(frm),
            () => trade_license.set_ward_filter(frm, "firm_ward", "ulb"),
            () => trade_license.set_zone_filter(frm, "firm_zone", "ulb"),
            () => trade_license.set_colony_filter(frm, "firm_colony", "ulb"),
            () => trade_license.validate_pincode(frm),
            () => frm.set_df_property("application_status", "cannot_add_rows", true),
            () => frm.set_df_property("application_status", "cannot_delete_rows", true),
            () => add_custom_button_sync_attachments(frm),
            () => disable_form(frm),
            () => aadharIdDialogTrade(frm)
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
    

    onload_post_render: function (frm) {
     if (!frm.is_new()) { 
        cit_role = 0;

        item_codes = []

        if (frappe.user.has_role('Trade Clerk')) {
            cit_role = 1; 
        }else{
            cit_role = 0;
        }
        
        
        frappe.call({
                method: "trade_license.trade_license.doctype.trade_license_application.trade_license_application.get_item_codes", 
                args :{
                    ulb: frm.doc.ulb,
                    trade_type: frm.doc.trade_type,
                    application_date: frm.doc.date_of_application
                },
                callback: function(response) {
                    item_codes = response.message;
                    open_application_details_model(frm,cit_role,item_codes);
        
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

    applicant_ulb: function(frm) {
        apply_ulb_based_filters(frm)
    },

    async ward(frm) {
        frm.call({
            method: "set_ward_zone",
            doc: frm.doc,
            callback: function (r) {
                if (r.message) {
                    frm.set_value("zone", r.message);
                    frm.set_df_property('zone', 'read_only', 1);
                } else {
                    frm.set_df_property('zone', 'read_only', 0);
                }
            }
        });
    },
    
    async firm_ward(frm) {
        frm.call({
            method: "set_ward_zone",
            doc: frm.doc,
            args: { type: "firm" },
            callback: function (r) {
                if (r.message) {
                    frm.set_value("firm_zone", r.message);
                    frm.set_df_property('firm_zone', 'read_only', 1);
                } else {
                    frm.set_df_property('firm_zone', 'read_only', 0);
                }
            }
        });
    },

    async colony(frm) {
        if (frm.doc.colony !== "Others") {
            const filters = {
                ulb_city_code: frm.doc.applicant_ulb,
                colony: frm.doc.colony,
            };
            try {
                const r = await frappe.db.get_value(
                    "ULB Ward Zone Mapping",
                    filters,
                    ["pincode"]
                );
    
                if (r && r.message && r.message.pincode) {
                    frm.set_value("pin_code", r.message.pincode);
                } else {
                    console.warn("No pincode found for filters:", filters);
                }
            } catch (err) {
                console.error("Error fetching pincode:", err);
            }
        }
    },

    async firm_colony(frm) {
        if (frm.doc.firm_colony && frm.doc.firm_colony !== "Others") {
            const { message } = await frappe.db.get_value(
                "ULB Ward Zone Mapping",
                { ulb_city_code: frm.doc.ulb, colony: frm.doc.firm_colony },
                ["pincode"]
            );
            if (message?.pincode) {
                frm.set_value("firm_pin_code", message.pincode);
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
        if (frm.doc.name) {
            show_success_message(
                __('Success'),
                __(`
                <div style="text-align: center;">
                    <p style="margin: 0;">${__('Trade License Application Created Successfully')}</p>
                    <div style="font-size: 1.2rem; font-weight: bold; margin: 10px 0;">
                         ${frm.doc.name}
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

function button_html_fields(frm) {
    if (!frm.is_new()) { // Only show for saved docs
        
        frm.add_custom_button(__('Send WhatsApp'), function() {
            frappe.msgprint('This will send a WhatsApp message!');
            // You can also call a server method here
            // frappe.call({
            //     method: 'your_app.api.send_whatsapp',
            //     args: { docname: frm.doc.name },
            //     callback: function(r) {
            //         frappe.msgprint(r.message);
            //     }
            // });
        }, __('Actions')); 
    }
}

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
function propertyIdDialogTrade(frm) {
    $(document).on('click', '#property-button', function () {
        updatepropertyTradeDetailsDialog(frm);
    });
}

function aadharIdDialogTrade(frm) {
    $(document).on('click', '#aadhar-button', function () {
        enp_integration.aadhar.start_aadhar_ekyc(frm, function (ekyc_data) {
            if (ekyc_data) {
                if (frm.doc.__islocal) {
                    addOwnerAndAddressDetailsFromAadhar(frm, ekyc_data);
                } else {
                    frappe.throw(__('Application is already created. Allowed only for New Application.'));
                }
            } else {
                frappe.msgprint("eKYC failed.");
            }

            const fieldsToCheck = [
                'firm_ward','firm_zone',
                'firm_houseplotbuilding_no', 'firm_street',
                'firm_pin_code', 'city'
            ];

            fieldsToCheck.forEach(field => {
                const isEmpty = !frm.doc[field];
                frm.set_df_property(field, 'read_only', !isEmpty);
                frm.refresh_field(field);
            });
        });
    });
}
function validate_documents(frm) {
    frm.call({
        method: "validate_documents",
        doc: frm.doc,
        callback: function (r) {
            if (r.message == "Success") {
                open_confirmation_dialog_box(frm);
            }
        }
    })
}

function confirmation_dialog_box(frm) {
    let translated_label = __("I agree for terms and conditions");
    let label = $(`label.control-label:contains("${translated_label}")`);
    if (label.length) {
        label.css({
            "cursor": "pointer",
            "color": "blue",
            "text-decoration": "underline"
        });
        label.off("click").on("click", function () {
            if (!frm.doc.self_declaration) {
                validate_documents(frm);
            }

        });
    }
}

function open_confirmation_dialog_box(frm) {
    let dialog = new frappe.ui.Dialog({
        title: 'Terms and Conditions',
        fields: [
            {
                fieldtype: 'HTML',
                fieldname: 'html_field'
            },
        ],
        secondary_action_label: __("Close"),
        secondary_action: function () {
            dialog.hide();
        },
        primary_action_label: __("Accept"),
        primary_action: function () {
            dialog.hide();
            frm.set_value("self_declaration", true);
        },
        onshow: function () {
            dialog.get_popup().css("bottom", "0");
        }
    });
    dialog.fields_dict.html_field.$wrapper.html(frappe.render_template("terms_conditions", {}));
    dialog.$wrapper.find('.modal-dialog').css({
        "max-width": "85%",
        "height": "50vh",
    });
    dialog.show();
    dialog.$wrapper.on('click', '.close-btn', function () {
        dialog.hide();
    });
}

function self_declaration_validation(frm) {
    if (!frm.doc.self_declaration) {
        frappe.throw({
            title: __('Self Declaration is missing'),
            indicator: 'red',
            message: __(`Please complete the self declaration`),
        });
    }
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
    };
    if (!frappe.user.has_role("Trade Clerk - Chicken/Fish Vendor")){
        frm.set_query("trade_type", function() {
            return {
                filters: {
                    is_nonveg: 0
                }
            };
        });
    }
       
}

function field_validation(frm) {
    if (frm.doc.workflow_state == "Returned") {
        const fields_to_make_readonly = [
            "ulb","firm_name","firm_type","trade_type","joint_partner_name_if_any","ownership_type","firm_ward","firm_street","firm_colony",
            "firm_details_same_as_general_details","applicant_ulb","applicant_name","applicant_relationship","father_name","houseplotbuilding_no","ward","mobile",
            "email","street","colony","pin_code"
        ];
        
        fields_to_make_readonly.forEach(fieldname => {
            frm.set_df_property(fieldname, "read_only", 1);
        });
        frm.refresh_fields();
    }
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

function apply_ulb_based_filters(frm) {

    if (frm.doc.applicant_ulb && frm.doc.ulb && frm.doc.applicant_ulb == frm.doc.ulb) {
        trade_license.set_ward_filter(frm, "ward", "applicant_ulb");
        trade_license.set_zone_filter(frm, "zone", "applicant_ulb");
        frm.set_query("colony", () => ({ filters: {} }));

    } else {
        frm.set_query("ward", () => ({ filters: {} }));
        frm.set_query("zone", () => ({ filters: {} }));
        trade_license.set_colony_filter(frm, "colony", "applicant_ulb");
        
    }
}


function validate_trade_documents(frm) {
    if (frm.doc.self_declaration) {
        let missingAttachments = frm.doc.upload_documents.filter(row => !row.attachment);
        if (missingAttachments.length > 0) {
            frm.set_value("self_declaration", false);
            frappe.msgprint({
                title: __('Missing Required Fields'),
                indicator: 'red',
                message: __(`Please fill the following required Documents: <ul>${missingAttachments.map(row => `<li>${row.gov_id}</li>`).join('')}</ul>`),
            });
        }
    }
}

// Function to fetch and append documents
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

function get_workflow_actions(frm) {
    return new Promise((resolve, reject) => {
        frappe.call({
            method: "trade_license.utils.workflow.get_action",
            args: {
                "doctype": "Trade License Application",
                "docname": frm.doc.name
            },
            callback: function (r) {
                if (r && r.message) {
                    resolve(r.message); // Resolve the promise with the response
                } else {
                    reject("No message in response"); // Reject if no message is found
                }
            },
            error: function (err) {
                reject(err); // Reject the promise if there's an error
            }
        });
    });
}

function getWorkflowHeader(state) {
    const workflowMap = {
        "Pending": "Document Verification (Pending)",
        "Returned":"Document Verification (Returned)",
        "Resubmitted":"Document Verification (Resubmitted)",
        "Approved by Clerk": "Document Verification (Approved by Clerk)",
        "Inspection Done": "Document Verification (Inspection Done)",
        "Approved by HOD": "Document Verification (Approved by HOD)",
        "Returned To Clerk":"Document Verification (Pending)"
    };

    return workflowMap[state]
}

async function open_application_details_model(frm,cit_role,item_codes) {
    if (frm.doc.__islocal) {
        return;
    }
    let dialog = new frappe.ui.Dialog({
        title: __('Action Item Details'),
        fields: [
            {
                fieldtype: 'HTML',
                fieldname: 'html_field'
            },
            {
                fieldtype: "Section Break",
                fieldname: 'section1',
                hidden: true
            },
            {
                fieldtype: "Small Text",
                fieldname: 'remarks',
                label: __('Remarks'),
                reqd: true
            },
            {
                fieldname: 'sb2',
                fieldtype: 'Section Break',
            },
            {
                fieldname: 'attachment_obj',
                label: __('Attachment'),
                fieldtype: 'Attach',
                description: 'Supported Formats: .jpg, .png, .svg, .pdf | Max File Size: 10MB'
            },
            {
                fieldname: 'attachment_html',
                label: __('Attachments'),
                fieldtype: 'HTML'
            },
            {
                fieldname: 'sb7',
                fieldtype: 'Section Break',
                hidden: true
            },
            {
                fieldname: 'workflow_action_buttons',
                fieldtype: 'HTML',
            },
        ],
        secondary_action_label: __("Close"),
        secondary_action: function () {
            dialog.hide();
            frappe.set_route(`/app/trade-license`);   
        }
    });

   
    dialog.$wrapper.find('.modal-dialog').css({
        "max-width": "75%",
        "height": "50vh",
    });
    dialog.set_df_property('sb2', 'hidden', 1);
    $("#sb3").hide();

    var header = getWorkflowHeader(frm.doc.workflow_state)
    //attachment_event(dialog, frm);
    const actions = await get_workflow_actions(frm)
    const action_list = actions;

    let application_status = frm.doc.application_status || [];

    application_status.forEach(item => {
        if (item.feedback_attachment) {
            try {
                item.feedback_attachment = JSON.parse(item.feedback_attachment);
            } catch (e) {
                console.error("Failed to parse JSON:", e);
            }
        }
    });

    let relation_type = "";

    let relation_result = await frappe.db.get_value("Relation", { relation_code: frm.doc.applicant_relationship }, "relation_name");
    if (relation_result && relation_result.message) {
        relation_type = relation_result.message.relation_name;
    }

    let formatted = frappe.datetime.str_to_user(frm.doc.creation).slice(0, 16);

    let trade_type_response = await frappe.db.get_value("Trade Type", { trade_type_id: frm.doc.trade_type }, "type");
    let firm_type_response = await frappe.db.get_value("Type of firms", { firm_type_id: frm.doc.firm_type }, "type_of_firm");

    let trade_type = trade_type_response.message.type;
    let firm_type = firm_type_response.message.type_of_firm;

   

    if (cit_role == 1) {
       
         dialog.fields_dict.html_field.$wrapper.html(
                    frappe.render_template("action_items", {
                        data: {
                            ...frm.doc,
                            relation_type: relation_type,
                            formatted_application_date: formatted,
                            trade_type: trade_type,
                            firm_type: firm_type,
                            trade_firm_type: frm.doc.trade_firm_type,
                            cit_role: cit_role
                        },
                        workflow_header: header,
                        actions: action_list,
                        item_codes: item_codes 
                    })
                );
       

    }else {
        dialog.fields_dict.html_field.$wrapper.html(
            frappe.render_template("action_items", {
                data: {
                    ...frm.doc,
                    relation_type: relation_type,
                    formatted_application_date: formatted,
                    trade_type: trade_type,
                    firm_type: firm_type,
                    trade_firm_type: frm.doc.trade_firm_type,
                    cit_role: cit_role
                },
            

                workflow_header: header,
                actions: action_list
            })
        );
    }

   
        

    dialog.show();
    dialog.$wrapper.on('change', '.action-select', function () {
        const action = $(this).val();
        const rowName = $(this).data('name');
        const $remarks = $(`.remark-textarea[data-name="${rowName}"]`);

        if (action === 'Rejected') {
            $remarks.prop('required', true);
            $remarks.addClass('required-field');
            $remarks.css({
                "border": "2px solid #dc3545",
                "background-color": "#fff5f5"
            });
        } else {
            $remarks.prop('required', false);
            $remarks.removeClass('required-field');
            $remarks.css({
                "border": "",
                "background-color": ""
            });
        }
    });

  

    dialog.$wrapper.on('change', '.item-link', function () {
        const action = $(this).val();
        const rowId = $(this).closest('tr').data('row-id'); 


        frappe.call({
            method: "trade_license.trade_license.doctype.trade_license_application.trade_license_application.get_item_selected_details", 
            args: {
                item_code: action
            },
            callback: function(response) {
                if (response.message && response.message.length > 0) {
                    const item = response.message[0]; 
                    $(`input[name="description_${rowId}"]`).val(item.item_name);
                    $(`input[name="in_hindi_${rowId}"]`).val(item.description_in_hindi);
                    $(`input[name="rate_${rowId}"]`).val(item.rate);
                    $(`input[name="total_amount_${rowId}"]`).val(item.rate);
                    $(`input[name="service_charge_${rowId}"]`).val(item.service_charge);
                } 
            }
        });
    });



    dialog.$wrapper.on('click', '#add-row-btn', function() {
        let newRow = $('#table-body tr:last').clone();

       
        newRow.find('select').val('');  
        newRow.find('input[type="text"]').val('');  
        newRow.find('input[type="number"]').val('1');  
       
        const newRowId = new Date().getTime();
        
        newRow.attr('data-row-id', newRowId);
        newRow.find('select').attr('name', 'item_code_' + newRowId);
        newRow.find('input[name^="description"]').attr('name', 'description_' + newRowId);
        newRow.find('input[name^="in_hindi"]').attr('name', 'in_hindi_' + newRowId);
        newRow.find('input[name^="quantity"]').attr('name', 'quantity_' + newRowId);
        newRow.find('input[name^="rate"]').attr('name', 'rate_' + newRowId);
        newRow.find('input[name^="total_amount"]').attr('name', 'total_amount_' + newRowId);
        newRow.find('input[name^="service_charge"]').attr('name', 'service_charge_' + newRowId);

        
        $('#table-body').append(newRow);
    });

    let flag_itm = 0;
  
   
    function toggleEditMode(isChecked) {
        const addRowBtn = dialog.$wrapper.find('#add-row-btn');

        
        if (isChecked) {
            flag_itm = 1;
            addRowBtn.show();
        } else {
            flag_itm = 0;
            addRowBtn.hide();
        }

        
        dialog.$wrapper.find('input, select').each(function () {
            const name = $(this).attr('name');
            const isEditableField = name && (
                name.startsWith('item_code_') 
            );

            if (isEditableField) {
                if (isChecked) {
                    $(this).removeAttr('readonly');
                    if (this.tagName === 'SELECT') {
                        $(this).removeAttr('disabled');
                    }
                } else {
                    $(this).attr('readonly', true);
                    if (this.tagName === 'SELECT') {
                        $(this).attr('disabled', true);
                    }
                }
            }
        });
    }

    
    dialog.$wrapper.on('change', '#edit-checkbox', function () {
        const isChecked = $(this).is(':checked');
        toggleEditMode(isChecked);
    });

   
    toggleEditMode(false); 




    dialog.$wrapper.on('click', '.close-btn', function () {
        dialog.hide();
        
    });

    dialog.$wrapper.find('.btn-group-custom .btn').on('click', function () {
        const $buttons = dialog.$wrapper.find('.btn-group-custom .btn');
        const $tabs = dialog.$wrapper.find('.tab-content-dialog');
        const targetId = $(this).data('target');

        // ACtive tab code 

        $buttons.removeClass('active_tab');
        $tabs.removeClass('active_tab');
        $(this).addClass('active_tab');

        if (targetId === "sb3") {
            $("#sb3").hide();
            dialog.set_df_property('section1', 'hidden', 0);
            dialog.set_df_property('sb7', 'hidden', 0);
            dialog.set_df_property('sb2', 'hidden', 0);
            generate_workflow_action_buttons(frm, dialog, action_list,flag_itm)
        } else {
            $("#sb3").hide();
            dialog.set_df_property('sb2', 'hidden', 1);
            dialog.set_df_property('section1', 'hidden', 1);
            dialog.set_df_property('sb7', 'hidden', 1);
        }
        dialog.$wrapper.find(`#${targetId}`).addClass('active_tab');
    });
}



async function generate_workflow_action_buttons(frm, dialog, actions,flag_itm) {
    if (actions.length > 0) {
        var buttons = '';
        actions.forEach(function (action) {
            buttons += `<button type="button" class="workflow-action-button btn btn-primary btn-md mr-2" data-action="${action}">${action}</button>`;
        });
        const action_html = `
			<div class="container">
				<div class="row">
					<div class="col-md-12">
						<div class="row">
							<div class="col-12 d-flex justify-content-end">
								${__(buttons)}
							</div>
						</div>
					</div>
				</div>
			</div>
		`;

        dialog.fields_dict.workflow_action_buttons.$wrapper.html(action_html);
            dialog.$wrapper.on('click', '.workflow-action-button', async function () {
            const dialog_remarks = dialog.get_value("reason")
                ? (dialog.get_value("reason") + " - " + dialog.get_value("remarks"))
                : dialog.get_value("remarks");

            if (!dialog_remarks) {
                frappe.throw(__('Remarks are required.'));
            }

            // Gather document actions
            let document_actions = [];
            dialog.$wrapper.find('.action-select').each(function () {
                const action_name = $(this).data('name'); // child row name
                const action_value = $(this).val();
                const remarks_value = dialog.$wrapper
                    .find(`.row-remarks[data-name="${action_name}"]`)
                    .val();

                document_actions.push({
                    name: action_name,
                    action: action_value,
                    remarks: remarks_value || ''
                });
            });

            // Step 1: Collect and Upload Files
            let uploaded_files = [];
            let uploaded_files_info = [];

            dialog.$wrapper.find('.upload-input').each(function () {
                const file_input = $(this)[0];
                const field_name = $(this).data('name');

                if (file_input.files.length > 0) {
                    uploaded_files.push({
                        field_name: field_name,
                        file: file_input.files[0]
                    });
                }
            });

            for (let i = 0; i < uploaded_files.length; i++) {
                let file_obj = uploaded_files[i].file;
                let field_name = uploaded_files[i].field_name;

                let form_data = new FormData();
                form_data.append('file', file_obj);
                form_data.append('doctype', frm.doc.doctype);
                form_data.append('docname', frm.doc.name);
                form_data.append('fieldname', 'upload_documents');
                form_data.append('is_private', 1);

                try {
                    let response = await fetch('/api/method/upload_file', {
                        method: 'POST',
                        body: form_data,
                        headers: {
                            'X-Frappe-CSRF-Token': frappe.csrf_token
                        }
                    });

                    let data = await response.json();

                    if (data.message && data.message.file_url) {
                        uploaded_files_info.push({
                            field_name: field_name,
                            file_url: data.message.file_url,
                            file_name: data.message.file_name
                        });
                    } else {
                        frappe.throw(__('Failed to upload file: {0}', [file_obj.name]));
                    }
                } catch (error) {
                    console.error('File upload error:', error);
                    frappe.throw(__('Error uploading file: {0}', [file_obj.name]));
                }
            }

            
            let trade_items = [];
           
           
            dialog.$wrapper.find('.item-row').each(function () {
                const item_id = $(this).data('row-id');
                const item_code = $(this).find(`select[name="item_code_${item_id}"]`).val();
                const description = $(this).find(`input[name="description_${item_id}"]`).val();
                const description_in_hindi = $(this).find(`input[name="in_hindi_${item_id}"]`).val();
                const quantity = $(this).find(`input[name="quantity_${item_id}"]`).val();
                const rate = $(this).find(`input[name="rate_${item_id}"]`).val();
                const total_amount = $(this).find(`input[name="total_amount_${item_id}"]`).val();
                const service_charge = $(this).find(`input[name="service_charge_${item_id}"]`).val();

                trade_items.push({
                    item_code: item_code,
                    description: description,
                    description_in_hindi: description_in_hindi,
                    quantity: quantity,
                    rate: rate,
                    total_amount: total_amount,
                    service_charge: service_charge
                });
            });
           
          
            // Step 2: Call server method with file URLs and other data
            frappe.call({
                method: 'trade_license.utils.workflow.update_document_status',
                args: {
                    doctype: frm.doc.doctype,
                    doc_name: frm.doc.name,
                    action: $(this).data('action'),
                    attachments: dialog.get_field('attachment_obj').get_value(),
                    remarks: dialog_remarks,
                    document_actions: document_actions,
                    uploaded_files: JSON.stringify(uploaded_files_info),
                    trade_items: JSON.stringify(trade_items),
                    flag_itm: flag_itm
                },
                callback: function (r) {
                    frm.refresh_fields();

                    let notif = frappe.msgprint({
                        title: __('Notification'),
                        message: __('Application No <b>{0}</b> is updated', [frm.doc.name]),
                        primary_action: {
                            label: 'Ok',
                            action() {
                                frappe.set_route('/app/trade-license');
                                notif.hide();
                            }
                        }
                    });

                    if (!r.exc) {
                        notif.show();
                        dialog.hide();
                    }
                }
            });
        });



    } else {
        dialog.set_df_property('section1', 'hidden', 1);
        dialog.set_df_property('sb7', 'hidden', 1);
    }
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
        // var total = await frm.events.calculate_total_payable(frm,row)
        item_calculations(frm)
    },
    quantity: async function (frm, cdt, cdn) {
        item_calculations(frm);
    },
    trade_items_remove: function (frm) {
        item_calculations(frm)
    }
});


function add_custom_button_sync_attachments(frm) {
    if (frappe.user.has_role("System Manager") || frappe.user.has_role("Trade User")) {
        frm.add_custom_button(__("Sync Attachments"), function () {
            sync_attachments(frm);
        });
    }
}

function sync_attachments(frm) {
    frappe.call({
        method: 'trade_license.trade_license.doctype.trade_license_application.trade_license_application.update_file_attachments',
        args: {
            doc: frm.doc
        },
        callback: function (r) {
            if (r.message) {
                frappe.msgprint(r.message);
            } else {
                frappe.msgprint(__("Failed to sync attachments"));
            }
        }
    });
}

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

function updatepropertyTradeDetailsDialog(frm) {
    if (!frm.doc.ulb) {
        frappe.throw(__('Please Select ULB first'))
    }
    const dialog = new frappe.ui.Dialog({
        title: __('Enter Property ID'),
        static: true,
        fields: [
            {
                label: __('Property ID'),
                fieldname: 'propert_intgration_id',
                fieldtype: 'Data',
                reqd: 1,
                onchange: function () {
                    dialog.fields_dict.msgbtn.$wrapper.empty();
                }
            },
            {
                fieldname: 'msgbtn',
                fieldtype: 'HTML'
            },
            {
                label: __('OTP'),
                fieldname: 'otp',
                fieldtype: 'Data',
                hidden: 1
            },
            {
                fieldname: 'error_message',
                fieldtype: 'HTML',
                options: '',
                hidden: 1
            }
        ],
        primary_action_label: __('Submit'),
        primary_action: async function (values) {
            const submitBtn = dialog.get_primary_btn();
            submitBtn.prop("disabled", true);
            dialog.set_message(__('Connecting With Property Data....'));
            if (!dialog.fields_dict.otp.df.hidden) {
                await verifyOtpForProperty(frm, values.otp, values.propert_intgration_id, frm.doc.mobile, dialog, add_flag = true, "Property Data Sync successfully!");
            } else {
                frappe.call({
                    method: "validate_property_id_with_ulb",
                    doc: frm.doc,
                    args: {
                        property_id: values.propert_intgration_id
                    },
                    callback: function (response) {
                        if (response.message) {
                            requestOtpForproperty(frm, submitBtn, values.propert_intgration_id, dialog, "Property Data Sync successfully!")
                        } else {
                            frappe.msgprint({
                                title: __('Faild'),
                                message: __('Invalid Property ID for the entered ULB. Please correct and try again!'),
                                indicator: 'red'
                            });
                        }
                    }
                });

            }
            dialog.clear_message();

        },
        secondary_action_label: __("Discard"),
        secondary_action: function () {
            dialog.hide();
        }
    });
    dialog.show();
}

function addOwnerAndAddressDetailsFromAadhar(frm, ekyc_data) {

    const guardianRaw = ekyc_data.guardianName || "";
    const guardianName = guardianRaw.includes(":") ? guardianRaw.split(":")[1].trim() : guardianRaw;

	frm.set_value("applicant_name", ekyc_data.resName);
	frm.set_value("father_name", guardianName);
	frm.set_value("aadhar_id", ekyc_data.aadhaarId);
	frm.set_value("city", ekyc_data.district);
	frm.set_value("street", ekyc_data.locality);
	frm.set_value("pin_code", ekyc_data.pincode);
	// frm.set_value("mobile", ekyc_data.mobile);  // Aadhaar is only sending the last 4 digits of the number, which is not useful for us
	frm.set_value("houseplotbuilding_no", ekyc_data.building);
	frm.set_value("mobile", ekyc_data.mobile);
	// frm.set_value("email", ekyc_data.email);    // Aadhaar is only sending the last 4 digits of the email, which is not useful for us
	frm.set_value("data_sync_form", "Aadhar");
}

async function requestOtpForproperty(frm, submitBtn,property_id, dialog, purpose) {
    frappe.call({
        method: 'property_owner_mobile_number',
        doc: frm.doc,
        args: {
            property_id: property_id,
        },
        callback: function (r) {
            if (r.message) {
                let mobile_no = r.message
                frappe.call({
                    method: 'enp_integration.controllers.otp.generate_otp',
                    args: {
                        purpose: purpose,
                        mobile: mobile_no
                    },
                    callback: function (r) {
                        frm.set_value("mobile", mobile_no)
                        submitBtn.prop("disabled", false);
                        if (r.message) {
                            frappe.show_alert({ message: r.message, indicator: "green" }, 10);
                            dialog.fields_dict.msgbtn.$wrapper.empty();
                            dialog.fields_dict.otp.df.hidden = 0;
                            dialog.fields_dict.otp.df.reqd = 1;
                            dialog.fields_dict.propert_intgration_id.df.read_only = 1;
                            dialog.fields_dict.otp.refresh();
                            dialog.fields_dict.propert_intgration_id.refresh();
                            dialog.fields_dict.error_message.$wrapper.empty(); // Clear any error messages
                            dialog.fields_dict.error_message.df.hidden = 1;
                            dialog.fields_dict.error_message.refresh();
                        } else {
                            dialog.fields_dict.msgbtn.$wrapper.empty();
                            dialog.fields_dict.msgbtn.$wrapper.html(`<div class="alert alert-danger" role="alert">${r.message.msg}</div>`);
                            dialog.fields_dict.otp.df.hidden = 1;
                            dialog.fields_dict.otp.refresh();
                            dialog.fields_dict.propert_intgration_id.refresh();
                        }
                    }
                });
            }
            else {
                frappe.throw(__("Owner Mobile Number Not Found"))
            }
        }
    });
}

async function verifyOtpForProperty(frm, otp, propert_id, mobile_no, dialog, add_flag = false, purpose) {
    frappe.call({
        method: 'enp_integration.controllers.otp.validate_otp',
        args: {
            purpose: purpose,
            otp: otp,
            mobile: mobile_no
        },
        callback: function (r) {
            if (r.message) {
                if (add_flag == true && propert_id) {
                    frappe.call({
                        method: "set_trade_connection_value_from_property",
                        doc: frm.doc,
                        args: {
                            property_id: propert_id
                        },
                        callback: function (r) {
                            if (r.message.status === 'Success') {
                                frappe.msgprint({
                                    title: __('Success'),
                                    message: __('Property Data Sync successfully!'),
                                    indicator: 'green'
                                });
                                dialog.hide();
                                frm.refresh_fields()
                            }

                            else {
                                frappe.msgprint({
                                    title: __('Faild'),
                                    message: __('Property Data Not Sync successfully!'),
                                    indicator: 'red'
                                });
                                dialog.hide();
                            }


                            const fieldsToCheck = [
                                'firm_ward', 'firm_zone', 'firm_colony', 'firm_houseplotbuilding_no', 'firm_street',
                                'firm_pin_code', 'samagra_id', 'applicant_relationship',
                                'aadhar_id', 'property_id'
                            ];

                            fieldsToCheck.forEach(field => {
                                const isEmpty = !frm.doc[field];
                                frm.set_df_property(field, 'read_only', !isEmpty);
                                frm.refresh_field(field);
                            });
                        }
                    })
                }
                dialog.hide();
            } else {
                dialog.fields_dict.error_message.$wrapper.html(`<div class="alert alert-danger" role="alert">Invalid OTP, please try again.</div>`);
                dialog.fields_dict.error_message.df.hidden = 0;
                dialog.fields_dict.error_message.refresh();
            }
        }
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