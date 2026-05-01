frappe.pages['trade_correction_delete_mis'].on_page_show = function (wrapper) {
	$(wrapper).empty();
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __('Trade Receipt/Certificate Delete MIS'),
		single_column: true
	});

	$(page.body).addClass("page-layout-main-section");

	page.start = 0;
	page.clear_actions();
	page.clear_menu();
	page.clear_custom_actions();

    const filters = [
        {
            fieldname: 'ulb_city_code', label: __('ULB'), fieldtype: 'Link', options: "ULB", reqd: true
        },
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date", reqd: true},
        { fieldname: "to_date", label: __("To Date"), fieldtype: "Date", reqd: true},
        { fieldname: "deleted_by_user_id", label: __("Deleted By User ID"), fieldtype: "Data" },
        {
            fieldname: "delete_type",
            label: __("Delete Type"),
            fieldtype: "Select",
            options: [
                "Certificate",
                "Receipt"
            ],
            default: "Receipt",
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
	});
	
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
		if (!validate_filters(page)) return;
		const filters = getFilterValues(filterFields);

		searchTrade(filters, page.current_page);
	});

	$("#clear_btn").on("click", () => {
		clearFilters(filterFields);
		page.body.find('.transaction-table').remove();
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
		page.body.find(".transaction-table").remove();
	}

	function getColumns(deleteType) {

		const columns = [
            { id: 'registration_number', name: __('Registration Number'), width: 150, editable: false },
            { id: 'trader_name', name: __('Trader Name'), width: 180, editable: false },
            { id: 'amount', name: __('Amount'), width: 120, editable: false },
            { id: 'deleted_by_user_id', name: __('Deleted By User ID'), width: 150, editable: false },
            { id: 'deleted_by_name', name: __('Deleted By Name'), width: 180, editable: false },
            { id: 'reason', name: __('Reason'), width: 200, editable: false },
            { id: 'date', name: __('Date'), width: 120, editable: false },
            { id: 'time', name: __('Time'), width: 120, editable: false }
        ];

        if (deleteType === "Certificate") {
            columns.push({ id: 'certificate_no', name: __('Certificate Number'), width: 150, editable: false });
        } else if (deleteType === "Receipt") {
            columns.push({ id: 'receipt_number', name: __('Receipt Number'), width: 150, editable: false });
        }
        
        return columns;
	}

	function displayResults(results, currentPage, deleteType) {
		$(page.body).find('.transaction-table').remove();

		const table_container = $(`<div class="transaction-table" style="margin-bottom: 50px;"></div>`).appendTo(page.body);
		const headerWrapper = $('<div class="transaction-header" style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;"></div>').appendTo(table_container);
		$(`<h4 style="color:#164897; margin-bottom: 20px;" class="form-section-heading"><u>${__('Trade Receipt/Certificate Delete MIS')}</u></h4>`).appendTo(headerWrapper);

		const resultContainer = $('<div class="datatable-container"></div>').appendTo(table_container);


        const columns = getColumns(deleteType);
        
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
			if(results.length>0){
             
			downloadFile('excel', { ...filters, detail: true });
			  } else {
                frappe.throw(__("No data to export"));

                
            }
            
		});

		downloadPdfButtonDetail.on('click', function () {
			if(results.length>0){
			downloadFile('pdf', { ...filters, detail: true });
				  } else {
                frappe.throw(__("No data to export"));

                
            }
		});

		const pagination_controls = $(`
            <div class="pagination-controls text-center mt-4">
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
			filters_field[filter.fieldname] = page[filter.fieldname].get_value();
		});
		return filters_field;
	}

	function downloadFile(format, filters) {
		const api_url = '/api/method/trade_license.trade_license.page.trade_correction_delete_mis.trade_correction_delete_mis.get_deleted_receipts_list';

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
		const delete_type = page.delete_type.get_value();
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
		if (!delete_type) {
			frappe.msgprint({
				title: __('Missing Data'),
				indicator: 'red',
				message: __('Please select the Delete Type before searching.')
			});
			return false;
		}
		return true;
	}

	function searchTrade(filters, currentPage) {
		clearResults();

		const start = (currentPage - 1) * page.limit;
		const deleteType = filters.delete_type || "Receipt"; 
		
		frappe.call({
			method: "trade_license.trade_license.page.trade_correction_delete_mis.trade_correction_delete_mis.get_deleted_receipts_list",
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
					displayResults(r.message, currentPage, deleteType);
				}
			},
			error: () => {
				frappe.msgprint(__("An error occurred while searching. Please try again."));
			},
		});
	}
};