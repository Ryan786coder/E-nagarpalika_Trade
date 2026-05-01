frappe.pages['trade_cash_desk_view'].on_page_show = function(wrapper) {
	$(wrapper).empty();
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __('Cash Desk'),
		single_column: true
	});
	const filters = [
		{ fieldname: 'ulb', label: __('ULB'), fieldtype: 'Link', options: "ULB",reqd: true},
		{ fieldname: "trade_license", label: __("Registration No") , fieldtype: "Data" },
		{ fieldname: "trade_application", label: __("Trade Application No") , fieldtype: "Data" },
		 { fieldname: "trader_name", label: __("Trader Name"), fieldtype: "Data" },
		{ fieldname: "mobile", label: __("Mobile Number"), fieldtype: "Data" },
		{ fieldname: "ward", label: __("Ward"), fieldtype: "Link",options:"Ward" },
		{ fieldname: "firm_name", label: __("Firm Name"), fieldtype: "Data" },		
		{ fieldname: "street", label: __("Street"), fieldtype: "Data" },
		{ fieldname: "house_no", label: __("House No"), fieldtype: "Data" }
		];
	
	frappe.require('assets/enp_theme/js/enp_report.js', function () {
		let method = "trade_license.trade_license.page.trade_cash_desk_view.trade_cashdesk.get_cashdesk_records";
		let table_title = __("Application Details");
		let page_template = "trade_cashdesk"
		const columns = [
			{
				id: 'trade_license',
				name: __('Registration No'),
				width: 200,
				format: (value, row) => {
					const colorStyle = row[12].content ? 'color: red;' : '';
					return value ?
					`<a href="#" class="trade_license-id" data-id="${value}" style="${colorStyle}">${value}</a>`
					: '';
				},
				editable: false
			},
			{
				id: 'reference_document',
				name: __('Application No'),
				width: 200,
				format: (value, row) => {
					return value 
					? `<a class="application-id" data-id="${value}">${value}</a>` 
					: '';
				},
				editable: false
			},
			{ id: 'applicant_name', name: __('Applicant Name'),width:150, editable: false },
			{ id: 'firm_name', name: __('Firm Name'),width:150, editable: false },
			{ id: 'mobile', name: __('Mobile Number'),width:150, editable: false },
			{ id: 'ward', name: __('Ward'),width:150, editable: false },
			{ id: 'zone', name: __('Zone'),width:150, editable: false },
			{ id: 'houseplotbuilding_no', name: __('House No'),width:180, editable: false },
			{ id: 'street', name: __('Street'),width:180, editable: false },
			{ id: 'status', name: __('Status'),width:150, editable: false, hidden: true },
			{ id: 'correction_required', name: __('Correction Required'), width: 150, hidden: true, editable: false }
		];
		enp_reportPage.set_call_data(filters,method,table_title,columns,page_template);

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

        const button_wrapper = enp_reportPage.filters_load(page, filters);
		$('.search-btn').on('click', function () {
			page.current_page = 1;
			page.page_size = 50;
            const filters_data = enp_reportPage.get_filter_values(page, filters);
			enp_reportPage.fetch_data(page, filters_data, method).then((data) => {
                enp_reportPage.store_data(data);
				let table_title = __("Application Details");
				const table_wrapper = enp_reportPage.render_table(page, table_title);
				const table = $('.total-section').html($(frappe.render_template('trade_cashdesk', {"data":data})));
				$(".button-container").hide();
				enp_reportPage.set_datatable(table,columns,data);
				const pagination = enp_reportPage.update_pagination(page,table)
				$(table).on('click', '.application-id', function (e) {
					e.preventDefault();
					const trade_application_id = $(this).attr('data-id');
						frappe.new_doc("Trade Cash Desk", {
							consumer_number: "",
							application_no:trade_application_id,
							ulb: filters_data.ulb
						});
				});
				$(table).on('click','.trade_license-id', function (e) {
					e.preventDefault();
					const registration_no = $(this).attr('data-id');
					const rowData = data.find(row => String(row.trade_license) === String(registration_no));
					const correctionRequiredCount = data.filter(row => row.correction_required).length;

					if (rowData && String(rowData.status) === "Temporary Freeze" || String(rowData.status) === "Permanent Freeze") {
						frappe.msgprint({
							title: __("Error"),
							message: __("This License Number is frozen. Please contact the authorized department for assistance."),
							indicator: 'red'
						});
						return;
					}
					else if (rowData && rowData.correction_required) {
						
						trade_license.getRedFlagFieldsAndOpenDialog("Trade License Master", registration_no, correctionRequiredCount, page);
						}
					else if (rowData.status == "Active"  || rowData.status == "Unfreeze") {
						frappe.new_doc("Trade Cash Desk", {
							consumer_number: registration_no,
							ulb:filters_data.ulb,
							application_no:""
						});
					}
				});
			});
		});
	});
}
