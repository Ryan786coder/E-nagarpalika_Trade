frappe.pages['trade-item-wise-mis-report'].on_page_show = function(wrapper) {
	$(wrapper).empty();
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Trade Item Wise MIS Report"),
		single_column: true
	});

	page.current_page = 1;
	page.page_size = 25;
	page.total_results = 0;

	page.clear_actions();
	page.clear_menu();
	page.clear_custom_actions();
	$(page.body).addClass("page-layout-main-section");

	$(`<h4 class="form-section-heading-fm-trd-itm">${__("Search Criteria")}</h4>`).appendTo(page.body);

	const filters = [
		{ fieldname: 'ulb_city_code', label: __('ULB'), fieldtype: 'Link', options: "ULB", reqd: true },
		{ fieldname: 'registration_no', label: __('Registration No.'), fieldtype: 'Data', options: "ULB" },
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date", placeholder: 'Date' },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date",  placeholder: 'Date' },
		{ fieldname: "item_code", label: __("Item Code"), fieldtype: "Data" },
		{ fieldname: 'ward', label: __('Ward'), fieldtype: 'Link', options: "Ward" },
		{ fieldname: 'zone', label: __('Zone'), fieldtype: 'Link', options: "Zone" },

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
			.form-section-heading-fm-trd-itm, #clear_btn_trd_itm `).remove(); 
	});

	const desc_msg = __('Click "View Downloaded PDF/Excel" to check status or download old Generated PDF/Excel.');
	const buttonGroup = $(`
        <div class="form-group row mt-5">
			<div class="col-sm-6"><strong>${desc_msg}</strong></div>
            <div class="col-sm-12 text-right">
                <button class="btn btn-outline-danger border border-danger clear-btn btn-md px-5 mr-2" id="clear_btn_trd_itm">${__('Clear')}</button>
                <button class="btn btn-primary search-btn btn-md px-5" id="search_btn_trd_itm">${__('Search')}</button>
				<button class="btn btn-primary search-btn btn-md px-5" id="cl_downloaded_log">${__('View Downloaded PDF/Excel')}</button>
            </div>
        </div>
    `).appendTo(page.body);

	// Attach Button Actions
	attach_button_actions(page);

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
		if (!validate_filters(page)) return;
		const filters = getFilterValues(filterFields);

		$(page.body).find(`.pagination-controls-trd-itm, .datatable-container-trd-itm, .form-section-heading-trd-itm, .transaction-header-trd-itm, .transaction-table-trd-itm
			.form-section-heading-fm-trd-itm `).remove(); 

		searchTrade(filters, page.current_page);
	});

	$("#clear_btn_trd_itm").on("click", () => {
		clearFilters(filterFields);
		$(page.body).find(`.pagination-controls-trd-itm, .datatable-container-trd-itm, .form-section-heading-trd-itm, .transaction-header-trd-itm, .transaction-table-trd-itm
			.form-section-heading-fm-trd-itm `).remove(); 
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
		page.body.find(".result-container-trd-itm").remove();
	}

	function displayResults(results, currentPage) {

		// $(page.body).find('.transaction-table-trd-itm').remove();


		$(page.body).find(`.pagination-controls-trd-itm, .datatable-container-trd-itm, .form-section-heading-trd-itm, .transaction-header-trd-itm, .transaction-table-trd-itm
			.form-section-heading-fm-trd-itm`).remove(); 

		const table_container = $(`<div class="transaction-table-trd-itm" style="margin-bottom: 50px;"></div>`).appendTo(page.body);
		const headerWrapper = $('<div class="transaction-header-trd-itm" style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;"></div>').appendTo(table_container);
		$(`<h4 style="color:#164897; margin-bottom: 20px;" class="form-section-heading-trd-itm"><u>${__('Trade Item Wise Report')}</u></h4>`).appendTo(headerWrapper);

		const resultContainer = $('<div class="datatable-container-trd-itm"></div>').appendTo(table_container);

		const columns = [
			{ id: 'trade_license', name: __('Registration No.'), width: 150, editable: false },
			{ id: 'item_code', name: __('Item Code'), width: 100, editable: false },
			{ id: 'description', name: __('Item Name'), width: 200, editable: false },
			{ id: 'firm_name', name: __('Firm Name'), width: 150, editable: false },
			{ id: 'trade_type', name: __('Trade Type'), width: 150, editable: false },
			{ id: 'firm_type', name: __('Trade Of Firm'), width: 150, editable: false },
			{ id: 'owner_name', name: __('Owner Name'), width: 200, editable: false },
			{ id: 'ward', name: __('Ward'), width: 100, editable: false },
			{ id: 'zone', name: __('Zone'), width: 100, editable: false },
			{ id: 'address', name: __('Address'), width: 300, editable: false },
			{ id: 'mobile', name: __('Mobile No.'), width: 150, editable: false },
			// { id: 'valid_from', name: __('Valid From'), width: 150, editable: false },
			// { id: 'valid_to', name: __('Valid To'), width: 150, editable: false }
		];

		const dataTable = new frappe.DataTable(resultContainer[0], {
			columns: columns,
			serialNoColumn: true,
			data: results,
			layout: "fixed",
			noDataMessage: __("No data found"),
		});

		const filters = gather_filters(page);

		const downloadButtonsWrapperDetail = $('<div></div>').appendTo(headerWrapper);
		const downloadExcelButtonDetail = $(`<button class="btn btn-sm btn-primary" style="margin-right: 10px;"><i class="fa fa-file-excel-o" aria-hidden="true"></i> ${__('Excel')}</button>`).appendTo(downloadButtonsWrapperDetail);
		const downloadPdfButtonDetail = $(`<button class="btn btn-sm btn-primary"><i class="fa fa-file-pdf-o" aria-hidden="true"></i> ${__('PDF')}</button>`).appendTo(downloadButtonsWrapperDetail);

		downloadExcelButtonDetail.on('click', function () {
			downloadFile('excel', { ...filters, detail: true },results);
		});

		downloadPdfButtonDetail.on('click', function () {
			downloadFile('pdf', { ...filters, detail: true },results);
		});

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
			const value = page[filter.fieldname].get_value();
			filters_field[filter.fieldname] = value ? value : "";
		});
		return filters_field;
	}


	function downloadFile(format, filters, results) {
		const api_url = '/api/method/trade_license.trade_license.page.trade_item_wise_mis_report.trade_item_wise_mis_report.fetch_trade_item_filtered_data';

		const data = { ...filters };

		if (format === 'excel') {
			data.for_excel = true;
			if (results.length > 10) {
				frappe.msgprint(__('The download will start shortly. Please check again in a moment.'));
			}
		} else if (format === 'pdf') {
			data.for_pdf = true;
			if (results.length > 10) {
				frappe.msgprint(__('The download will start shortly. Please check again in a moment.'));
			}
		} else {
			return; // unsupported type
		}

		//open_url_post(api_url, data);

		const queryString = new URLSearchParams(data).toString();
		const downloadUrl = api_url + "?" + queryString;

		// Create a hidden iframe to trigger the download
		let iframe = document.createElement('iframe');
		iframe.style.display = 'none';
		iframe.src = downloadUrl;

		document.body.appendChild(iframe);

		// Optional: remove the iframe after some time
		setTimeout(() => {
			document.body.removeChild(iframe);
		}, 5000);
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

		if (from_date > to_date) {
			frappe.msgprint(__('From Date cannot be greater than To Date'));
			return false;
		}
		return true;
	}

	function searchTrade(filters, currentPage) {
		page.body.find('.scnpr-pagination-container').remove();
		page.body.find('.cl-logs-container').remove();
		clearResults();
		const start = (currentPage - 1) * page.limit;
		frappe.call({
			method: "trade_license.trade_license.page.trade_item_wise_mis_report.trade_item_wise_mis_report.fetch_trade_item_filtered_data",
			args: {
				...filters,
				page: page.current_page,
				page_size: page.page_size
			},
			freeze: true,
			freeze_message: __("Loading Data..."),
			callback: (r) => {
				if (r.message) {
					page.total_results = r.message.total_results;

					displayResults(r.message.results, currentPage);
					create_pagination_controls(filters, page);
				}
			},
			error: () => {
				frappe.msgprint(__("An error occurred while searching. Please try again."));
			},
		});
	}

	function create_pagination_controls(filters, page) {
		const total_pages = Math.ceil(page.total_results / page.page_size);
		if (total_pages === 0) return;

		const pagination_container = $('<div class="scnpr-pagination-container text-center" style="margin-top: 20px;"></div>').appendTo(page.body);

		$(`<button id="prev_btn" class="btn btn-secondary">${__('Previous')}</button>`)
			.appendTo(pagination_container)
			.prop('disabled', page.current_page === 1)
			.on('click', function () {
				if (page.current_page > 1) {
					page.current_page--;
					searchTrade(filters, page);
				}
			});

		$('<span class="mx-2">')
			.text(__('Page {0} of {1}', [page.current_page, total_pages]))
			.appendTo(pagination_container);

		$(`<button id="next_btn" class="btn btn-secondary">${__('Next')}</button>`)
			.appendTo(pagination_container)
			.prop('disabled', page.current_page === total_pages)
			.on('click', function () {
				if (page.current_page < total_pages) {
					page.current_page++;
					searchTrade(filters, page);
				}
			});
	}



	 function attach_button_actions(page) {
        $("#cl_downloaded_log").on("click", function () {	
            if (!page.ulb_city_code.get_value()) {
                frappe.msgprint({
                    title: __('Warning'),
                    indicator: 'orange',
                    message: __('Please select a ULB before searching.')
                });
                return false;
            }
           $(page.body).find(`.pagination-controls-trd-itm, .datatable-container-trd-itm, .form-section-heading-trd-itm, .transaction-header-trd-itm, .transaction-table-trd-itm
			.form-section-heading-fm-trd-itm, .scnpr-pagination-container`).remove(); 
            const filters = gather_filters(page);
            cl_get_pdf_downloaded_log(filters.ulb_city_code).then(logs => cl_show_receipt_logs(logs, page));
        });
    }

};


let cl_get_pdf_downloaded_log = (ulb) => {
	return new Promise((resolve, reject) => {
		frappe.call({
			method: "trade_license.trade_license.page.trade_item_wise_mis_report.trade_item_wise_mis_report.cl_downloaded_pdfs",
			args: {
				ulb: ulb
			},
			freeze: true,
			freeze_message: __("Getting Downloaded PDF..."),
			callback: (r) => {
				if (r.message) {
					resolve(r.message)
				}
			},
		});
	});
};

let cl_show_receipt_logs = (logs, page) => {
    page.body.find('.cl-logs-container').remove();
	if (logs.length > 0) {
		const log_container = $('<div class="cl-logs-container" id="logs"></div>').appendTo(page.body);
		const log_table = $(`
			<style>
				.table thead {
					background-color: #eef2ff;
				}
				.table tbody tr:hover {
					background-color: #f5f5f5;
				}
			</style>
			<table class="table table-bordered">
				<thead>
					<tr>
						<th>${__('ULB')}</th>
						<th>${__('Created on')}</th>
						<th>${__('Status')}</th>
                        <th>${__('File Type')}</th>
						<th>${__('File (Click To Download)')}</th>
					</tr>
				</thead>
				<tbody></tbody>
			</table>
		`).appendTo(log_container);

		logs.forEach((log) => {
			const row = $(`
				<tr>
				<td>${log.ulb || "-"}</td>
				<td>${log.creation || "-"}</td>
				<td>${log.status}</td>
                <td>${log.file_type}</td>
				<td>
					${log.itemwise_list_pdf
					? `<a href="${log.itemwise_list_pdf}" download>${__('Download File')}</a>`
					: __("No File Available")}
				</td>
				</tr>
			`).appendTo(log_table.find("tbody"));

		})
	} else {
		display_no_results_message(page);
	}
}
