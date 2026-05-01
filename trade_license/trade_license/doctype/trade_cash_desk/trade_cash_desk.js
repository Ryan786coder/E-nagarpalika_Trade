// Copyright (c) 2025, Pratik Mane and contributors
// For license information, please see license.txt
 
frappe.ui.form.on("Trade Cash Desk", {
    refresh(frm) {
        button_html_fields(frm);
        frm.disable_save();
        enp_integration.payment.upi_payment_confirmation(frm);
        validate_advance_amount(frm);
    },
    update_mobile_number: frm => {
        show_update_dialog_for_mobile_number(frm)
    },
    application_no: async function (frm) {
        if (!frm.doc.application_no) return;
    
        let data = await get_item_details(frm);
    
        frm.call({
            method: "set_cash_desk_details",
            doc: frm.doc,
            freeze: true,
            freeze_message: __("Loading Cashdesk"),
            callback: function(r) {
    
                if (frm.doc.other_firm_type) {
                    frm.set_df_property('firm_type', 'hidden', 1);
                    frm.set_df_property('other_firm_type', 'hidden', 0);
                } else {
                    frm.set_df_property('firm_type', 'hidden', 0);
                    frm.set_df_property('other_firm_type', 'hidden', 1);
                }
    
                frm.call({
                    method: "set_rate_details",
                    doc: frm.doc,
                    freeze: true,
                    freeze_message: __("Loading Cashdesk Item Details"),
                    callback: function(r2) {
                        if (r2.message.status === "success") {
                            set_rate_table(frm, r2.message.result);
                        }
                        else {
                            set_item_table(frm, data.message);
                        }
                    }
                });
            }
        });
    },
    
    consumer_number: async function (frm) {
        if (frm.doc.consumer_number && frm.is_new()) {
            let data = await get_item_details(frm);
            frm.call({
                method: "set_cash_desk_details",
                doc: frm.doc,
                freeze: true,
                freeze_message: __("Loading Cashdesk"),
                callback: function(r) {
            
                    if (r.message === true) {
                        frm.set_df_property('katta_posting', 'hidden', 0);
                    }
            
                    if (frm.doc.other_firm_type) {
                        frm.set_df_property('firm_type', 'hidden', 1);
                        frm.set_df_property('other_firm_type', 'hidden', 0);
                    } else {
                        frm.set_df_property('firm_type', 'hidden', 0);
                        frm.set_df_property('other_firm_type', 'hidden', 1);
                    }
            
                    // Now call set_rate_details AFTER set_cash_desk_details completes
                    frm.call({
                        method: "set_rate_details",
                        doc: frm.doc,
                        freeze: true,
                        freeze_message: __("Loading Cashdesk Item Details"),
                        callback: function(r2) {
                            if (r2.message.status === "success") {
                                set_rate_table(frm, r2.message.result);
                            }
                            else {
                                set_item_table(frm, data.message);
                            }
                        }
                    });
                }
            });
        }
    },
    payment: function (frm) {

        frappe.call({
            method: "trade_license.trade_license.doctype.trade_cash_desk.trade_cash_desk.check_pending_trade_collection",
            args: {
                ulb: frm.doc.ulb,
                total_paid: frm.doc.total_payable,
                consumer_number: frm.doc.consumer_number
            },
            freeze: true,
            freeze_message: __("Validating Payment Status"),
            callback: function (r) {
                if (r.message === true) {
                    frappe.msgprint({
                        title: __("Pending Payment Found"),
                        message: __("Payment with Pending status already exists for this Consumer."),
                        indicator: "red"
                    });
                    return;
                }

                if (frm.doc.katta_posting == 1) {
                    katta_validation(frm);

                    frm.call({
                        method: "is_katta_details_correct",
                        doc: frm.doc,
                        freeze: true,
                        freeze_message: __("Loading Cashdesk"),
                        callback: function (res) {
                            if (res.message === true && frm.doc.total_payable != 0) {
                                frm.save().then(() => {
                                    frm.trigger("payment_confirmation_dialog");
                                });
                            }
                        }
                    });

                } else {
                    if (frm.doc.total_payable != 0) {
                        frm.save().then(() => {
                            frm.trigger("payment_confirmation_dialog");
                        });
                    }
                }
            }
        });
    },

    payment_mode: function (frm) {
        if (frm.doc.total_payable > 0){
            if (frm.doc.payment_mode == "NetBanking") {
                enp_integration.payment.upi_popup(frm.doc.mobile_number, frm.doc.total_payable)
            }
            // if (frm.doc.payment_mode == "POS") {
            //     enp_integration.system_pos.pos_popup(frm.doc.total_payable);;
            // }
    }
    },
    advance_amount: function (frm) {
        frm.call({
            method: "calculate_total_amount",
            doc: frm.doc,
            freeze: true,
            freeze_message: __("Loading Cashdesk")
        });
    },
    get_payment_confirmation(frm) {
        frm.call({
            method: "confirm_collection",
            doc: frm.doc,
            freeze: true,
            freeze_message: __("Payment Status...Pending"),
            callback: function(r) {
                if(r.message){
                    trade_license.show_completion_dialog(
                        __("Payment Status"),
                        __("Your Payment Collection is Successful"),
                        __("Receipt"),
                        () => showCustomModal(frm, "receipt")
                    )
                    frappe.set_route(`/app/trade-cash-desk/${frm.doc.name}`);    
                }
            }
        });
    },
    payment_confirmation_dialog(frm) {
        let dialog = new frappe.ui.Dialog({
            title: __('Confirm Payment'),
            fields: [
                {
                    fieldtype: 'HTML',
                    fieldname: 'html_field'
                }
            ],
            primary_action_label: __('Confirm'),
            primary_action() {
                
                frm.trigger("get_payment_confirmation");
                dialog.hide();
            },
            secondary_action_label: __("Close"),
            secondary_action: function () {
                dialog.hide();
            }
        });
        dialog.$wrapper.find('.modal-dialog').css({
            "max-width": "55%",
            "height": "50vh",
        });
        html = `<h5>${__('Please confirm your payment to proceed with the transaction of Ruppes')} <b>${frm.doc.total_payable || 0} /-</b></h5>`;

        dialog.fields_dict.html_field.$wrapper.html(html);
        dialog.show();
        dialog.$wrapper.on('click', '.close-btn', function () {
            dialog.hide();
        });
    },

    katta_posting(frm) {
        if (frm.doc.katta_posting == 1) {
            frm.set_value('katta_collection_user', frm.doc.owner);
        }
        else{
            frm.set_value('katta_collection_user', '');
        }
    }
});
// ------------------- Mobile Update Dialog ---------------------
let show_update_dialog_for_mobile_number = async (frm) => { 
    trade_license.update_mobile_no_dialog(frm)
}

function validate_advance_amount(frm){
    frm.fields_dict.advance_amount.$input.on("input", function(e) {
        let value = $(this).val();
        
        // Allow only numbers and decimal
        value = value.replace(/[^0-9.]/g, '');

        // Prevent multiple decimals
        let parts = value.split('.');
        if (parts.length > 2) {
            value = parts[0] + '.' + parts[1];
        }

        $(this).val(value);
    });
}

function set_item_table(frm, data) {
    let html = `<div class="row">
            <div class="col-md-12">
                <table class="table table-bordered">
                    <thead style="background-color: #eef2ff; color: #000000;">
                        <tr>
                            <th>${__('Selected Item')}</th>
                            <th>${__('Description')}</th>
                            <th>${__('Description in Hindi')}</th>
                            <th>${__('Rate')}</th>
                            <th>${__('Quantity')}</th>
                        </tr>
                    </thead>
                    <tbody>
                    ${data.map(row => `
                        <tr>
                            <td>${row.item_code}</td>
                            <td>${row.description}</td>
                            <td>${row.description_in_hindi}</td>
                            <td>${row.rate}</td>
                            <td>${row.quantity}</td>
                        </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>
        </div>` ;
 
    frm.set_df_property('trade_item', 'options', html);
}
 
function set_rate_table(frm, data) {
    let html = `<div class="row">
            <div class="col-md-12">
                <table class="table table-bordered">
                    <thead style="background-color: #eef2ff; color: #000000;">
                        <tr>
                            <th>${__('Firm Size (In Sq. Feet)')}</th>
                            <th>${__('Trade Firm Type')}</th>
                            <th>${__('Form Fees')}</th>
                            <th>${__('Amount')}</th>
                            <th>${__('Firm type wise rate')}</th>
                        </tr>
                    </thead>
                    <tbody>
                        <tr>
                            <td>${data.firm_size_in_sq_feet}</td>
                            <td>${data.trade_firm_type}</td>
                            <td>${data.form_fees}</td>
                            <td>${data.total_amount}</td>
                            <td>${data.firm_type_wise_rate}</td>
                        </tr>
                    </tbody>
                </table>
            </div>
        </div>` ;
 
    frm.set_df_property('trade_item', 'options', html);
}
 
async function get_item_details(frm) {
    let response = await frappe.call({
        method: "trade_license.trade_license.doctype.trade_cash_desk.trade_cash_desk.get_trade_items",
        args: {
            "application_no": frm.doc.application_no,
            "consumer_number":frm.doc.consumer_number
        }
    })
    return response
}

 
function button_html_fields(frm) {
    frm.set_df_property("arrear_details", "cannot_add_rows", true)
    frm.set_df_property("arrear_details", "cannot_delete_rows", true)
    if (frm.fields_dict.buttons.$wrapper.find('.custom-btn').length === 0) {
        const buttons = [];

        if (frm.doc.consumer_number) {
            buttons.push({ label: __('Ledger'), type: 'ledger' });
            buttons.push({ label: __('Original Receipt'), type: 'org_receipt' });
        }
        $('button[data-fieldname="payment"]').addClass('btn-primary');
        $('button[data-fieldname="update_mobile_number"]').addClass('btn-primary');
      
        if (!frm.is_new()) {
            buttons.push({ label: __('Receipt'), type: 'receipt' });
        }

        if (buttons.length > 0) {
            let buttons_html = `<div style="display: flex; justify-content: flex-end; width: 100%; gap: 10px; padding-right: 0;">`;

            buttons.forEach(btn => {
                buttons_html += createButton(btn.label, btn.type);
            });

            buttons_html += `</div>`;
            frm.fields_dict.buttons.$wrapper.append(buttons_html);

            buttons.forEach(btn => {
                if (btn.type === "org_receipt") {
                    frm.fields_dict.buttons.$wrapper.find(`.${btn.type}-btn`).on('click', () => showTransactionList(frm));
                } else {
                    frm.fields_dict.buttons.$wrapper.find(`.${btn.type}-btn`).on('click', () => showCustomModal(frm, btn.type));
                }
            });


            
        }
    }
}

function createButton(label, type) {
    return `
        <button type="button" class="btn ${type}-btn custom-btn" style="
            padding: 2px 8px;
            height: 30px;
            border-radius: 6px;
            background-color: transparent;
            color: #164897;
            border: 1px solid blue;
            text-align: center;
            white-space: nowrap;
            font-size: 14px;
        ">${label}</button>
    `;
}

function showTransactionList(frm) {
     frappe.call({
        method: "trade_license.trade_license.doctype.trade_cash_desk.trade_cash_desk.fetch_payment_receipt_data",
        args: {
            registration_no: frm.doc.consumer_number
        },
        callback: function (response) {
            if (response.message.success) {
                let data = response.message.data;
                fetch('/assets/trade_license/cash_desk_dialog/trade_cash_desk_receipt_dialog.html')
                    .then(response => response.text())
                    .then(htmlTemplate => {
                        let tableRows = data.map(item => `
                            <tr>
                                <td>
                                    <input type="radio" class="select-row" name="transaction"
                                        data-receipt="${encodeURIComponent(JSON.stringify(item))}">
                                </td>
                                <td>${item.collection_id}</td>
                                <td>${item.consumer_number}</td>
                                <td>${item.formatted_date}</td>
                                <td>${parseFloat(item.amount).toFixed(2)}</td>
                            </tr>
                        `).join('');

                        htmlTemplate = htmlTemplate.replace('<!-- Rows will be inserted dynamically here -->', tableRows);
                        
                        let receipt_dialog = new frappe.ui.Dialog({
                            title: __('Trade Payment Receipt'),
                            static: true,
                            fields: [
                                {
                                    fieldtype: 'HTML',
                                    options: htmlTemplate
                                }
                            ]
                        });

                        function getSelectedRow() {
                            let selected = receipt_dialog.$wrapper.find('.select-row:checked');
                            if (selected.length === 0) {
                                return null;
                            }
                            let data = selected.attr('data-receipt');
                            return JSON.parse(decodeURIComponent(data));
                        }

                        receipt_dialog.$wrapper.find('.download_english').on('click', function () {
                            let selectedData = getSelectedRow();
            
                            if (!selectedData) {
                                frappe.msgprint(__('Please select one transaction before downloading.'));
                                return;
                            }
                            getReceipt(frm.doc.consumer_number, 'en', selectedData, 'receipt', frm.doc.katta_receipt_date);
                        });

                        receipt_dialog.$wrapper.find('.download_hindi').on('click', function () {
                            let selectedData = getSelectedRow();
                            if (!selectedData) {
                                frappe.msgprint(__('Please select one transaction before downloading.'));
                                return;
                            }
                            //show_water_charges_receipt(frm, 'hi', selectedData);
                            getReceipt(frm.doc.consumer_number, 'hi', selectedData, 'receipt', frm.doc.katta_receipt_date);
                        });

                        receipt_dialog.$wrapper.find('.cancel').on('click', function () {
                            receipt_dialog.hide();
                        });

                        receipt_dialog.show();
                    });
            } else {
                frappe.msgprint(__(response.message.message));
            }
        }
    });
}
 
function showCustomModal(frm, type) {
    let modalId = "customModal";
    let title = type === 'receipt' ? __('Generate Receipt') : __('Generate Ledger');
 
    $(`#${modalId}`).remove();
 
    let modalHTML = `
        <div id="${modalId}" class="modal fade" tabindex="-1" role="dialog">
            <div class="modal-dialog modal-dialog-centered" role="document">
                <div class="modal-content">
                    <div class="modal-header">
                        <h5 class="modal-title">${title}</h5>
                        <button type="button" class="close" data-dismiss="modal" aria-label="Close">
                            <span aria-hidden="true">&times;</span>
                        </button>
                    </div>
                    <div class="modal-body text-center">
                        <button class="btn btn-primary lang-btn" data-lang="en" data-type="${type}">${__('Generate in English')}</button>
                        <button class="btn btn-secondary lang-btn" data-lang="hi" data-type="${type}">${__('Generate in Hindi')}</button>
                    </div>
                </div>
            </div>
        </div>
    `;
 
    $("body").append(modalHTML);
    $(`#${modalId}`).modal("show");
 
    $(`.lang-btn`).on("click", function () {
        const lang = $(this).data("lang");
        const btnType = $(this).data("type");
        $(`#${modalId}`).modal("hide");

        // $(`#${modalId}`).on('hidden.bs.modal', function () {
        //     $(this).remove();
        //     frappe.set_route(`/app/trade_cash_desk_view/${frm.doc.name}`);
        // });
        let katta_receipt_date = null;
        if (frm.doc.katta_receipt_date) {
            katta_receipt_date = frm.doc.katta_receipt_date;
        }
        getReceipt(frm.doc.consumer_number, lang, frm.doc, btnType, katta_receipt_date);
    });
}
 
function getReceipt(reg_no, language, rowData, type_of_doc, katta_receipt_date) {
    if (!reg_no) {
        frappe.msgprint(__("Registration Number is missing."));
        return;
    }
    let url = "";
    if (type_of_doc === "receipt") {
        url = "/api/method/trade_license.trade_license.page.trade_receipt.trade_receipt.duplicate_receipt_pdf";
    } else {
        url = "/api/method/trade_license.trade_license.doctype.trade_cash_desk.trade_cash_desk.generate_ledger_pdf"; 
    }
    const param = { "registration_no": reg_no, "language": language, "data": rowData, "katta_receipt_date": katta_receipt_date, "type": "Cash Desk" };
       if (type_of_doc === "receipt") {
       fetchAndDownloadPDF(param, url, `Receipt_${reg_no}_${language}`);
    } else {
        fetchAndDownloadPDF(param, url, `Ledger_${reg_no}_${language}`);
  }
}
 
function fetchAndDownloadPDF(param, url, filename) {
    
    fetch(url, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            "X-Frappe-CSRF-Token": frappe.csrf_token,
        },
        body: JSON.stringify(param),
    })
        .then(response => response.blob())
        .then(blob => {
            const link = document.createElement("a");
            link.href = window.URL.createObjectURL(blob);
            link.download = `${filename}.pdf`;
            link.click();
        })
        .catch(error => console.error(__("Error generating PDF:"), error));
}

function katta_validation(frm){
    if (!frm.doc.katta_book_no) {
        frappe.throw(__('Please Select Katta Book Number'))
    }
    if (!frm.doc.katta_receipt_no) {
        frappe.throw(__('Please Select Katta Receipt Number'))
    }
    if (!frm.doc.katta_receipt_date) {
        frappe.throw(__('Please Select Katta Receipt Date'))
    }
}

