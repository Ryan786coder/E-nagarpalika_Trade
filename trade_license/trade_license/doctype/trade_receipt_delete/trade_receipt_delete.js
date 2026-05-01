frappe.ui.form.on("Trade Receipt Delete", {
	refresh: function(frm) {
        delete_receipt(frm)
        validate_registration_receipt(frm)
        if (!frm.is_new()) {
			frm.disable_form();
		}
    }
});
function delete_receipt(frm) {
    frm.disable_save();

    frm.add_custom_button(__('Delete Receipt'), function() {
        frappe.confirm(
            __('Are you sure you want to delete this Receipt?'),
            function() {
                frm.save().then(() => {

                    frm.call({
                        method: "delete_receipt",
                        doc: frm.doc,
                        freeze: true,
                        freeze_message: __("Updating....."),
                        callback: function(r) {
                            frappe.msgprint("Receipt Deleted Successfully");
                        }
                    });

                });
            }
        );
    }).addClass('btn-primary');
}


function validate_registration_receipt(frm) {
		if (!frm.doc.registration_no || !frm.doc.__islocal) {
			return
		}
		frappe.call({
			method: "validate_receipt_log",
			doc: frm.doc,
			freeze: true,
			freeze_message: __("Fetching trade data..."),
			callback: function (r) {
				frm.refresh_fields()
			}
		})
	}