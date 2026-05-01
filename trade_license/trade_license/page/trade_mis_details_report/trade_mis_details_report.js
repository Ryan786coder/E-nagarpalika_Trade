frappe.pages['trade-mis-details-report'].on_page_show = function(wrapper) {
	$(wrapper).empty();
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Trade MIS Details Report"),
		single_column: true
	});

	$(page.body).addClass("page-layout-main-section");

	page.start = 0;
	page.clear_actions();
	page.clear_menu();
	page.clear_custom_actions();

	$(`<h4 class="form-section-heading-fr-trd-detail">${__("Search Criteria")}</h4>`).appendTo(page.body);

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
		$(page.body).find(`.result-container-trd-dtl, .mis-details-container-trd-dtl, .form-section-heading-trd-dtl,
			#downloadPDFTradeDetails, #downloadExcelTradeDetails`).remove(); 

	});
	const buttonGroup = $(`
        <div class="form-group row mt-4">
            <div class="col-sm-12 text-right">
                <button class="btn btn-outline-danger border border-danger clear-btn btn-md px-5 mr-2" id="clear_btn_trd_dtl">${__('Clear')}</button>
                <button class="btn btn-primary search-btn btn-md px-5" id="search_btn_trd_dtl">${__('Search')}</button>
            </div>
        </div>
    `).appendTo(page.body);

	$("#search_btn_trd_dtl").on("click", () => {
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
		$(page.body).find(`.result-container-trd-dtl, .mis-details-container-trd-dtl, .form-section-heading-trd-dtl,
			#downloadPDFTradeDetails, #downloadExcelTradeDetails`).remove(); 

		searchTrade(filters);
	});

	$("#clear_btn_trd_dtl").on("click", () => {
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
		page.body.find(".result-container-trd-dtl").remove();
	}

	function displayResults(results) {
		$(page.body).find(`.result-container-trd-dtl, .mis-details-container-trd-dtl, .form-section-heading-trd-dtl,
			#downloadPDFTradeDetails, #downloadExcelTradeDetails`).remove(); 

		const misContainer = $(`
			<div class="mis-details-container-trd-dtl mt-4">
				<h4 style="color:#164897; margin-bottom: 20px;" class="form-section-heading-trd-dtl">
					<u>${__('MIS Details')}</u>
				</h4>
				<div class="text-right mt-3">
					<button id="downloadPDFTradeDetails" class="btn btn-primary">${__('Download PDF')}</button>
					<button id="downloadExcelTradeDetails" class="btn btn-success">${__('Download Excel')}</button>
				</div>
				<div class="row">
					<!-- Trade New Registration Section -->
					<div class="col-md-8">
						<table class="table table-bordered">
							<thead class="bg-primary text-white">
								<tr>
									<th colspan="9" class="text-center">${__('Trade New Registration Section')}</th>
								</tr>
							</thead>
							<tbody>
								<tr>
									<td>${__('Pending')}</td>
									<td>${__('Returned')}</td>
									<td>${__('Resubmitted')}</td>
									<td>${__('Clerk Approved')}</td>
									<td>${__('Clerk Rejected')}</td>
									<td>${__('Inspection')}</td>
									<td>${__('HOD Approved')}</td>
									<td>${__('HOD Rejected')}</td>
									<td>${__('Total')}</td>
								</tr>
								<tr>
									<td>${results['pending_count'] || '0'}</td>
									<td>${results.returned_count || '0'}</td>
									<td>${results.resubmitted_count || '0'}</td>
									<td>${results.clerk_approved_count || '0'}</td>
									<td>${results.clerk_rejected_count || '0'}</td>
									<td>${results.inspection_count || '0'}</td>
									<td>${results.approved_count || '0'}</td>
									<td>${results.rejected_count || '0'}</td>
									<td>${results.total_count || '0'}</td>
								</tr>
							</tbody>
						</table>
					</div>
	
					<!-- Trade Application Certificate Section -->
					<div class="col-md-4">
						<table class="table table-bordered">
							<thead class="bg-primary text-white">
								<tr>
									<th colspan="4" class="text-center">${__('Trade Application Certificate Section')}</th>
								</tr>
							</thead>
							<tbody>
								<tr>
									<td>${__('Payment Done')}</td>
									<td>${__('Certificate Issued')}</td>
								</tr>
								<tr>
									<td>${results.payment_done || '0'}</td>
									<td>${results.certificate_issued || '0'}</td>
								</tr>
							</tbody>
						</table>
					</div>
				</div>
			</div>
		`).appendTo(page.body);
	
		$('#downloadPDFTradeDetails').on('click', function () {
			const filters = gather_filters(page);
			downloadFile('pdf', { ...filters, detail: true });
		});
	
		$('#downloadExcelTradeDetails').on('click', function () {
			const filters = gather_filters(page);
			downloadFile('excel', { ...filters, detail: true });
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
		const api_url = '/api/method/trade_license.trade_license.page.trade_mis_details_report.trade_mis_details_report.fetch_trade_detail_filtered_data';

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
			method: "trade_license.trade_license.page.trade_mis_details_report.trade_mis_details_report.fetch_trade_detail_filtered_data",
			args: {
				...filters,
			},
			freeze: true,
			freeze_message: __("Loading Freeze Data..."),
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