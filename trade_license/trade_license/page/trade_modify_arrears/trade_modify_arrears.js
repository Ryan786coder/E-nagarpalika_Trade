frappe.pages['trade-modify-arrears'].on_page_show = function(wrapper) {
	$(wrapper).empty();
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __('Trade Modify Arrears'),
		single_column: true
	});
	
	$(page.body).addClass("page-layout-main-section");
	page.start = 0;
	page.clear_actions();
	page.clear_menu();
	page.clear_custom_actions();

	$(`<h4 class="form-section-heading-fr-trd-md-arr">${__("Search Criteria")}</h4>`).appendTo(page.body);
	
	const filters = [
		{ fieldname: 'ulb_city_code', label: __('ULB'), fieldtype: 'Link', options: "ULB", reqd: true },
		{ fieldname: "registration_number", label: __("Registration Number"), fieldtype: "Data" },
		{ fieldname: 'application_no', label: __('Application Number'), fieldtype: 'Data' },

	];
	const filterGroup = $('<div class="row"></div>').appendTo(page.body);
	const filterFields = {};

	filters.forEach((filter) => {
		const fieldWrapper = $('<div class="col-md-3"></div>').appendTo(filterGroup);
		const field = frappe.ui.form.make_control({
			df: filter,
			parent: fieldWrapper,
			render_input: true,
		});
		field.refresh();


		filterFields[filter.fieldname] = field;
		page[filter.fieldname] = field;

		$(page.body).find(`.result-container-trd-md-arr`)
	});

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
		page["ulb_city_code"].set_value(r.message.for_value);
		}
		}
		});
	}

	const buttonGroup = $(`
        <div class="form-group row mt-4">
            <div class="col-sm-12 text-right">
                <button class="btn btn-outline-danger border border-danger clear-btn btn-md px-5 mr-2" id="clear_btn_trd_md_arr">${__('Clear')}</button>
                <button class="btn btn-primary search-btn btn-md px-5" id="search_btn_trd_md_arr">${__('Search')}</button>
				</div>
				</div>
				`).appendTo(page.body);
				
				$("#search_btn_trd_md_arr").on("click", () => {
					const ulb = page.ulb_city_code.get_value();
					const registration_number = page.registration_number.get_value();
					const application_no = page.application_no.get_value();
					if (!ulb) {
						frappe.msgprint({
							title: __('Warning'),
							indicator: 'orange',
							message: __('Please select ULB first.')
						});
						return;
					}
					if (!registration_number && !application_no) {
						frappe.msgprint({
							title: __('Warning'),
							indicator: 'orange',
							message: __('Please select Registration Number or Application Number')
						});
						return;
					}
					const filters = getFilterValues(filterFields);
		$(page.body).find(`.result-container-trd-md-arr`)
		if (registration_number ){searchTradeLicense(filters, page.current_page);}
		if (application_no && !registration_number){searchTradeApplication(filters, page.current_page);}
		
	});

	$("#clear_btn_trd_md_arr").on("click", () => {
		clearFilters(filterFields);
	});

	function getFilterValues(filters) {
		return Object.fromEntries(
			Object.entries(filters).map(([key, field]) => [key, field.get_value()]).filter(([, value]) => value)
		);
	}

	function clearFilters(filters) {
		Object.values(filters).forEach((field) => field.set_value(""));
		clearResults();
	}

	function clearResults() {
		page.body.find(".result-container-trd-md-arr").remove();
	}

	function displayResults(results, currentPage) {
		clearResults();
		const resultContainer = $('<div class="result-container-trd-md-arr"></div>').appendTo(page.body);
		resultContainer.css({ overflowX: "auto", });

		const columns = [
			{ id: 'name', name: __('Registration No'), width: 150, format: (value) => `<a href="#" class="trade-id-link" data-id="${value}">${value}</a>` },
			{ id: 'application_no', name: __('Application No'), width: 150,format: (value) => `<a href="#" class="application-id-link" data-id="${value}">${value}</a>`, editable: false },
			{ id: 'firm_name', name: __('Firm Name'), width: 200, editable: false },
			{ id: 'owner_name', name: __('Applicant Name'), width: 200, editable: false },
			{ id: 'address', name: __('Address'), width: 500, editable: false },
			{ id: 'mobile', name: __('Mobile No'), width: 120, editable: false }
		];

		const dataTable = new frappe.DataTable(resultContainer[0], {
			columns: columns,
			data: results['results'],
			layout: "fixed",
			serialNoColumn: false,
			noDataMessage: __("No Trade data found"),
		});

		resultContainer.on("click", ".trade-id-link", (e) => {
			e.preventDefault();
			const registration_id = $(e.currentTarget).data("id");

			frappe.new_doc("Trade Modify Arrear Correction", { registration_id: registration_id });
		});
		resultContainer.on("click", ".application-id-link", (e) => {
			e.preventDefault();
			const application_no = $(e.currentTarget).data("id");
			frappe.new_doc("Trade Modify Arrear Correction", { application_number: application_no });
		});

	}
	function searchTradeLicense(filters, currentPage) {

		// Calculate the `start` based on currentPage and page.limit
		const start = (currentPage - 1) * page.limit;
		frappe.call({
			method: "trade_license.trade_license.page.update_trade_master.update_trade_master.fetch_filtered_data",
			args: {
				filters: filters,
				start: start, // Pass the correct offset
				limit: page.limit, // Limit number of records per page
				freeze: true,
				freeze_message: __("Searching Result..."),
			},
			callback: (r) => {
				if (r.message) {
					displayResults(r.message, currentPage);
				}
			},
			error: () => {
				frappe.msgprint(__("An error occurred while searching. Please try again."));
			},
		});
	}
	function searchTradeApplication(filters, currentPage) {

		// Calculate the `start` based on currentPage and page.limit
		const start = (currentPage - 1) * page.limit;
		frappe.call({
			method: "trade_license.trade_license.page.trade_modify_arrears.trade_modify_arrears.get_application_details",
			args: {
				filters: filters,
				start: start, // Pass the correct offset
				limit: page.limit, // Limit number of records per page
				freeze: true,
				freeze_message: __("Searching Result..."),
			},
			callback: (r) => {
				if (r.message) {
					displayResults(r.message, currentPage);
				}
			},
			error: () => {
				frappe.msgprint(__("An error occurred while searching. Please try again."));
			},
		});
	}
};