frappe.ui.form.on('Trade Certificate Delete', {
    refresh: function(frm) {
        delete_certificate(frm)
        validate_registration_certificate(frm)
        
    }
});

function validate_registration_certificate(frm) {
		if (!frm.doc.registration_no || !frm.doc.__islocal) {
			return
		}
		frappe.call({
			method: "validate_certificate_log",
			doc: frm.doc,
			freeze: true,
			freeze_message: __("Fetching trade data..."),
			callback: function (r) {
				frm.refresh_fields()
			}
		})
	}

function delete_certificate(frm) {
    frm.disable_save();
    frm.add_custom_button(__('Delete Certificate'), function() {
       frappe.confirm(
    __('Are you sure you want to delete this certificate?'),
    function () {
        frm.save().then(() => {
            frm.call({
                method: "delete_certificate",
                doc: frm.doc,
                freeze: true,
                freeze_message: __("Updating..."),
                callback: function (r) {
                    if (r.message) {
                        frappe.msgprint(__("Certificate Deleted Successfully"));
                    } else {
                        frappe.msgprint(__("No response message from server"));
                    }
                }
            });
        });
    }
);

    }).addClass('btn-primary'); 
}
