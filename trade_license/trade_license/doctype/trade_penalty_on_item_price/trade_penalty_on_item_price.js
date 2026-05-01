// Copyright (c) 2025, Pratik Mane and contributors
// For license information, please see license.txt

frappe.ui.form.on("Trade Penalty on Item Price", {
    refresh(frm) {
        frm.disable_save()
        frm.fields_dict.apply_penalty.$input.addClass('btn-primary btn-md px-5').removeClass("btn-xs btn-default");
        frm.fields_dict.back.$input.addClass('btn btn-outline-danger border border-danger clear-btn btn-md px-5 mr-2').removeClass("btn-xs btn-default");
    },

    ulb: function(frm){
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
    apply_penalty: function (frm) {

        trade_license.show_confirmation_dialog(
            __('Confirm Penalty'),
            __(`Do you want to Apply Penalty on ULB ${frm.doc.ulb}`),
            __('Confirm'),
            () => {
                trade_license.save_and_call(frm, "penalty_generation_job").then(function (r) {
                    if (r.message) {
                        trade_license.show_completion_dialog(
                            __('Notification'),
                            __('Penalty Generation initiated in background. Will be completed soon.'),
                            __('Ok'),
                            () => frappe.set_route('/app/trade-license')
                        );
                    }
                }
                );
            },
        )
    }
});