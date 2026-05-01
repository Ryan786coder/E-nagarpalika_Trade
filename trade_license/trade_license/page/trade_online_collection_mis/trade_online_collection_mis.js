frappe.pages['trade_online_collection_mis'].on_page_show = function(wrapper) {
	$(wrapper).empty();
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __('Trade Online Collection Report'),
		single_column: true
	});

	
	$(page.body).addClass("page-layout-main-section");

	page.start = 0;
	page.clear_actions();
	page.clear_menu();
	page.clear_custom_actions();

	$(`<h4 class="form-section-heading-fm-trd-collection">${__("Search Criteria")}</h4>`).appendTo(page.body);

	const filters = [
		{ 
			fieldname: "ulb_city_code", 
			label: __("ULB"), 
			fieldtype: "Link", 
			options: "ULB",
			reqd: true
		},
		{ 
			fieldname: "from_date", 
			label: __("From Date"), 
			fieldtype: "Date",  
			reqd: true
		},
		{ 
			fieldname: 'to_date', 
			label: __('To Date'), 
			fieldtype: 'Date', 
			reqd: true
		},
		{ 
			fieldname: 'registration_no', 
			label: __('Registration No'), 
			fieldtype: 'Link', 
			options: "Trade License Master"
		},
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

		$(page.body).find(`.pagination-controls-trd-collection, .datatable-container-trd-collection, .form-section-heading-trd-collection, .transaction-header-trd-collection, .transaction-table-trd-collection
			.form-section-heading-fm-trd-collection, #clear_btn_trd_collection `).remove(); 
	});
	const buttonGroup = $(`
		<div class="form-group row mt-4">
			<div class="col-sm-12 text-right">
				<button class="btn btn-outline-danger border border-danger clear-btn btn-md px-5 mr-2" id="clear_btn_trd_collection">${__('Clear')}</button>
				<button class="btn btn-primary search-btn btn-md px-5" id="search_btn_trd_collection">${__('Search')}</button>
			</div>
		</div>
	`).appendTo(page.body);
	$("#search_btn_trd_collection").on("click", () => {
		const ulb = page.ulb_city_code.get_value();
		const from_date = page.from_date.get_value();
		const to_date = page.to_date.get_value();
		if (!ulb) {
			frappe.msgprint({
				title: __('Warning'),
				indicator: 'orange',
				message: __('Please select ULB first.')
			});
			return;
		}


		if (from_date > to_date) {
			frappe.msgprint(__('From Date cannot be greater than To Date'));
			return false;
		}

		// if (!validate_filters(page)) return;
		const filters = getFilterValues(filterFields);

		$(page.body).find(`.pagination-controls-trd-collection, .datatable-container-trd-collection, .form-section-heading-trd-collection, .transaction-header-trd-collection, .transaction-table-trd-collection
			.form-section-heading-fm-trd-collection`).remove(); 

		searchTrade(filters, page.current_page);
	});

	$("#clear_btn_trd_collection").on("click", () => {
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
		page.body.find(".name-field-with-radio").remove();
		page.body.find(`.result-container-trd-collection, .transaction-table-trd-collection, .form-section-heading-trd-collection, .datatable-container-trd-collection`).remove();
	}

	function displayResults(results, currentPage) {
		// $(page.body).find('.transaction-table-trd-collection').remove();
		
		// Filter results
		const newLicenseResults = results.collection.filter(row => row.is_first_collection == 1);
		const legacyLicenseResults = results.collection.filter(row => row.is_first_collection == 0);

		const totalAmountold = newLicenseResults.reduce((sum, row) => sum + row.total_paid, 0);
		const legacytotalAmountold = legacyLicenseResults.reduce((sum, row) => sum + row.total_paid, 0);
		
		const totalAmount = totalAmountold + legacytotalAmountold;

		const nameFieldWithRadio = $(`
			<div class="name-field-with-radio form-row align-items-center" style="margin-bottom: 30px;">
				<div class="form-group d-flex col-md-3 align-items-center">
					<input type="radio" name="name_radio" class="form-check-input" id="new-license-radio" checked style="margin-left:10px;">
					<label for="new-license-radio" class="form-check-label mb-0" style="margin-left: 5px;">
						${__('New License Total Receipt Count')}
					</label>
					<input type="text" class="form-control" id="new-license-input" readonly style="width: 100px; margin-left:10px; height:20px;" value="${newLicenseResults.length || 0}">
				</div>
				<div class="form-group d-flex col-md-3 align-items-center">
					<input type="radio" name="name_radio" class="form-check-input" id="legacy-license-radio" style="margin-left:10px;">
					<label for="legacy-license-radio" class="form-check-label mb-0" style="margin-left: 5px;">
						${__('Legacy License Total Receipt Count')}
					</label>
					<input type="text" class="form-control" id="legacy-license-input" readonly style="width: 100px; margin-left:10px; height:20px;" value="${legacyLicenseResults.length || 0}">
				</div>

				<div class="form-group d-flex col-md-3 align-items-center">
					<label for="new-license-radio" class="form-check-label mb-0" style="margin-left: 5px;">
						${__('Total Amount')}
					</label>
					<input type="text" class="form-control" id="new-license-input" readonly style="width: 100px; margin-left:10px; height:20px;" value="${totalAmount || 0}">
				</div>
			</div>
		`).appendTo(page.body);
		
		// Remove old elements
		$(page.body).find(`.pagination-controls-trd-collection, .datatable-container-trd-collection, .form-section-heading-trd-collection, .transaction-header-trd-collection, .transaction-table-trd-collection .form-section-heading-fm-trd-collection`).remove();
		
		// Table container
		const table_container = $(`<div class="transaction-table-trd-collection" style="margin-bottom: 50px;"></div>`).appendTo(page.body);
		
		// Header wrapper
		const headerWrapper = $('<div class="transaction-header-trd-collection" style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;"></div>').appendTo(table_container);
		
		const newHeading = $(`<h4 id="new-license-heading" style="color:#164897; margin-bottom: 20px;" class="form-section-heading-trd-collection"><u>New License Online Payment MIS</u></h4>`).appendTo(headerWrapper);
		const legacyHeading = $(`<h4 id="legacy-license-heading" style="color:#164897; margin-bottom: 20px; display: none;" class="form-section-heading-trd-collection"><u>Legacy License Online Payment MIS</u></h4>`).appendTo(headerWrapper);
		
		// Table result container
		const resultContainer = $('<div class="datatable-container-trd-collection"></div>').appendTo(table_container);
		
		// Table columns (unchanged)
		const columns = [
			{ id: 'name', name: __('Receipt'), width: 300, editable: false },
			{ id: 'registration_no', name: __('Registration No'), width: 250, editable: false },
			{ id: 'firm_owner', name: __('Payee Name'), width: 300, editable: false },
			{ id: 'posting_date', name: __('Pay Date'), width: 200, editable: false },
			{ id: 'total_paid', name: __('Amount'), width: 200, editable: false }
		];

		const dataWithTotal = [...newLicenseResults]; // clone array
			
		let dataTable = new frappe.DataTable(resultContainer[0], {
			columns: columns,
			serialNoColumn: true,
			data: dataWithTotal,
			layout: "fixed",
			noDataMessage: __("No Trade data found"),
		});
		$(resultContainer).find('th[data-col-index="0"], td[data-col-index="0"]').css('width', '60px');
		// 👉 Toggle logic
		$('#new-license-radio').on('change', function () {
			if ($(this).is(':checked')) {
				$('#new-license-heading').show();
				$('#legacy-license-heading').hide();
				dataTable.destroy();
				dataTable = new frappe.DataTable(resultContainer[0], {
					columns: columns,
					data: dataWithTotal,
					layout: "fixed",
					serialNoColumn: true,
					noDataMessage: __("No Trade data found"),
				});
			}
		});
		
		$('#legacy-license-radio').on('change', function () {
			if ($(this).is(':checked')) {
				$('#legacy-license-heading').show();
				$('#new-license-heading').hide();
		
				const dataWithTotal = [...legacyLicenseResults]; // clone array
				const totalAmount = legacyLicenseResults.reduce((sum, row) => sum + row.total_paid, 0);
				dataWithTotal.push({
					name: '',
					registration_no: '',
					firm_owner: 'Total',
					transaction_date: '',
					total_paid: totalAmount
				});
		
				dataTable.destroy();
				dataTable = new frappe.DataTable(resultContainer[0], {
					columns: columns,
					data: dataWithTotal,
					layout: "fixed",
					serialNoColumn: true,
					noDataMessage: __("No Trade data found"),
				});
			}
		});
		

		const filters = gather_filters(page);

		const downloadButtonsWrapperDetail = $('<div></div>').appendTo(headerWrapper);
		const downloadExcelButton = $(`<button class="btn btn-sm btn-primary" style="margin-right: 10px;"><i class="fa fa-file-excel-o" aria-hidden="true"></i> ${__('Excel')}</button>`).appendTo(downloadButtonsWrapperDetail);

		downloadExcelButton.on('click', function () {
			const selectedRadio = $('input[name="name_radio"]:checked').attr('id');
			
			let selectedValue;
			let data;
			if (selectedRadio === 'new-license-radio') {
				selectedValue = $('#new-license-input').val();
				data = newLicenseResults;
			} else if (selectedRadio === 'legacy-license-radio') {
				selectedValue = $('#legacy-license-input').val();
				data = legacyLicenseResults;
			}
			generateDetailedReportExcel(results,data);
		});

		const downloadPdfButtonDetail = $(`<button class="btn btn-sm btn-primary"><i class="fa fa-file-pdf-o" aria-hidden="true"></i> ${__('PDF')}</button>`).appendTo(downloadButtonsWrapperDetail);

		downloadPdfButtonDetail.on('click', function () {
			const selectedRadio = $('input[name="name_radio"]:checked').attr('id');
			
			let selectedValue;
			let data;
			if (selectedRadio === 'new-license-radio') {
				selectedValue = $('#new-license-input').val();
				data = newLicenseResults;
			} else if (selectedRadio === 'legacy-license-radio') {
				selectedValue = $('#legacy-license-input').val();
				data = legacyLicenseResults;
			}
			
			// downloadFile('pdf', { ...filters, detail: true ,newLicenseResults,legacyLicenseResults});
			generatePDF(results,{ ...filters, detail: true },data)
		});

		const pagination_controls = $(`
			<div class="pagination-controls-trd-collection text-center mt-4">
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
			const value = page[filter.fieldname].get_value();
			filters_field[filter.fieldname] = value ? value : "";
		});
		return filters_field;
	}


	function formatDate(dateString) {
		const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
	
	
		const date = new Date(dateString);
		if (isNaN(date.getTime())) {
			return '';
		}
	
		const day = String(date.getDate()).padStart(2, '0');  // Add leading zero if necessary
		const month = months[date.getMonth()];  // Get the month name
		const year = date.getFullYear();  // Get the full year
		return `${day}-${month}-${year}`;  // Return in the format DD-MMM-YYYY
	}
	
	function generatePDF(results, filters,data) {
		
		if (results.length === 0) {
			frappe.msgprint("No data available for PDF download.");
			return;
		}
	
		const html = generatePdfHtml(results,filters, data);
		render_pdf(html, { report_name: "Online Collection Report" });
	}

	function generatePdfHtml(results, filters, data) {
		const fromDateFormatted = formatDate(filters.from_date);
		const toDateFormatted = formatDate(filters.to_date);
		let html = `
			<style>      
				@media print {
					body {
						font-family: Arial, sans-serif;
						margin: 0;
						padding: 20px;
						font-size: 12px;
					}
					#header {
						background: #D8BFD8;
						padding: 10px;
						text-align: center;
						margin-bottom: 20px;
						font-size: 20px;
						border-radius: 5px;
					}
					.table {
						width: 100%;
						border-collapse: collapse;
						margin-bottom: 20px;
					}
					.table th, .table td {
						border: 1px solid #000;
						text-align: center;
						padding: 8px;
						font-size: 12px;
					}
					.table th {
						background-color: #f2f2f2;
						font-weight: bold;
					}
					}
					.highlight {
						background-color: #FFB400;
					}
					.clearfix::after {
						content: "";
						display: table;
						clear: both;
					}
					.ledger-header {
						font-size: 18px;
						font-weight: bold;
						text-align: center;
					}
					.logo-cell img {
						max-width: 60px; /* Slightly smaller logo for better spacing */
						height: auto;
						display: block;
						margin: 0 auto;
				}
				
			</style>
			<body>
				<table style="width: 100%;">
					<tr>
						<th colspan="2" class="ledger-header">
							<div class="logo-cell">
							<img src="/files/logo.png" alt="Logo">
							</div>
						</th>
					</tr>
					<tr>
						<td style="text-align: center;font-size: 24px;font-weight: bold;">${filters.ulb_city_code} : ${results.ulb}</td>
					</tr>
					<tr>
						<td>
							<p><strong>From Date:</strong> ${fromDateFormatted}<span class="separator"></span></p>
							<p><strong>To Date:</strong> ${toDateFormatted}</p>
						</td>
					</tr>
				</table>
						
				<p id="header">${__('Online Collection Report') }</p>
					<table class="table">
						<thead>
							<tr>
								<th>Receipt</th>
								<th>Registration No</th>
								<th>Payee Name</th>
								<th>Pay Date</th>
								<th>Amount</th>
							</tr>
						</thead>
					
			</body>
			<tbody>`;
	
			data.forEach(result => {
				html += `<tr>
						<td>${result.name || ''}</td>
						<td>${result.registration_no || ''}</td>
						<td>${result.firm_owner || ''}</td>
						<td>${result.transaction_date || ''}</td>
						<td>${result.total_paid || 0}</td>
					</tr>`;
			});
			
		
		const datatotalAmount = data.reduce((sum, row) => sum + row.total_paid, 0);
		// Add total row
		html += `<tr class="total-row">
					<td colspan="4"><strong>Total</strong></td>
					<td>${datatotalAmount}</td>
				</tr>`;
	
		html += `</tbody></table></body>`;
		return html;
	}
	function render_pdf(html, opts = {}) {
		var formData = new FormData();
		formData.append("html", html);
		if (opts.orientation) {
			formData.append("orientation", opts.orientation);
		}
		var xhr = new XMLHttpRequest();
		xhr.open("POST", "/api/method/frappe.utils.print_format.report_to_pdf");
		xhr.setRequestHeader("X-Frappe-CSRF-Token", frappe.csrf_token);
		xhr.responseType = "arraybuffer";
		xhr.onload = function (success) {
			if (this.status === 200) {
				var blob = new Blob([success.currentTarget.response], { type: "application/pdf" });
				var objectUrl = URL.createObjectURL(blob);
				let link = document.createElement("a");
				link.href = objectUrl;
				link.download = opts.report_name || "demand_Report.pdf";
				document.body.appendChild(link);
				link.click();
				document.body.removeChild(link);
			}
		};
		xhr.send(formData);
	}

	function searchTrade(filters, currentPage) {
		clearResults();
		const start = (currentPage - 1) * page.limit;
		frappe.call({
			method: "trade_license.trade_license.page.trade_online_collection_mis.trade_online_collection_mis.trade_online_collection_details",
			args: {
				...filters,
				start: start,
				limit: page.limit,
			},
			freeze: true,
			freeze_message: __("Loading Transaction Data..."),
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

	function generateDetailedReportExcel(results,data) {
		if (results.length === 0) {
			frappe.msgprint("No data available for download.");
			return;
		}

		let workbook = `<?xml version="1.0" encoding="UTF-8"?>
		<Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet"
					xmlns:o="urn:schemas-microsoft-com:office:office"
					xmlns:x="urn:schemas-microsoft-com:office:excel"
					xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet">
			<Worksheet ss:Name="Online Collection Report">
			<Table>
				<Row>
				<Cell><Data ss:Type="String">Receipt</Data></Cell>
				<Cell><Data ss:Type="String">Registration No</Data></Cell>
				<Cell><Data ss:Type="String">Payee Name</Data></Cell>
				<Cell><Data ss:Type="String">Pay Date</Data></Cell>
				<Cell><Data ss:Type="String">Amount</Data></Cell>
				</Row>`;
	
		data.forEach(result => {
			workbook += `
				<Row>
				<Cell><Data ss:Type="String">${result.name || ''}</Data></Cell>
				<Cell><Data ss:Type="String">${result.registration_no || ''}</Data></Cell>
				<Cell><Data ss:Type="String">${result.firm_owner || ""}</Data></Cell>
				<Cell><Data ss:Type="Number">${result.transaction_date||""}</Data></Cell>
				<Cell><Data ss:Type="String">${result.total_paid || ''}</Data></Cell>
				</Row>`;
		});
	
		workbook += `
			</Table>
			</Worksheet>
		</Workbook>`;
	
		const blob = new Blob([workbook], { type: 'application/vnd.ms-excel' });
		const link = document.createElement('a');
		link.href = URL.createObjectURL(blob);
		link.download = 'online_collection_report.xls';
		document.body.appendChild(link);
		link.click();
		document.body.removeChild(link);
	}
}
