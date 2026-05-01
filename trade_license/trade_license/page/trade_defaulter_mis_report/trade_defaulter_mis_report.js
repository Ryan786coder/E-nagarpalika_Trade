frappe.pages['trade-defaulter-mis-report'].on_page_show = function(wrapper) {
	$(wrapper).empty();
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __('Trade Defaulter MIS Report'),
		single_column: true
	});

	page.current_page = 1;
	page.page_size = 25;
	page.total_results = 0;

	page.clear_actions();
	page.clear_menu();
	page.clear_custom_actions();
	
	$(page.body).addClass("page-layout-main-section");
	$(`<h4 class="form-section-heading-fr-trd-dft-rpt">${__("Search Criteria")}</h4>`).appendTo(page.body);

	const filters = [
		{ fieldname: 'ulb_city_code', label: __('ULB'), fieldtype: 'Link', options: "ULB", reqd: 1 },
	
		{ fieldname: "from_assessment_year", label: __("From Assessment Year"),
		  fieldtype: 'Link', options: "Fiscal Year", reqd: 1 },
	
		{ fieldname: "to_assessment_year", label: __("To Assessment Year"),
		  fieldtype: 'Link', options: "Fiscal Year", reqd: 1 },
	
		{ fieldname: 'zone', label: __('Zone'), fieldtype: 'Link', options: "Zone" },
		{ fieldname: 'ward', label: __('Ward'), fieldtype: 'Link', options: "Ward" },
		{ fieldname: 'registration_no', label: __('Registration Number'), fieldtype: 'Data'},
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

	// Clear any existing elements
	$(page.body).find(`.pagination-controls-trd-itm, .datatable-container-trd-itm, .form-section-heading-trd-itm, .transaction-header-trd-itm, .transaction-table-trd-itm,
		.form-section-heading-fm-trd-itm, #clear_btn_trd_itm, .trd-scnpr-pagination-container`).remove(); 

	const desc_msg = __('Click "View Downloaded PDF/Excel" to check status or download old Generated PDF/Excel.');
	const buttonGroup = $(`
        <div class="form-group row mt-5">
			<div class="col-sm-6"><strong>${desc_msg}</strong></div>
            <div class="col-sm-12 text-right">
                <button class="btn btn-outline-danger border border-danger clear-btn btn-md px-5 mr-2" id="clear_btn_trd_dft_rpt">${__('Clear')}</button>
                <button class="btn btn-primary search-btn btn-md px-5" id="search_btn_trd_dft_rpt">${__('Search')}</button>
				<button class="btn btn-primary search-btn btn-md px-5" id="downloaded_log_btn_trd_dft_rpt">${__('View Downloaded PDF/Excel')}</button>
            </div>
        </div>
    `).appendTo(page.body);

	// Attach Button Actions
	attach_button_actions(page);

	$("#search_btn_trd_dft_rpt").on("click", () => {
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
		
		// Reset to page 1 when new search is performed
		page.current_page = 1;
		const filters = getFilterValues(filterFields);
		searchTrade(filters);
	});

	$("#clear_btn_trd_dft_rpt").on("click", () => {
		clearFilters(filterFields);
	});

	function getFilterValues(filters) {
		return Object.fromEntries(
			Object.entries(filters).map(([key, field]) => [key, field.get_value()]).filter(([, value]) => value)
		);
	}

	function clearFilters(filters) {
		Object.values(filters).forEach((field) => field.set_value(""));
		page.current_page = 1;
		page.total_results = 0;
		clearResults();
	}

	function clearResults() {
		page.body.find(".result-container-trd-dft-rpt, .transaction-table-trd-dft-rpt, .trd-scnpr-pagination-container").remove();
	}

	function displayResults(results) {
		// Clear existing results
		$(page.body).find(`.result-container-trd-dft-rpt, .transaction-table-trd-dft-rpt`).remove(); 

		if (!results || results.length === 0) {
			const noDataContainer = $(`<div class="transaction-table-trd-dft-rpt text-center" style="margin: 50px 0;"></div>`).appendTo(page.body);
			$(`<h5 class="text-muted">${__('No Trade data found')}</h5>`).appendTo(noDataContainer);
			return;
		}

		const table_container = $(`<div class="transaction-table-trd-dft-rpt" style="margin-bottom: 50px;"></div>`).appendTo(page.body);
		const headerWrapper = $('<div class="transaction-header-trd-dft-rpt" style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;"></div>').appendTo(table_container);
		$(`<h4 style="color:#164897; margin-bottom: 20px;" class="form-section-heading-trd-dft-rpt"><u>${__('Trade Defaulter Report')}</u></h4>`).appendTo(headerWrapper);

		const resultContainer = $('<div class="datatable-container-trd-dft-rpt"></div>').appendTo(table_container);

		const columns = [
			{ id: 'ulb', name: __('ULB CODE'), width: 120, editable: false },
			{ id: 'trade_license', name: __('Trade ID'), width: 150, editable: false },
			{ id: 'trader_name', name: __('Consumer Name'), width: 180, editable: false },
			{ id: 'mobile', name: __('Mobile Number'), width: 150, editable: false },
			{ id: 'firm_name', name: __('Firm Name'), width: 180, editable: false },
			{ id: 'current_amount', name: __('Current Amount'), width: 140, editable: false, format: value => frappe.format(value, { fieldtype: 'Currency' }) },
			{ id: 'penalty', name: __('Penalty'), width: 120, editable: false, format: value => frappe.format(value, { fieldtype: 'Currency' }) },
			{ id: 'arrear_amount', name: __('Arrear Amount'), width: 140, editable: false, format: value => frappe.format(value, { fieldtype: 'Currency' }) },
			{ id: 'total_amount', name: __('Total Due Amount'), width: 150, editable: false, format: value => frappe.format(value, { fieldtype: 'Currency' }) },
			{ id: 'ward', name: __('Ward'), width: 120, editable: false },
			{ id: 'zone', name: __('Zone'), width: 120, editable: false }
		];

		const dataTable = new frappe.DataTable(resultContainer[0], {
			columns: columns,
			data: results,
			layout: "fixed",
			serialNoColumn: true,
			noDataMessage: __("No Trade data found"),
		});

	
		const excelPdfButtonGroup = $(`
			<div class="form-group row" id="cl_mis_downloadPdfBtnGroup" style="margin-bottom: 10px;">
				<div class="col-sm-12 text-right">
					<button class="btn btn-sm btn-primary" style="margin-right: 10px;" id="cl_mis_downloadPDFBtn">
						<i class="fa fa-file-pdf-o" aria-hidden="true"></i>
						${__('PDF')}
					</button>
					<button class="btn btn-sm btn-success" style="margin-right: 10px;" id="cl_mis_downloadExcelBtn">
						<i class="fa fa-file-excel-o" aria-hidden="true"></i>
						${__('Excel')}
					</button>
				</div>
			</div>
		`).appendTo(headerWrapper);

		const current_filters = gather_filters(page);

		$('#cl_mis_downloadPDFBtn').on('click', function () {
			downloadFile('pdf',current_filters,results);
		});

		$('#cl_mis_downloadExcelBtn').on('click', function () {
			downloadFile('excel',current_filters,results);

		});

	}

	function gather_filters(page) {
		const filters_field = {};
		filters.forEach(filter => {
			const value = page[filter.fieldname].get_value();
			if (value) {
				filters_field[filter.fieldname] = value;
			}
		});
		return filters_field;
	}

	

	function downloadFile(format, filters, results) {
		const api_url = '/api/method/trade_license.trade_license.page.trade_defaulter_mis_report.trade_defaulter_mis_report.fetch_trd_defalter_filtered_data';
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
		}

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

	function attach_button_actions(page) {
        $("#downloaded_log_btn_trd_dft_rpt").on("click", function () {	
            if (!page.ulb_city_code.get_value()) {
                frappe.msgprint({
                    title: __('Warning'),
                    indicator: 'orange',
                    message: __('Please select a ULB before searching.')
                });
                return false;
            }
            page.body.find('#cl_mis_downloadPdfBtnGroup').remove();
            page.body.find('.trd-scnpr-pagination-container').remove();
			$(page.body).find(`.result-container-trd-dft-rpt, .transaction-table-trd-dft-rpt`).remove(); 
            const filters = gather_filters(page);
            cl_get_pdf_downloaded_log(filters.ulb_city_code).then(logs => cl_show_receipt_logs(logs, page));
			
        });
    }

	function validate_filters(page) {
		const ulb_city_code = page.ulb_city_code.get_value();
		const from_assessment = page.from_assessment_year.get_value();
		const to_assessment = page.to_assessment_year.get_value();

		if (!ulb_city_code) {
			frappe.msgprint({
				title: __('Missing Data'),
				indicator: 'red',
				message: __('Please select the ULB before searching.')
			});
			return false;
		}

		if (!from_assessment || !to_assessment) {
			frappe.msgprint({
				title: __('Missing Data'),
				indicator: 'red',
				message: __('Please select the From Assessment and To Assessment before searching.')
			});
			return false;
		}

		if (from_assessment > to_assessment) {
			frappe.msgprint({
				title: __('Invalid Date Range'),
				indicator: 'red',
				message: __('From Assessment cannot be greater than To Assessment')
			});
			return false;
		}
		return true;
	}

	function searchTrade(filters) {
		// Clear existing pagination and results
		page.body.find('.trd-scnpr-pagination-container').remove();
		page.body.find('.cl-logs-container').remove();
		clearResults();

		frappe.call({
			method: "trade_license.trade_license.page.trade_defaulter_mis_report.trade_defaulter_mis_report.fetch_trd_defalter_filtered_data",
			args: {
				...filters,
				page: page.current_page,
				page_size: page.page_size
			},
			freeze: true,
			freeze_message: __("Loading Trade Defaulter Data..."),
			callback: (r) => {
				if (r.message) {
					if (Array.isArray(r.message)) {
						displayResults(r.message);
						page.total_results = r.message.length;
					} else if (r.message.results) {
						displayResults(r.message.results);
						page.total_results = r.message.total_results || r.message.results.length;
					} else {
						// Fallback
						displayResults([]);
						page.total_results = 0;
					}
					
					// Only create pagination if we have more than page_size results
					if (page.total_results > page.page_size) {
						create_pagination_controls(filters);
					}
				} else {
					displayResults([]);
					frappe.show_alert({
						message: __('No data found for the selected criteria'),
						indicator: 'orange'
					}, 5);
				}
			},
			error: (r) => {
				console.error('Search error:', r);
				frappe.msgprint({
					title: __('Error'),
					indicator: 'red',
					message: __('An error occurred while searching. Please check your filters and try again.')
				});
			},
		});
	}

	function create_pagination_controls(filters) {
		const total_pages = Math.ceil(page.total_results / page.page_size);
		if (total_pages <= 1) return;

		// Remove existing pagination
		page.body.find('.trd-scnpr-pagination-container').remove();

		const pagination_container = $('<div class="trd-scnpr-pagination-container text-center" style="margin-top: 20px; padding: 20px;"></div>').appendTo(page.body);

		// Previous button
		const prevBtn = $(`<button class="btn btn-secondary mr-2">${__('Previous')}</button>`)
			.appendTo(pagination_container)
			.prop('disabled', page.current_page === 1)
			.on('click', function () {
				if (page.current_page > 1) {
					page.current_page--;
					searchTrade(filters);
				}
			});

		// Page info
		$('<span class="mx-3" style="font-weight: bold;">')
			.text(__('Page {0} of {1} ({2} total records)', [page.current_page, total_pages, page.total_results]))
			.appendTo(pagination_container);

		// Next button
		const nextBtn = $(`<button class="btn btn-secondary ml-2">${__('Next')}</button>`)
			.appendTo(pagination_container)
			.prop('disabled', page.current_page === total_pages)
			.on('click', function () {
				if (page.current_page < total_pages) {
					page.current_page++;
					searchTrade(filters);
				}
			});
	}



	let cl_get_pdf_downloaded_log = (ulb) => {
	return new Promise((resolve, reject) => {
		frappe.call({
			method: "trade_license.trade_license.page.trade_defaulter_mis_report.trade_defaulter_mis_report.cl_downloaded_pdfs",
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
					${log.consumer_list_pdf
					? `<a href="${log.consumer_list_pdf}" download>${__('Download File')}</a>`
					: __("No File Available")}
				</td>
				</tr>
			`).appendTo(log_table.find("tbody"));

		})
	} else {
		//display_no_results_message(page);
	}
}
};


