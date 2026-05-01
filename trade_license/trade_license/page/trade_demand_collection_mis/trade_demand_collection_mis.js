frappe.pages['trade_demand_collection_mis'].on_page_show = function(wrapper) {
	$(wrapper).empty();
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __('Ward Wise Demand VS Collection Report'),
		single_column: true
	});

	$(page.body).addClass("page-layout-main-section");

	page.start = 0;
	page.clear_actions();
	page.clear_menu();
	page.clear_custom_actions();

	$(`<h4 class="form-section-heading-fm-trd-itm">${__("Search Criteria")}</h4>`).appendTo(page.body);

	const filters = [
		{ 
			fieldname: "year", 
			label: __("Year"), 
			fieldtype: "Link", 
			options: "Fiscal Year",
			reqd: true,
			default: frappe.sys_defaults.fiscal_year 
		},
		{ 
			fieldname: "ward", 
			label: __("Ward"), 
			fieldtype: "Link",  
			options: "Ward",
			get_query: function () {
				return {
					query: "property_tax.controllers.queries.get_ward_filter",
					filters: {
						"ulb_city_code": page.ulb_city_code.get_value()
					}
				};
			}
		},
		{ 
			fieldname: 'ulb_city_code', 
			label: __('ULB'), 
			fieldtype: 'Link', 
			options: "ULB", 
			reqd: true
		}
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

		$(page.body).find(`.pagination-controls-trd-itm, .datatable-container-trd-itm, .form-section-heading-trd-itm, .transaction-header-trd-itm, .transaction-table-trd-itm
			.form-section-heading-fm-trd-itm, #clear_btn_trd_itm `)
	});
	const buttonGroup = $(`
        <div class="form-group row mt-4">
            <div class="col-sm-12 text-right">
                <button class="btn btn-outline-danger border border-danger clear-btn btn-md px-5 mr-2" id="clear_btn_trd_itm">${__('Clear')}</button>
                <button class="btn btn-primary search-btn btn-md px-5" id="search_btn_trd_itm">${__('Search')}</button>
            </div>
        </div>
    `).appendTo(page.body);
	$("#search_btn_trd_itm").on("click", () => {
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

		$(page.body).find(`.pagination-controls-trd-itm, .datatable-container-trd-itm, .form-section-heading-trd-itm, .transaction-header-trd-itm, .transaction-table-trd-itm
			.form-section-heading-fm-trd-itm, #clear_btn_trd_itm `)

		searchTrade(filters, page.current_page);
	});

	$("#clear_btn_trd_itm").on("click", () => {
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
		page.body.find(".transaction-table-trd-itm").remove();
	}

	function displayResults(results, currentPage) {

		$(page.body).find(`.pagination-controls-trd-itm, .datatable-container-trd-itm, .form-section-heading-trd-itm, .transaction-header-trd-itm, .transaction-table-trd-itm
			.form-section-heading-fm-trd-itm`).remove(); 

		const table_container = $(`<div class="transaction-table-trd-itm" style="margin-bottom: 50px;"></div>`).appendTo(page.body);
		const headerWrapper = $('<div class="transaction-header-trd-itm" style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;"></div>').appendTo(table_container);
		$(`<h4 style="color:#164897; margin-bottom: 20px;" class="form-section-heading-trd-itm"><u>MIS For  ${results[0].start_date}  to  ${results[0].end_date}</u></h4>`).appendTo(headerWrapper);

		const resultContainer = $('<div class="datatable-container-trd-itm"></div>').appendTo(table_container);

		const columns = [
			{ id: 'ward', name: __('Ward'), width: 200, editable: false },
			{ id: 'total_traders', name: __('Total Traders'), width: 230, editable: false },
			{ id: 'total_demand', name: __('Total Demand'), width: 230, editable: false },
			{ id: 'total_arrears', name: __('Total Arrears'), width: 230, editable: false },
			{ id: 'total_collection', name: __('Total Collection'), width: 240, editable: false },
			{ id: 'total_net_balance', name: __('Total Net Balance'), width: 250, editable: false },
		];
		
		const recordData = (results && results[0] && Array.isArray(results[0].records)) ? results[0].records : [];
		
		const dataTable = new frappe.DataTable(resultContainer[0], {
			columns: columns,
			data: recordData, 
			layout: "fixed",
			serialNoColumn: true,
			noDataMessage: __("No Trade data found"),
		});

		const filters = gather_filters(page);

		const downloadButtonsWrapperDetail = $('<div></div>').appendTo(headerWrapper);
		const downloadExcelButton = $(`<button class="btn btn-sm btn-primary" style="margin-right: 10px;"><i class="fa fa-file-excel-o" aria-hidden="true"></i> ${__('Excel')}</button>`).appendTo(downloadButtonsWrapperDetail);
		const downloadPdfButtonDetail = $(`<button class="btn btn-sm btn-primary"><i class="fa fa-file-pdf-o" aria-hidden="true"></i> ${__('PDF')}</button>`).appendTo(downloadButtonsWrapperDetail);
		downloadPdfButtonDetail.on('click', function () {
			downloadFile('pdf', { ...filters, detail: true });
		});
		       
		downloadExcelButton.on('click', function () {
            downloadFile('excel', { ...filters });
        });
		
		const pagination_controls = $(`
            <div class="pagination-controls-trd-itm text-center mt-4">
                <button class="btn btn-secondary" id="prev_page">${__('Previous')}</button>
                <button class="btn btn-secondary" id="next_page">${__('Next')}</button>
            </div>
        `).appendTo(resultContainer);

		$("#prev_page").on("click", function () {
			if (page.current_page > 1) {
				page.current_page--; 
				searchTrade(getFilterValues(filterFields), page.current_page);
			}
		});

		$("#next_page").on("click", function () {
			page.current_page++; 
			searchTrade(getFilterValues(filterFields), page.current_page); 
		});

	}

	function gather_filters(page) {
		const filters_field = {};
		filters.forEach(filter => {
			const value = page[filter.fieldname].get_value();
			filters_field[filter.fieldname] = value ? value : "";
		});
		return filters_field;
	}

	function downloadFile(format, filters) {
		const api_url = '/api/method/trade_license.trade_license.page.trade_demand_collection_mis.trade_demand_collection_mis.trade_ward_wise_demand_vs_collection';

		const data = { ...filters };

		if (format === 'excel') {
            data.for_excel = true;
        } else if (format === 'pdf') {
            data.for_pdf = true;
        }
		open_url_post(api_url, data);
	}

	function searchTrade(filters, currentPage) {
		clearResults();
		const start = (currentPage - 1) * page.limit;
		frappe.call({
			method: "trade_license.trade_license.page.trade_demand_collection_mis.trade_demand_collection_mis.trade_ward_wise_demand_vs_collection",
			args: {
				...filters,
				start: start,
				limit: page.limit,
			},
			freeze: true,
			freeze_message: __("Loading Data..."),
			callback: (r) => {
				if (r.message) {
					page.total_results_detail = r.message.total_results;
					displayResults(r.message, currentPage);
				}
			},
			error: () => {
				frappe.msgprint(__("An error occurred while searching. Please try again."));
			},
		});
	}
}