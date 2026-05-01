frappe.pages['new_application_level_mis'].on_page_show = function(wrapper) {
	$(wrapper).empty();
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __('Trade New Application MIS'),
		single_column: true
	});
	$(page.body).addClass("page-layout-main-section");

	page.clear_actions();
	page.clear_menu();
	page.clear_custom_actions();

	$(`<h4 class="form-section-heading-fr-trd-nal-mis">${__("Search Criteria")}</h4>`).appendTo(page.body);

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
                <button class="btn btn-outline-danger border border-danger clear-btn btn-md px-5 mr-2" id="clear_btn_trd_nal_mis">${__('Clear')}</button>
                <button class="btn btn-primary search-btn btn-md px-5" id="search_btn_trd_nal_mis">${__('Search')}</button>
            </div>
        </div>
    `).appendTo(page.body);

	$("#search_btn_trd_nal_mis").on("click", () => {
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

	$("#clear_btn_trd_nal_mis").on("click", () => {
		clearFilters(filterFields);
		page.body.find('.transaction-table-trd-nal-mis').remove();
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
		page.body.find(".result-container-trd-nal-mis").remove();
	}

	function displayResults(results) {
		$(page.body).find(`.result-container-trd-nal-mis, .transaction-table-trd-nal-mis`).remove(); 

		const table_container = $(`<div class="transaction-table-trd-nal-mis" style="margin-bottom: 50px;"></div>`).appendTo(page.body);
		const headerWrapper = $('<div class="transaction-header-trd-nal-mis" style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;"></div>').appendTo(table_container);
		$(`<h4 style="color:#164897; margin-bottom: 20px;" class="form-section-heading-trd-nal-mis"><u>${__('New Application Level Count')}</u></h4>`).appendTo(headerWrapper);

		const resultContainer = $('<div class="datatable-container-trd-nal-mis"></div>').appendTo(table_container);

		// Prepare data for the table
		const tableData = [];
		const statusLabels = {
			'pending': __('Pending'),
			'approved_by_clerk': __('Approved by Clerk'),
			'rejected_by_clerk': __('Rejected by Clerk'),
			'returned': __('Returned'),
			'resubmitted': __('Resubmitted'),
			'inspection_done': __('Inspection Done'),
			'approved_by_inspector': __('Approved by Inspector'),
			'approved_by_hod': __('Approved by HOD'),
			'rejected_by_hod': __('Rejected by HOD'),
			'total': __('Total')
		};

		if (results && results.length > 0) {
			const result = results[0];
			for (const [key, value] of Object.entries(result)) {
				if (key in statusLabels) {
					tableData.push({
						status: statusLabels[key],
						count: value || 0
					});
				}
			}
		}

		const columns = [
			{ id: 'status', name: __('Status'), width: 250, editable: false },
			{ id: 'count', name: __('Count'), width: 250, editable: false }
		];

		const dataTable = new frappe.DataTable(resultContainer[0], {
			columns: columns,
			data: tableData,
			layout: "fixed",
			serialNoColumn: false,
			noDataMessage: __("No Trade data found"),
		});
			
		const filters = gather_filters(page);
		
		const downloadButtonsWrapperDetail = $('<div></div>').appendTo(headerWrapper);
		const downloadExcelButtonDetail = $(`<button class="btn btn-sm btn-primary" style="margin-right: 10px;"><i class="fa fa-file-excel-o" aria-hidden="true"></i> ${__('Excel')}</button>`).appendTo(downloadButtonsWrapperDetail);
		const downloadPdfButtonDetail = $(`<button class="btn btn-sm btn-primary"><i class="fa fa-file-pdf-o" aria-hidden="true"></i> ${__('PDF')}</button>`).appendTo(downloadButtonsWrapperDetail);
		const totalCount = tableData.find(tableData => tableData.status === 'Total')?.count;
		console.log("totalCount",totalCount)
		downloadExcelButtonDetail.on('click', function () {
			if(totalCount !==  0){
			downloadFile('excel', filters);
			} else {
                frappe.throw(__("No data to export"));
            }
		});

		downloadPdfButtonDetail.on('click', function () {
			if(totalCount !==  0){
			downloadFile('pdf', filters);
			} else {
                frappe.throw(__("No data to export"));   
            }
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
		const api_url = '/api/method/trade_license.trade_license.page.new_application_level_mis.new_application_level_mis.fetch_trd_nal_mis_filtered_data';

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
			method: "trade_license.trade_license.page.new_application_level_mis.new_application_level_mis.fetch_trd_nal_mis_filtered_data",
			args: {
				...filters,
			},
			freeze: true,
			freeze_message: __("Loading Application Data..."),
			callback: (r) => {
				if (r.message) {
					displayResults(r.message);
				}
			},
			error: () => {
				frappe.msgprint(__("An error occurred while searching. Please try again."));
			},
		});
	}
};