frappe.pages['overall-collection-r'].on_page_show = function(wrapper) {
	$(wrapper).empty();
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __('Overall Collection Report'),
		single_column: true
	});

	page.current_page = 1;
	page.page_size = 20;
	page.total_results = 0;

	page.clear_actions();
	page.clear_menu();
	page.clear_custom_actions();
	
	$(page.body).addClass("page-layout-main-section");
	$(`<h4 class="form-section-heading-fr-trd-dft-rpt">${__("Search Criteria")}</h4>`).appendTo(page.body);

	const filters = [
		{ fieldname: 'ulb_city_code', label: __('ULB'), fieldtype: 'Link', options: "ULB", reqd: true },
		{ fieldname: "from_assessment_year", label: __("From Assessment Year"), fieldtype: 'Link', options: "Fiscal Year", reqd: true },
		{ fieldname: "to_assessment_year", label: __("To Assessment Year"), fieldtype: 'Link', options: "Fiscal Year", reqd: true },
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
	$(page.body).find(`.pagination-controls-trd-itm, .datatable-container-trd-itm, .form-section-heading-trd-itm, .transaction-header-trd-itm, .transaction-table-trd-itm
		.form-section-heading-fm-trd-itm, #clear_btn_trd_itm `).remove(); 
	const desc_msg = __('Click "View Downloaded PDF/Excel" to check status or download old Generated PDF/Excel.');		
	const buttonGroup = $(`
        <div class="form-group row mt-4">
		<div class="col-sm-6"><strong>${desc_msg}</strong></div>
            <div class="col-sm-12 text-right">
                <button class="btn btn-outline-danger border border-danger clear-btn btn-md px-5 mr-2" id="clear_btn_trd_dft_rpt">${__('Clear')}</button>
                <button class="btn btn-primary search-btn btn-md px-5" id="search_btn_trd_dft_rpt">${__('Search')}</button>
				<button class="btn btn-primary search-btn btn-md px-5" id="oc_downloaded_log">${__('View Downloaded PDF/Excel')}</button>
            </div>
        </div>
    `).appendTo(page.body);

	// Attach Button Actions
	attach_button_actions(page);

	$("#search_btn_trd_dft_rpt").on("click", () => {
		page.body.find('.cl-logs-container').remove();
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
		
		searchTrade(filters, page);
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
		clearResults();
	}

	function clearResults() {
		page.body.find(".result-container-trd-dft-rpt").remove();
	}

	function displayResults(results) {
		
		$(page.body).find(`.result-container-trd-dft-rpt, .transaction-table-trd-dft-rpt`).remove(); 

		const table_container = $(`<div class="transaction-table-trd-dft-rpt" style="margin-bottom: 50px;"></div>`).appendTo(page.body);
		const headerWrapper = $('<div class="transaction-header-trd-dft-rpt" style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;"></div>').appendTo(table_container);
		$(`<h4 style="color:#164897; margin-bottom: 20px;" class="form-section-heading-trd-dft-rpt"><u>${__('Collection Summary')}</u></h4>`).appendTo(headerWrapper);

		const resultContainer = $('<div class="datatable-container-trd-dft-rpt"></div>').appendTo(table_container);

		const columns = [
			{ id: 'trade_license', name: __('Trade ID'), width: 150, editable: false },
			{ id: 'trader_name', name: __('Consumer Name'), width: 200, editable: false },
			{ id: 'firm_name', name: __('Firm Name'), width: 200, editable: false },
			{ id: 'mobile', name: __('Mobile Number'), width: 180, editable: false },
			{ id: 'address', name: __('Address'), width: 180, editable: false },
			{ id: 'trade_type', name: __('Trade Type'), width: 180, editable: false },
			{ id: 'firm_type', name: __('Firm Type'), width: 180, editable: false },
			{ id: 'current_amount', name: __('Current Amount'), width: 140, editable: false, format: value => frappe.format(value, { fieldtype: 'Currency' }) },
			{ id: 'penalty', name: __('Penalty'), width: 120, editable: false, format: value => frappe.format(value, { fieldtype: 'Currency' }) },
			{ id: 'arrear_amount', name: __('Arrear Amount'), width: 140, editable: false, format: value => frappe.format(value, { fieldtype: 'Currency' }) },
			{ id: 'total_paid_amount', name: __('Total Paid Amount'), width: 180, editable: false, format: value => frappe.format(value, { fieldtype: 'Currency' }) },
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
	
		const downloadExcelButtonDetail = $(`<button class="btn btn-sm btn-success" style="margin-right: 10px;"><i class="fa fa-file-excel-o" aria-hidden="true"></i> ${__('Excel')}</button>`).appendTo(downloadButtonsWrapperDetail);
		const downloadPdfButtonDetail = $(`<button class="btn btn-sm btn-danger"><i class="fa fa-file-pdf-o" aria-hidden="true"></i> ${__('PDF')}</button>`).appendTo(downloadButtonsWrapperDetail);


		downloadExcelButtonDetail.on('click', function () {
			downloadFile('excel', filters, results);
		});

		downloadPdfButtonDetail.on('click', function () {
			downloadFile('pdf', filters, results);
		});

	}


	function gather_filters(page) {
		const filters_field = {};
		filters.forEach(filter => {
			filters_field[filter.fieldname] = page[filter.fieldname].get_value();
		});
		return filters_field;
	}


	function downloadFile(format, filters,results) {
		const api_url = '/api/method/trade_license.trade_license.page.overall_collection_r.overall_collection_r.fetch_trd_ocollection_data';

		let data = {
			filters: JSON.stringify(filters)  // ✅ Convert filters to JSON string
		};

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
		}	else {
			return; // unsupported type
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
        $("#oc_downloaded_log").on("click", function () {	
            if (!page.ulb_city_code.get_value()) {
                frappe.msgprint({
                    title: __('Warning'),
                    indicator: 'orange',
                    message: __('Please select a ULB before searching.')
                });
                return false;
            }
            $(page.body).find(`.result-container-trd-dft-rpt, .transaction-table-trd-dft-rpt`).remove();
			page.body.find('.trd-scnpr-pagination-container').remove();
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
			frappe.msgprint(__('From Assessment cannot be greater than To Assessment'));
			return false;
		}
		return true;
	}

	function searchTrade(filters, page) {
		page.body.find('.trd-scnpr-pagination-container').remove();
		clearResults();
		const start = (page.current_page - 1) * page.page_size;

		frappe.call({
			method: "trade_license.trade_license.page.overall_collection_r.overall_collection_r.fetch_trd_ocollection_data",
			args: {
				filters:filters,
				page: page.current_page,
				page_size: page.page_size
			},
			freeze: true,
			freeze_message: __("Loading Collection Data..."),
			callback: (r) => {
				if (r.message) {
					const data = r.message.results || [];
					const total = r.message.total_results || 0;

					page.total_results = total;

					if (data.length === 0) {
						displayResults([]); // Clears previous table
						frappe.show_alert({
							message: __('No data found for the selected page'),
							indicator: 'orange'
						}, 5);
					} else {
						displayResults(data);
					}

					create_pagination_controls(filters, page);
				} else {
					displayResults([]);
					frappe.show_alert({
						message: __('No data found for the selected criteria'),
						indicator: 'orange'
					}, 5);
				}

			},
			error: () => {
				frappe.msgprint(__("An error occurred while searching. Please try again."));
			},
		});
	}

	function create_pagination_controls(filters,page) {
		const pagination_controls = $(
		`<div class="trd-scnpr-pagination-container text-center">
            <div class="col-sm-12">
                <button id="prev_btn" class="btn btn-secondary" ${page.current_page === 1 ? 'disabled' : ''}>${__('Previous')}</button>
                <span id="page_info" style="margin: 0 10px;">${__('Page')} ${page.current_page}</span>
                <button id="next_btn" class="btn btn-secondary" ${page.current_page * page.page_size >= page.total_results ? 'disabled' : ''}>${__('Next')}</button>
            </div>
        </div>`
		).appendTo(page.body);

		$('#prev_btn').on('click', function () {
			if (page.current_page > 1) {
				page.current_page--;
				searchTrade(filters,page);
			}
		});

		$('#next_btn').on('click', function () {
			if ((page.current_page * page.page_size) < page.total_results) {
				page.current_page++;
				searchTrade(filters, page);
			}
		});

	}
}


let cl_get_pdf_downloaded_log = (ulb) => {
	return new Promise((resolve, reject) => {
		frappe.call({
			method: "trade_license.trade_license.page.overall_collection_r.overall_collection_r.cl_downloaded_pdfs",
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
		display_no_results_message(page);
	}
}