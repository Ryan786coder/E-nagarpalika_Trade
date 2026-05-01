frappe.pages["trade_certificate"].on_page_show = function (wrapper) {
	$(wrapper).empty();
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Generate Certificate"),
		single_column: true,
	});

	page.start = 0;
	page.clear_actions();
	page.clear_menu();
	page.clear_custom_actions();

	let rowClicked = false;

	const filters = [
		{ fieldname: 'ulb', label: __('ULB'), fieldtype: 'Link', options: "ULB", reqd: true },
		{ fieldname: 'fiscal_year', label: __('Fiscal Year'), fieldtype: 'Link', options: "Fiscal Year", reqd: true },
		{ fieldname: "registration_no", label: __("Registration Number"), fieldtype: "Data" },
		{ fieldname: "applicant_name", label: __("Applicant Name"), fieldtype: "Data" },
		{ fieldname: "firm_name", label: __("Firm Name"), fieldtype: "Data" },
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date" },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date" },
		{ fieldname: "mobile_number", label: __("Mobile Number"), fieldtype: "Data", length: 10 },
	];

	 if(frappe.session.user!="Administrator") {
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
					page["ulb"].set_value(r.message.for_value);
				}
				}
				});
			}

		//based on current date fetch fiscal year automatically
		const today = frappe.datetime.get_today();
		frappe.call({
			method: "erpnext.accounts.utils.get_fiscal_year",
			args: {
				date: today
			},
			callback: function(response) {
				if (response.message) {
					let fiscal_year = response.message[0];
					page.fiscal_year.set_value(fiscal_year);		
				}
			}
		});


	frappe.require("assets/enp_theme/js/enp_report.js", function () {
		const buttonWrapper = enp_reportPage.filters_load(page, filters);

		$(".search-btn").on("click", function () {

			const ulb = page.ulb.get_value();
			if (!ulb) {
				frappe.msgprint({
					title: __('Warning'),
					indicator: 'orange',
					message: __('Please select ULB first.')
				});
				return;
			}


			const fiscal_year = page.fiscal_year.get_value();
			if (!fiscal_year) {
				frappe.msgprint({
					title: __('Warning'),
					indicator: 'orange',
					message: __('Please select Fiscal Year.')
				});
				return;
			}

			const filtersData = enp_reportPage.get_filter_values(page, filters);
			let method = "trade_license.trade_license.page.trade_certificate.trade_certificate.get_certificate_details";
			const table_title = __("License Details");
			let page_template = ""
			const columns = [
				{ id: "name", name: __("Registration Number"), width: 250, editable: false },
				{ id: "owner_name", name: __("Applicant Name"), width: 280, editable: false },
				{ id: "firm_name", name: __("Firm Name"), width: 280, editable: false },
				{ id: "receipt_no", name: __("Receipt Number"), width: 280, editable: false },
				{ id: "payment_mode", name: __("Payment Mode"), width: 200, editable: false },
			];
			enp_reportPage.set_call_data(filters, method, table_title, page_template, columns);

			enp_reportPage
				.fetch_data(page, filtersData, method)
				.then((data) => {
					enp_reportPage.store_data(data);

					const tableTitle = __("Certificate Details");
					const tableWrapper = enp_reportPage.render_table(page, tableTitle);
					$(".button-container").hide();

					const table = $(".total-section");

					enp_reportPage.set_datatable(table, columns, data);

					$(".dt-dropdown").hide();
					$(".dt-dropdown__toggle").hide();

					$(table).on("click", ".dt-row", function (event) {
						if (rowClicked) return;
						const rowIndex = $(this).data("row-index");
						if (rowIndex === undefined) return;
						const rowData = data[rowIndex];

						if (rowData) {
							$(".button-container").hide();
							$(".form-section-heading").hide();
							enp_reportPage.set_datatable(table, columns, [data[rowIndex]]);
							$(".filter_group").hide();
							$(".dt-dropdown").hide();
							$(".dt-dropdown__toggle").hide();
							addCertificateActions(table, rowData);
						}

						$(buttonWrapper).hide();
						$(".col-md-2").hide();
						$(".filter_group").hide();

						rowClicked = true;
					});
				});
		});

		$("#clear_btn").on("click", function () {
			$(".total-section").remove();
			$(".total-collection").remove();
			rowClicked = false;
		});
	});
		
	function addCertificateActions(table, rowData) {
		const actionsHtml = `
			<div style="display: flex; gap: 20px;">
				<button class="btn btn-primary download-btn" data-language="en">${__("Download in English")}</button>
			</div>
		`;

		$(table).after(actionsHtml);

		$(".download-btn").on("click", function () {
		const language = $(this).data("language");
		if (!rowData.name) {
			frappe.msgprint(__("Registration Number is missing."));
			return;
		}

		trade_license.get_certificate(rowData.certificate_link, language);
		});
	}
};