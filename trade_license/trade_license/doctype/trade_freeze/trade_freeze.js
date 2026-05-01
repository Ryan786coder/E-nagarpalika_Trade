frappe.ui.form.on("Trade Freeze", {
	refresh(frm) {
		frm.disable_save()
		frm.fields_dict.permanent_freeze.$input.addClass('btn-primary btn-md px-5').removeClass("btn-xs btn-default");
		frm.fields_dict.temporary_freeze.$input.addClass('btn-primary btn-md px-5').removeClass("btn-xs btn-default");
		frm.fields_dict.unfreeze.$input.addClass('btn-primary btn-md px-5').removeClass("btn-xs btn-default");
		if (!frm.doc.trade_license) {
			frappe.throw(__("Trade License not found."));
		}
        trade_license_set_details(frm)
    },

    permanent_freeze: function (frm) {

		frm.call({
			method: "save_freeze_details",
            doc: frm.doc,
            args: {
                status: "Permanent Freeze",
            },
			callback: function (r) {
				if (r.message) {
					trade_license.show_completion_dialog(
						__('Success'),
						__(`
							<div style="text-align: center;">
								<p style="margin: 0;">${__(r.message)}</p>
							</div>
						`),
						'Ok',
						() => frappe.set_route('/app/freeze-trade')
					);
				}
			}
		});
	},

    temporary_freeze: function (frm) {

		frm.call({
			method: "save_freeze_details",
			doc: frm.doc,
            args: {
                status: "Temporary Freeze",
            },
			callback: function (r) {
				if (r.message) {
					trade_license.show_completion_dialog(
						__('Success'),
						__(`
							<div style="text-align: center;">
								<p style="margin: 0;">${__(r.message)}</p>
							</div>
						`),
						'Ok',
						() => frappe.set_route('/app/freeze-trade')
					);
				}
			}
		});
	},

    unfreeze: function (frm) {

		frm.call({
			method: "save_freeze_details",
			doc: frm.doc,
            args: {
                status: "Active",
            },
			callback: function (r) {
				if (r.message) {
					trade_license.show_completion_dialog(
						__('Success'),
						__(`
							<div style="text-align: center;">
								<p style="margin: 0;">${__(r.message)}</p>
							</div>
						`),
						'Ok',
						() => frappe.set_route('/app/freeze-trade')
					);
				}
			}
		});
	},
});

function trade_license_set_details(frm) {

    if (frm.doc.trade_license) {
        frm.call({
            method: "set_freeze_details",
            doc: frm.doc,
            callback: function (r) {
            }
        })
    }
}