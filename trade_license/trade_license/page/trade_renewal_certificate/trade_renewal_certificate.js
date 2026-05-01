frappe.pages['trade-renewal-certificate'].on_page_show = function(wrapper) {
	$(wrapper).empty();
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __('Trade Renewal Certificate MIS'),
		single_column: true
	});
	$(page.body).addClass("page-layout-main-section");

	page.clear_actions();
	page.clear_menu();
	page.clear_custom_actions();

	$(`<h4 class="form-section-heading-fr-trd-crt-rnew">${__("Search Criteria")}</h4>`).appendTo(page.body);

	const filters = [
		{ fieldname: 'ulb_city_code', label: __('ULB'), fieldtype: 'Link', options: "ULB", reqd: true },
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date", reqd: true, placeholder: 'Date' },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date", reqd: true, placeholder: 'Date' },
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
	const buttonGroup = $(`
        <div class="form-group row mt-4">
            <div class="col-sm-12 text-right">
                <button class="btn btn-outline-danger border border-danger clear-btn btn-md px-5 mr-2" id="clear_btn_trd_crt_rnew">${__('Clear')}</button>
                <button class="btn btn-primary search-btn btn-md px-5" id="search_btn_trd_crt_rnew">${__('Search')}</button>
            </div>
        </div>
    `).appendTo(page.body);

	$("#search_btn_trd_crt_rnew").on("click", () => {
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
		
		searchTrade(filters);
	});

	$("#clear_btn_trd_crt_rnew").on("click", () => {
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
		page.body.find(".result-container-trd-crt-rnew").remove();
		page.body.find(".datatable-container-trd-crt-rnew").remove();
		page.body.find(".transaction-header-trd-crt-rnew").remove();
	}

	function displayResults(results) {
		
		$(page.body).find(`.result-container-trd-crt-rnew, .transaction-table-trd-crt-rnew`).remove(); 

		const table_container = $(`<div class="transaction-table-trd-crt-rnew" style="margin-bottom: 50px;"></div>`).appendTo(page.body);
		const headerWrapper = $('<div class="transaction-header-trd-crt-rnew" style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;"></div>').appendTo(table_container);
		$(`<h4 style="color:#164897; margin-bottom: 20px;" class="form-section-heading-trd-crt-rnew"><u>${__('Certificate Count')}</u></h4>`).appendTo(headerWrapper);

		const resultContainer = $('<div class="datatable-container-trd-crt-rnew"></div>').appendTo(table_container);

		const columns = [
			{ id: 'status', name: __('Status'), width: 250, editable: false },
			{ id: 'count', name: __('Count'), width: 250, editable: false }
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
			downloadFile('excel', { ...filters, detail: true });
		});

		downloadPdfButtonDetail.on('click', function () {
			downloadFile('pdf', { ...filters, detail: true });
		});
	}


	function gather_filters(page) {
		const filters_field = {};
		filters.forEach(filter => {
			filters_field[filter.fieldname] = page[filter.fieldname].get_value();
		});
		return filters_field;
	}


	function downloadFile(format, filters) {
		const api_url = '/api/method/trade_license.trade_license.page.trade_renewal_certificate.trade_renewal_certificate.fetch_trd_crtf_renew_filtered_data';

		const data = { ...filters };

		if (format === 'excel') {
			data.for_excel = true;
		} else if (format === 'pdf') {
			data.for_pdf = true;
		}

		open_url_post(api_url, data);
	}


	function validate_filters(page) {
		const ulb_city_code = page.ulb_city_code.get_value();
		const from_date = page.from_date.get_value();
		const to_date = page.to_date.get_value();

		if (!ulb_city_code) {
			frappe.msgprint({
				title: __('Missing Data'),
				indicator: 'red',
				message: __('Please select the ULB before searching.')
			});
			return false;
		}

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

	function searchTrade(filters) {
		clearResults();

		frappe.call({
			method: "trade_license.trade_license.page.trade_renewal_certificate.trade_renewal_certificate.fetch_trd_crtf_renew_filtered_data",
			args: {
				...filters,
			},
			freeze: true,
			freeze_message: __("Loading Cretificate Data..."),
			callback: (r) => {
				
				if (r.message) {
					page.total_results_detail = r.message.total_results;
					displayResults(r.message);
				}
			},
			error: () => {
				frappe.msgprint(__("An error occurred while searching. Please try again."));
			},
		});
	}

};