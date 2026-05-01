frappe.pages['trade-arrear-correction-mis'].on_page_show = function(wrapper) {
	$(wrapper).empty();
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Trade Arrear Correction MIS Report"),
		single_column: true
	});

	$(page.body).addClass("page-layout-main-section");

	page.start = 0;
	page.clear_actions();
	page.clear_menu();
	page.clear_custom_actions();

	$(`<h4 class="form-section-heading-fr-trd-amc">${__("Search Criteria")}</h4>`).appendTo(page.body);

	const filters = [
		{ fieldname: 'ulb_city_code', label: __('ULB'), fieldtype: 'Link', options: "ULB", reqd: true },
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date", reqd: true, placeholder: 'Date' },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date", reqd: true, placeholder: 'Date' },
		{ fieldname: "registration_number", label: __("Registration Number"), fieldtype: "Data", reqd:false },
		{ fieldname: "demand_modification", label: __("Demand Modification"), fieldtype: "Check", reqd: false},
		{ fieldname: "credit_modification", label: __("Credit Modification"), fieldtype: "Check", reqd: false},

	];
	const filterGroup = $('<div class="row"></div>').appendTo(page.body);
	const filterFields = {};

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

	const demandCheckbox = filterFields['demand_modification'];
    const creditCheckbox = filterFields['credit_modification'];

    // Add event listeners to checkboxes
	demandCheckbox.set_value(1);
	
    demandCheckbox.$input.on("change", function() {
        if (this.checked) {
            creditCheckbox.set_value(0); // Uncheck credit_modification if demand_modification is checked
        }
    });

	creditCheckbox.$input.on("change", function() {
        if (this.checked) {
            demandCheckbox.set_value(0); 
        }
    });

	const buttonGroup = $(`
        <div class="form-group row mt-4">
            <div class="col-sm-12 text-right">
                <button class="btn btn-outline-danger border border-danger clear-btn btn-md px-5 mr-2" id="clear_btn_trd_amc">${__('Clear')}</button>
                <button class="btn btn-primary search-btn btn-md px-5" id="search_btn_trd_amc">${__('Search')}</button>
            </div>
        </div>
    `).appendTo(page.body);

	$("#search_btn_trd_amc").on("click", () => {
		const ulb = page.ulb_city_code.get_value();
		if (!ulb) {
			frappe.msgprint({
				title: __('Warning'),
				indicator: 'orange',
				message: __('Please select ULB first.')
			});
			return;
		}
		if (!validate_filters(page)) return;
		const filters = getFilterValues(filterFields);

		searchTrade(filters, page.current_page);
	});

	$("#clear_btn_trd_amc").on("click", () => {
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
		$(page.body).find(`.result-container-fn-fnm, .result-container-trd-amc, .transaction-table-trd-amc-dmnd,.transaction-table-trd-amc, .datatable-container-trd-amc, .transaction-header-trd-amc, .transaction-table-trd-amc-dl-dmnd`).remove();
	}

	function displayAddCreditResults(results, currentPage) {

		$(page.body).find(`.transaction-table-trd-amc , .transaction-table-trd-amc-dmnd , .transaction-table-trd-amc-dl-dmnd`).remove();

		const table_container = $(`<div class="transaction-table-trd-amc" style="margin-bottom: 50px;"></div>`).appendTo(page.body);
		const headerWrapper = $('<div class="transaction-header-trd-amc" style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;"></div>').appendTo(table_container);
		$(`<h4 style="color:#164897; margin-bottom: 20px;" class="form-section-heading-trd-amc"><u>${__('Credit Add')}</u></h4>`).appendTo(headerWrapper);

		const resultContainer = $('<div class="datatable-container-trd-amc"></div>').appendTo(table_container);
		
		if (!results || results.length === 0) {
            display_no_results_message(page);
            return;
        }
		
		const columns = [
			{ id: 'ulb', name: __('ULB'), width: 250, editable: false },
			{ id: 'trade_id', name: __('Trade ID'), width: 150, editable: false },
			{ id: 'trade_owner_name', name: __('Trade Owner Name'), width: 250, editable: false },
			{ id: 'ward', name: __('Ward'), width: 150, editable: false },
			{ id: 'zone', name: __('Zone'), width: 150, editable: false },
			{ id: 'shop_add', name: __('Shop Address'), width: 300, editable: false },
			{ id: 'mobile_number', name: __('Mobile Number'), width: 150, editable: false },
			{ id: 'year', name: __('Year'), width: 100, editable: false },
			{ id: 'month', name: __('Month'), width: 100, editable: false },
			{ id: 'fees', name: __('Fees'), width: 100, editable: false },
			{ id: 'pentalty', name: __('Penalty'), width: 100, editable: false },
			{ id: 'form_fees', name: __('Form Fees'), width: 100, editable: false },
		];

		const dataTable = new frappe.DataTable(resultContainer[0], {
			columns: columns,
			data: results,
			layout: "fixed",
			serialNoColumn: false,
			noDataMessage: __("No Trade data found"),
		});

		const filters = gather_filters(page);

		const downloadButtonsWrapperDetail = $('<div></div>').appendTo(headerWrapper);
		const downloadExcelButtonDetail = $(`<button class="btn btn-sm btn-primary" style="margin-right: 10px;"><i class="fa fa-file-excel-o" aria-hidden="true"></i> ${__('Excel')}</button>`).appendTo(downloadButtonsWrapperDetail);
		const downloadPdfButtonDetail = $(`<button class="btn btn-sm btn-primary"><i class="fa fa-file-pdf-o" aria-hidden="true"></i> ${__('PDF')}</button>`).appendTo(downloadButtonsWrapperDetail);

		downloadExcelButtonDetail.on('click', function () {
			downloadFile('excel', { ...filters, detail: true }, "createcredit");
		});

		downloadPdfButtonDetail.on('click', function () {
			downloadFile('pdf', { ...filters, detail: true }, "createcredit");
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
				searchTrade(getFilterValues(filterFields), page.current_page); // Call search with updated page
			}
		});

		$("#next_page").on("click", function () {
			page.current_page++; // Increase the current page
			searchTrade(getFilterValues(filterFields), page.current_page); // Call search with updated page
		});

	}


	function displayDeleteCreditResults(results, currentPage) {

		$(page.body).find(`.transaction-table-trd-del-crd , .transaction-table-trd-amc-dmnd , .transaction-table-trd-amc-dl-dmnd`).remove();

		const table_container = $(`<div class="transaction-table-trd-del-crd" style="margin-bottom: 50px;"></div>`).appendTo(page.body);
		const headerWrapper = $('<div class="transaction-header-trd-del-crd" style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;"></div>').appendTo(table_container);
		$(`<h4 style="color:#164897; margin-bottom: 20px;" class="form-section-heading-trd-del-crd"><u>${__('Credit Delete')}</u></h4>`).appendTo(headerWrapper);

		const resultContainer = $('<div class="datatable-container-trd-del-crd"></div>').appendTo(table_container);
		
		if (!results || results.length === 0) {
            display_no_results_message(page);
            return;
        }
		
		const columns = [
			{ id: 'ulb', name: __('ULB'), width: 250, editable: false },
			{ id: 'trade_id', name: __('Trade ID'), width: 150, editable: false },
			{ id: 'trade_owner_name', name: __('Trdae Owner Name'), width: 250, editable: false },
			{ id: 'ward', name: __('Ward'), width: 150, editable: false },
			{ id: 'zone', name: __('Zone'), width: 150, editable: false },
			{ id: 'shop_add', name: __('Shop Address'), width: 300, editable: false },
			{ id: 'mobile_number', name: __('Mobile Number'), width: 150, editable: false },
			{ id: 'amount', name: __('Amount'), width: 100, editable: false },
			{ id: 'credit_type', name: __('Credit Type'), width: 150, editable: false },
			{ id: 'deleted_by', name: __('Delete By'), width: 250, editable: false },
			{ id: 'delete_date', name: __('Delete Date'), width: 200, editable: false },
		];

		const dataTable = new frappe.DataTable(resultContainer[0], {
			columns: columns,
			data: results,
			layout: "fixed",
			serialNoColumn: false,
			noDataMessage: __("No Trade data found"),
		});

		const filters = gather_filters(page);

		const downloadButtonsWrapperDetail = $('<div></div>').appendTo(headerWrapper);
		const downloadExcelButtonDetail = $(`<button class="btn btn-sm btn-primary" style="margin-right: 10px;"><i class="fa fa-file-excel-o" aria-hidden="true"></i> ${__('Excel')}</button>`).appendTo(downloadButtonsWrapperDetail);
		const downloadPdfButtonDetail = $(`<button class="btn btn-sm btn-primary"><i class="fa fa-file-pdf-o" aria-hidden="true"></i> ${__('PDF')}</button>`).appendTo(downloadButtonsWrapperDetail);

		downloadExcelButtonDetail.on('click', function () {
			downloadFile('excel', { ...filters, detail: true}, "deletecredit");
		});

		downloadPdfButtonDetail.on('click', function () {
			downloadFile('pdf', { ...filters, detail: true }, "deletecredit");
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
				searchTrade(getFilterValues(filterFields), page.current_page); // Call search with updated page
			}
		});

		$("#next_page").on("click", function () {
			page.current_page++; // Increase the current page
			searchTrade(getFilterValues(filterFields), page.current_page); // Call search with updated page
		});

	}


	function displayAddDemandResults(results, currentPage) {

		$(page.body).find(`.transaction-table-trd-amc , .transaction-table-trd-del-crd, .transaction-table-trd-amc-dmnd `).remove();

		const table_container = $(`<div class="transaction-table-trd-amc-dmnd" style="margin-bottom: 50px;"></div>`).appendTo(page.body);
		const headerWrapper = $('<div class="transaction-header-trd-amc-dmnd" style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;"></div>').appendTo(table_container);
		$(`<h4 style="color:#164897; margin-bottom: 20px;" class="form-section-heading-trd-amc-dmnd"><u>${__('Demand Add')}</u></h4>`).appendTo(headerWrapper);
	
		const resultContainer = $('<div class="datatable-container-trd-amc-dmnd"></div>').appendTo(table_container);
		
		if (!results || results.length === 0) {
            display_no_results_message(page);
            return;
        }

		const columns = [
			{ id: 'ulb', name: __('ULB'), width: 250, editable: false },
			{ id: 'trade_id', name: __('Trade ID'), width: 150, editable: false },
			{ id: 'trade_owner_name', name: __('Trade Owner Name'), width: 200, editable: false },
			{ id: 'ward', name: __('Ward'), width: 150, editable: false },
			{ id: 'zone', name: __('Zone'), width: 150, editable: false },
			{ id: 'shop_add', name: __('Shop Address'), width: 300, editable: false },
			{ id: 'mobile_number', name: __('Mobile Number'), width: 150, editable: false },
			{ id: 'demand_type', name: __('Demand Type'), width: 100, editable: false },
			{ id: 'amount', name: __('Amount'), width: 100, editable: false },
			{ id: 'year', name: __('Year'), width: 100, editable: false },
			{ id: 'month', name: __('Month'), width: 80, editable: false }
		];
		const dataTable = new frappe.DataTable(resultContainer[0], {
			columns: columns,
			data: results,
			layout: "fixed",
			serialNoColumn: false,
			noDataMessage: __("No Trade data found"),
		});

		const filters = gather_filters(page);

		const downloadButtonsWrapperDetail = $('<div></div>').appendTo(headerWrapper);
		const downloadExcelButtonDetail = $(`<button class="btn btn-sm btn-primary" style="margin-right: 10px;"><i class="fa fa-file-excel-o" aria-hidden="true"></i> ${__('Excel')}</button>`).appendTo(downloadButtonsWrapperDetail);
		const downloadPdfButtonDetail = $(`<button class="btn btn-sm btn-primary"><i class="fa fa-file-pdf-o" aria-hidden="true"></i> ${__('PDF')}</button>`).appendTo(downloadButtonsWrapperDetail);

		downloadExcelButtonDetail.on('click', function () {
			downloadFile('excel', { ...filters, detail: true }, "createdemand");
		});

		downloadPdfButtonDetail.on('click', function () {
			downloadFile('pdf', { ...filters, detail: true }, "createdemand");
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
				searchTrade(getFilterValues(filterFields), page.current_page); // Call search with updated page
			}
		});

		$("#next_page").on("click", function () {
			page.current_page++; // Increase the current page
			searchTrade(getFilterValues(filterFields), page.current_page); // Call search with updated page
		});

	}

	function displayDeleteDemandResults(results, currentPage) {

		$(page.body).find(`.transaction-table-trd-amc-dl-dmnd, .transaction-table-trd-amc , .transaction-table-trd-del-crd`).remove();

		const table_container = $(`<div class="transaction-table-trd-amc-dl-dmnd" style="margin-bottom: 50px;"></div>`).appendTo(page.body);
		const headerWrapper = $('<div class="transaction-header-trd-amc-dl-dmnd" style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;"></div>').appendTo(table_container);
		$(`<h4 style="color:#164897; margin-bottom: 20px;" class="form-section-heading-trd-amc-dl-dmnd"><u>${__('Demand Delete')}</u></h4>`).appendTo(headerWrapper);
		const resultContainer = $('<div class="datatable-container-trd-amc-dl-dmnd"></div>').appendTo(table_container);
		
		if (!results || results.length === 0) {
            display_no_results_message(page);
            return;
        }
		const columns = [
			{ id: 'ulb', name: __('ULB'), width: 250, editable: false },
			{ id: 'trade_id', name: __('Trade ID'), width: 150, editable: false },
			{ id: 'trade_owner_name', name: __('Trade Owner Name'), width: 250, editable: false },
			{ id: 'ward', name: __('Ward'), width: 150, editable: false },
			{ id: 'zone', name: __('Zone'), width: 150, editable: false },
			{ id: 'shop_add', name: __('Shop Address'), width: 300, editable: false },
			{ id: 'mobile_number', name: __('Mobile Number'), width: 150, editable: false },
			{ id: 'demand_type', name: __('Demand Type'), width: 100, editable: false },
			{ id: 'amount', name: __('Amount'), width: 100, editable: false }
		];

		const dataTable = new frappe.DataTable(resultContainer[0], {
			columns: columns,
			data: results || [],
			layout: "fixed",
			serialNoColumn: false,
			noDataMessage: __("No Trade data found"),
		});

		const filters = gather_filters(page);

		const downloadButtonsWrapperDetail = $('<div></div>').appendTo(headerWrapper);
		const downloadExcelButtonDetail = $(`<button class="btn btn-sm btn-primary" style="margin-right: 10px;"><i class="fa fa-file-excel-o" aria-hidden="true"></i> ${__('Excel')}</button>`).appendTo(downloadButtonsWrapperDetail);
		const downloadPdfButtonDetail = $(`<button class="btn btn-sm btn-primary"><i class="fa fa-file-pdf-o" aria-hidden="true"></i> ${__('PDF')}</button>`).appendTo(downloadButtonsWrapperDetail);

		downloadExcelButtonDetail.on('click', function () {
			downloadFile('excel', { ...filters, detail: true }, "deletedemand");
		});

		downloadPdfButtonDetail.on('click', function () {
			downloadFile('pdf', { ...filters, detail: true }, "deletedemand");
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
				searchTrade(getFilterValues(filterFields), page.current_page); // Call search with updated page
			}
		});

		$("#next_page").on("click", function () {
			page.current_page++; // Increase the current page
			searchTrade(getFilterValues(filterFields), page.current_page); // Call search with updated page
		});

	}



	function gather_filters(page) {
		const filters_field = {};
		filters.forEach(filter => {
			filters_field[filter.fieldname] = page[filter.fieldname].get_value();
		});
		return filters_field;
	}


	function downloadFile(format, filters, status) {
		const api_url = '/api/method/trade_license.trade_license.page.trade_arrear_correction_mis.trade_arrear_correction_mis.fetch_modified_create_credit_data';

		const data = { ...filters };
		if (status === 'deletecredit'){
			data.for_credit_delete = true;
		}
		else if (status === 'createcredit'){
			data.for_create_credit=true;
		}
		else if (status === 'createdemand'){
			data.for_create_demand = true;
		}
		else if (status === 'deletedemand'){
			data.for_demand_delete=true;
		}

		if (format === 'excel') {
			
			data.for_excel = true;
			
		} else if (format === 'pdf') {
			data.for_credit_delete = true;
			data.for_pdf = true;
			
		}

		open_url_post(api_url, data);
	}


	function validate_filters(page) {
		const ulb_city_code = page.ulb_city_code.get_value();
		const from_date = page.from_date.get_value();
		const to_date = page.to_date.get_value();
		// const registration_number = page.registration_number.get_value();

		if (!ulb_city_code) {
			frappe.msgprint({
				title: __('Missing Data'),
				indicator: 'red',
				message: __('Please select the ULB before searching.')
			});
			return false;
		}
		// if (!registration_number) {
		// 	frappe.msgprint({	
		// 		title: __('Missing Data'),
		// 		indicator: 'red',
		// 		message: __('Please select the Registration Number before searching.')
		// 	});
		// 	return false;
		// }
		if (!from_date || !to_date) {
			frappe.msgprint({
				title: __('Missing Data'),
				indicator: 'red',
				message: __('Please select the From Date and To Date before searching.')
			});
			return false;
		}

		if (from_date > to_date) {
			frappe.msgprint(__('From Date cannot be greater than To Date'));
			return false;
		}
		return true;
	}

	function searchTrade(filters, currentPage) {
		clearResults();
		
		if (filters['credit_modification'] === 1 || filters['demand_modification'] === 1){
			const start = (currentPage - 1) * page.limit;
			frappe.call({
				method: "trade_license.trade_license.page.trade_arrear_correction_mis.trade_arrear_correction_mis.fetch_modified_create_credit_data",
				args: {
					...filters,
					start: start, // Pass the correct offset
					limit: page.limit, // Limit number of records per page
				},
				freeze: true,
				freeze_message: __("Loading Modified Data..."),
				callback: (r) => {
					
					if (r.message.status === "credit_record") {
						page.total_results_detail = r.message.total_results;

						displayAddCreditResults(r.message.results[0], currentPage);
						displayDeleteCreditResults(r.message.results[1], currentPage)
					}
					else if (r.message.status === "demand_record"){
						
						displayAddDemandResults(r.message.results[0], currentPage);
						displayDeleteDemandResults(r.message.results[1], currentPage);
					}
				},
				error: () => {
					frappe.msgprint(__("An error occurred while searching. Please try again."));
				},
			});
		}
		else {
			frappe.msgprint(__("Please select at least one modification type: Demand or Credit."));
		}
		
	}

	function display_no_results_message(page) {
        const result_container_fn_fnm = $('<div class="result-container-fn-fnm"></div>').appendTo(page.body);
        result_container_fn_fnm.append(`<p class="text-center">${__('No results found for the given filters.')}</p>`);
    }
};