frappe.pages['update-trade-master'].on_page_show = function (wrapper) {
	$(wrapper).empty();
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __('Update Trade Master Data'),
		single_column: true
	});

	$(page.body).addClass("page-layout-main-section");
	page.start = 0;
	page.clear_actions();
	page.clear_menu();
	page.clear_custom_actions();

	const filters = [
		{ fieldname: 'ulb_city_code', label: __('ULB'), fieldtype: 'Link', options: "ULB", reqd: true },
		{ fieldname: "registration_number", label: __("Registration Number"), fieldtype: "Data" },
		{ fieldname: "application_no", label: __("Application Number"), fieldtype: "Data" },
		{ fieldname: "mobile_number", label: __("Mobile Number"), fieldtype: "Data" },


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
                <button class="btn btn-outline-danger border border-danger clear-btn btn-md px-5 mr-2" id="clear_btn">${__('Clear')}</button>
                <button class="btn btn-primary search-btn btn-md px-5" id="search_btn">${__('Search')}</button>
            </div>
        </div>
    `).appendTo(page.body);

	$("#search_btn").on("click", () => {
		const ulb = page.ulb_city_code.get_value();
		if (!ulb) {
			frappe.msgprint({
				title: __('Warning'),
				indicator: 'orange',
				message: __('Please select ULB first.')
			});
			return;
		}
		const filters = getFilterValues(filterFields);
		searchTradeLicense(filters, page.current_page);
	});

	$("#clear_btn").on("click", () => {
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
		page.body.find(".result-container").remove();
	}

	function displayResults(results, currentPage) {
		clearResults();
		const resultContainer = $('<div class="result-container"></div>').appendTo(page.body);
		resultContainer.css({ overflowX: "auto", });

		const columns = [
			{ id: 'name', name: __('Registration No'), width: 200, format: (value) => `<a href="#" class="trade-id-link" data-id="${value}">${value}</a>` },
			{ id: 'application_no', name: __('Application No'), width: 200, editable: false },
			{ id: 'firm_name', name: __('Firm Name'), width: 200, editable: false },
			{ id: 'ward', name: __('Ward'), width: 120, editable: false },
			{ id: 'zone', name: __('Zone'), width: 120, editable: false },
			{ id: 'owner_name', name: __('Applicant Name'), width: 200, editable: false },
			{
				id: 'address',
				name: __('Address'),
				width: 500,
				editable: false,
				format: (value) => `<div style="white-space: normal; word-break: break-word;height: auto !important;overflow: visible !important;">${value || ''}</div>`
			},
			{ id: 'mobile', name: __('Mobile No'), width: 120, editable: false }
		];

		const dataTable = new frappe.DataTable(resultContainer[0], {
			columns: columns,
			data: results['results'],
			layout: "fixed",
			serialNoColumn: true,
			noDataMessage: __("No Trade data found"),
		});

		resultContainer.on("click", ".trade-id-link", (e) => {
			e.preventDefault();
			const registration_id = $(e.currentTarget).data("id");

			frappe.new_doc("Update Trade Master Data", { registration_id: registration_id });
		});

		const pagination_controls = $(`
            <div class="pagination-controls text-center mt-4">
                <button class="btn btn-secondary" id="prev_page">${__('Previous')}</button>
                <button class="btn btn-secondary" id="next_page">${__('Next')}</button>
            </div>
        `).appendTo(resultContainer);

		$("#prev_page").on("click", function () {
			if (page.current_page > 1) {
				page.current_page--; // Decrease the current page
				searchTradeLicense(getFilterValues(filterFields), page.current_page); // Call search with updated page
			}
		});

		$("#next_page").on("click", function () {
			page.current_page++; // Increase the current page
			searchTradeLicense(getFilterValues(filterFields), page.current_page); // Call search with updated page
		});

	}
	function searchTradeLicense(filters, currentPage) {
		clearResults();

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
};