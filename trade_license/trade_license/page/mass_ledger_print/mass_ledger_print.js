frappe.pages['mass-ledger-print'].on_page_show = function(wrapper) {
	$(wrapper).empty();
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: 'Mass Ledger Print',
		single_column: true
	});

	page.current_page = 1;
	page.page_size = 10;
	page.total_results = 0;

	// Clear existing actions
	page.clear_actions();
	page.clear_menu();
	page.clear_custom_actions();
	$(page.body).addClass("page-layout-main-section");

	// Render Search Criteria Section
	render_search_criteria(page);

	// Attach Button Actions
	attach_button_actions(page);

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
		page["ulb"].set_value(r.message.for_value);
		}
		}
		});
	}
}

function render_search_criteria(page) {
	$(`<h4 class="sc-bill-form-section-heading">${__('Search Criteria')}</h4>`).appendTo(page.body);

	const search_filters = get_search_filters(page);
	const filter_group = $('<div class="row"></div>').appendTo(page.body);

	search_filters.forEach((filter) => {
		const field_wrapper = $('<div class="col-md-3"></div>').appendTo(filter_group);
		const field = frappe.ui.form.make_control({
			df: filter,
			parent: field_wrapper,
			render_input: true
		});
		field.refresh();
		page[filter.fieldname] = field;
		
		if (filter.fieldname === "mobile") {
			validate_mobile_number(page);
		}
		field.df.onchange = function () {
			const search_filters = get_search_filters(page);
			$(".bill-search-btn").prop('disabled', false).text('Search');
			$('.sc-bill-download-button-container1').hide();
			clear_results(page);
		};
	});

	let permitted_ulb = frappe.defaults.get_user_permissions();
	const ulb_city_code = permitted_ulb.ULB && permitted_ulb.ULB.length > 0 ? permitted_ulb.ULB[0].doc : null;
	page.ulb.set_value(ulb_city_code);
}

function get_search_filters(page) {
	return [
		{ fieldname: "ulb", label: __("ULB Code"), fieldtype: "Link", options: "ULB", placeholder: __("Select ULB"), reqd: 1 },
		{ fieldname: "ward", label: __("Ward"), fieldtype: "Link", options: "Ward", placeholder: __("Select Ward"), get_query: () => get_query_filter(page, "ward") },
		{ fieldname: "zone", label: __("Zone"), fieldtype: "Link", options: "Zone", placeholder: __("Select Zone"), get_query: () => get_query_filter(page, "zone") },
		{ fieldname: "mobile", label: __("Mobile Number"), fieldtype: "Data", placeholder: __("Input Mobile Number") },
		{ fieldname: "from_amount", label: __("From Amount(Due)"), fieldtype: "Currency", placeholder: __("Enter Amount") },
		{ fieldname: "to_amount", label: __("To Amount(Due)"), fieldtype: "Currency", placeholder: __("Enter Amount") },
		{ fieldname: "trade_registration", label: __("Trade Registration Number"), fieldtype: "Small Text", placeholder: __("Input Trade Registration Number") }
	];
}

function get_query_filter(page, filter_name) {
	return {
		query: `property_tax.controllers.queries.get_${filter_name}_filter`,
		filters: {
			ulb_city_code: page.ulb.get_value()
		}
	};
}

function validate_mobile_number(page) {
	page.mobile.$input.on('blur', function () {
		const mobileNo = page.mobile.get_value();
		if (mobileNo && !/^\d{10}$/.test(mobileNo)) {
			frappe.msgprint({
				title: __('Invalid Mobile Number'),
				indicator: 'red',
				message: __('Please enter a valid 10-digit mobile number.')
			});
			page.mobile.set_value('');
		}
	});
}

function attach_button_actions(page) {
	const desc_msg = __('Click "View Ledger Print Logs" to check status or download old Generated ledgers.');

	const button_group = $(`
        <div class="sc-bill-form-group row mt-5">
            <div class="col-sm-6"><strong>${desc_msg}</strong></div>
            <div class="col-sm-12 text-right">
                <button class="btn btn-outline-danger border border-danger bill-clear-btn px-5 mr-2" id="clear_btn">${__('Clear')}</button>
                <button class="btn btn-primary bill-search-btn px-5" id="search_btn">${__('Search')}</button>
                <button class="btn btn-primary logs-btn px-5" id="sc_get_bill_print_log">${__('View Ledger Print Logs')}</button>
            </div>
        </div>
    `).appendTo(page.body);

	$(".bill-search-btn").on("click", function () {
		page.current_page = 1;
		$('.sc-bill-download-button-container1').show();
		const filters = gather_filters(page);
		clear_results(page);
		search_applications(filters, page);
	});

	$("#sc_get_bill_print_log").on("click", function () {	
		if (!page.ulb.get_value()) {
            frappe.msgprint({
                title: __('ULB Code Missing'),
                indicator: 'red',
                message: __('Please select the "ULB Code" before searching.')
            });
            return false;
        }
		$('.sc-bill-download-button-container1').hide();
		page.body.find(".sc-bill-result-container, .sc-logs-container").remove();
		const filters = gather_filters(page);
		sc_get_bill_print_log(filters.ulb).then(logs => sc_show_bill_logs(logs, page));
	});

	$(".bill-clear-btn").on("click", function () {
		clear_filters(page);
	});
}

function gather_filters(page) {
	return {
		ulb: page["ulb"].get_value(),
		ward: page["ward"].get_value(),
		zone: page["zone"].get_value(),
		mobile: page["mobile"].get_value(),
		name: page["trade_registration"].get_value(),
		from_amount: page["from_amount"].get_value(),
		to_amount: page["to_amount"].get_value(),
		page: page.current_page,
		page_size: page.page_size,
	};
}

function gather_filters_bulk(page) {
	return {
		ulb: page["ulb"].get_value(),
		ward: page["ward"].get_value(),
		zone: page["zone"].get_value(),
		mobile: page["mobile"].get_value(),
		from_amount: page["from_amount"].get_value(),
		to_amount: page["to_amount"].get_value(),
		name: page["trade_registration"].get_value(),
	};
}

function clear_results(page) {
	page.body.find(".sc-bill-result-container, .sc-logs-container").remove();
}

function clear_filters(page) {
	const search_filters = get_search_filters(page);
	search_filters.forEach(filter => {
		page[filter.fieldname].set_value("");
	});
	$(".bill-search-btn").prop('disabled', false).text('Search');
	$('.sc-bill-download-button-container1').hide();
	clear_results(page);
}

function search_applications(filters, page) {
	clear_results(page)
	frappe.call({
		method: "trade_license.trade_license.page.mass_ledger_print.mass_ledger_print.get_data_ledger_print",
		args: filters,
		freeze: true,
		freeze_message: "Searching Results...",
		callback: function (r) {
			console.log("Test : ",r);
			if (r.message && r.message.data && r.message.data.length > 0) {
				page.total_results = r.message.total_count;   
				display_results(r.message.data, page);	
				update_pagination(page);                     
			} else {
				page.total_results = 0;                      
				display_no_results_message(page);
				update_pagination(page);
			}
		}
	});
}


function update_results(page) {
	const filters = gather_filters(page);
	search_applications(filters, page);
}

function display_results(results, page) {

	let selectedApplication = [];
	const result_container = $('<div class="sc-bill-result-container" id="results"></div>').appendTo(page.body);

	const table = create_results_table(result_container);

	populate_table_rows(results, table, selectedApplication);
	add_select_all_functionality(table, selectedApplication, results);
	bindDownloadButtons(table, results, page);
	add_pagination_controls(page, result_container);
}

function create_results_table(container) {
	return $(
		`<style>
            .table thead { background-color: #eef2ff; }
            .table tbody tr:hover { background-color: #f5f5f5; }
        </style>
        <table class="table table-bordered">
            <thead>
                <tr>
                    <th><input type="checkbox" id="select_all"></th>
                    <th style="text-align: center; vertical-align: middle;">${__('Registration Number')}</th>
                    <th style="text-align: center; vertical-align: middle;">${__('Applicant Name')}</th>
                    <th style="text-align: center; vertical-align: middle;">${__('Firm Name')}</th>
					<th style="text-align: center; vertical-align: middle;">${__('Due Amount')}</th>
                    <th style="text-align: center; vertical-align: middle;">${__('Registration Date')}</th>
                </tr>
            </thead>
            <tbody></tbody>
        </table>`
	).appendTo(container);
}

function populate_table_rows(results, table, selectedApplication) {
	results.forEach(result => {
		const row = $(
			`<tr>
                <td><input type="checkbox" class="sc-bill-select-application" data-id="${result.name || ''}"></td>
                <td style="text-align: center; vertical-align: middle;">${result.name || ''}</td>
                <td style="text-align: center; vertical-align: middle;">${result.owner_name || ''}</td>
                <td style="text-align: center; vertical-align: middle;">${result.firm_name || ''}</td>
				<td style="text-align: center; vertical-align: middle;">${result.balance || ''}</td>
                <td style="text-align: center; vertical-align: middle;">${result.application_date || ''}</td>
            </tr>`
		).appendTo(table.find("tbody"));

		row.find("button").on("click", () => open_dialog(result));
		row.find(".sc-bill-select-application").on("change", function () {
			toggle_selected_application(this, selectedApplication);
		});
	});
}

function add_select_all_functionality(table, selectedApplication, results) {
	$("#select_all").on("change", function () {
		const isChecked = $(this).prop("checked");
		table.find(".sc-bill-select-application").prop("checked", isChecked);
		selectedApplication.length = 0;
		if (isChecked) {
			selectedApplication.push(...results.map(result => result.name));
		}
	});
}

function toggle_selected_application(checkbox, selectedApplication) {
	const appId = $(checkbox).data("id");
	if ($(checkbox).is(":checked")) {
		if (!selectedApplication.includes(appId)) selectedApplication.push(appId);
	} else {
		selectedApplication.splice(selectedApplication.indexOf(appId), 1);
	}
}



function add_pagination_controls(page, container) {
	const pagination_controls = $(`
		<div class="sc-bill-form-group row text-center sc-bill-result-container">
			<div class="col-sm-12">
				<button id="prev_btn" class="btn btn-secondary">${__('Previous')}</button>
				<span id="page_info" style="margin: 0 10px;">${__('Page')} ${page.current_page}</span>
				<button id="next_btn" class="btn btn-secondary">${__('Next')}</button>
			</div>
		</div>`
	).appendTo(container);

	$('#prev_btn').on('click', function () {
		if (page.current_page > 1) {
			page.current_page--;
			update_results(page);
		}
	});

	$('#next_btn').on('click', function () {
		if (page.current_page * page.page_size < page.total_results) {   
			page.current_page++;
			update_results(page);
		}
	});

	update_pagination(page);  
}


function bindDownloadButtons(table, finl, page) {
	const downloadAllButton = $(`
		<style>
			/* Floating Button Styles */
			.floating-button {
				position: fixed;
				bottom: 20px;
				right: 20px;
				background-color: #164897;
				color: white;
				border: none;
				border-radius: 50%;
				padding: 15px;
				font-size: 20px;
				cursor: pointer;
				z-index: 1000;
			}

			.floating-button i {
				font-size: 24px;
			}

			/* Download Button Container */
			.sc-bill-download-button-container {
				position: fixed;
				bottom: 80px; /* Positioned above the floating button */
				right: 30px;
				z-index: 999;
				display: none;
				background: white;
				border: 1px solid #ccc;
				border-radius: 8px;
				padding: 10px;
				box-shadow: 0 2px 8px rgba(0, 0, 0, 0.2);
			}

			/* Vertical Stack for Buttons */
			.sc-bill-download-button-inner {
				display: flex;
				flex-direction: column;
				gap: 10px;
			}

			.sc-bill-download-button-inner button {
				width: 100%;
			}
		</style>

		<!-- Floating Button -->
		<button class="floating-button" id="floating_button">
			<i class="fa fa-download"></i> 
		</button>

		<!-- Download Button Container (Vertical Layout) -->
		<div class="sc-bill-download-button-container" id="download_buttons">
			<div class="sc-bill-download-button-inner">
				<button class="btn btn-primary btn-md" id="download_all_btn_eng">${__('Download English')}</button>
				<button class="btn btn-primary btn-md" id="download_all_btn_hi">${__('Download Hindi')}</button>
				<button class="btn btn-primary btn-md" id="download_all_print_btn_eng">${__('Download English (All License)')}</button>
				<button class="btn btn-primary btn-md" id="download_all_print_btn_hi">${__('Download Hindi (All License)')}</button>
			</div>
		</div>
	`).appendTo(table.closest('.sc-bill-result-container'));

	// Toggle visibility on floating button click
	$("#floating_button").on("click", function () {
		$("#download_buttons").toggle(); // jQuery toggles visibility
	});


	$("#download_all_btn_eng").on("click", function () {
		const selectedRecords = [];
		table.find(".sc-bill-select-application:checked").each(function () {
			const recordId = $(this).data("id");
			const record = finl.find(item => item.name === String(recordId));
			if (record) selectedRecords.push(record);
		});

		if (selectedRecords.length > 0) {
			selectedRecords.forEach((sr) => {
				download_all_records(sr, page.ulb.get_value(), "en");
			});
		} else {
			msgprint('Please select at least one record to download.');
		}
	});

	$("#download_all_btn_hi").on("click", function () {
		const selectedRecords = [];
		table.find(".sc-bill-select-application:checked").each(function () {
			const recordId = $(this).data("id");
			const record = finl.find(item => item.name === String(recordId));
			if (record) selectedRecords.push(record);
		});

		if (selectedRecords.length > 0) {
			selectedRecords.forEach((sr) => {
				download_all_records(sr, page.ulb.get_value(), "hi");
			});
		} else {
			msgprint('Please select at least one record to download.');
		}
	});

	$("#download_all_print_btn_eng").on("click", () => {
		sc_get_print_for_all_connection(page, lang = "en")
	})

	$("#download_all_print_btn_hi").on("click", () => {
		sc_get_print_for_all_connection(page, lang = "hi")
	})
}


function update_pagination(page) {
	$('#page_info').text(`Page ${page.current_page}`);
	$('#prev_btn').prop('disabled', page.current_page === 1);
	$('#next_btn').prop('disabled', page.current_page * page.page_size >= page.total_results);
}

function download_all_records(selectedRecords, ulb, lang) {
	if (!selectedRecords || selectedRecords.length === 0) {
		msgprint(__('No records selected for download.'));
		return;
	}

	
	var jsonData = JSON.stringify(selectedRecords);
	let url = frappe.urllib.get_full_url("/api/method/trade_license.trade_license.page.mass_ledger_print.mass_ledger_print.generate_ledger_pdf");

	// Fetch the PDF from the backend 
	fetch(url, {
		method: 'POST',
		headers: {
			'Content-Type': 'application/json',
			'X-Frappe-CSRF-Token': frappe.csrf_token
		},
		body: JSON.stringify({
			document_ids: jsonData,
			language: lang,
			ulb,
		})
	})
		.then(response => response.blob())
		.then(blob => {
			let file_name = `trade_ledger.pdf`; // Adjust file name as needed
			let link = document.createElement('a');
			link.href = window.URL.createObjectURL(blob);
			link.download = file_name;
			link.click();
		})
		.catch(error => {
			console.error("Error generating PDF:", error);
		});
}

function display_no_results_message(page) {
	$('.sc-bill-download-button-container1').hide();
	const result_container = $('<div class="sc-bill-result-container"></div>').appendTo(
		page.body
	);
	const message = $(`<div>${__('No Data found based on the Search.')}</div>`)
		.css({
			"text-align": "center",
			"font-weight": "bold",
			padding: "200px",
			color: "#000000",
			"background-color": "#eef2ff",
			border: "2px solid #000000",
			"border-radius": "5px",
		})
		.appendTo(result_container);
}

//-------------- Download Print for All Connection--------------

let sc_get_print_for_all_connection = (page, lang) => {
	filters = gather_filters_bulk(page)
	param = { filters, lang }

	frappe.call({
		method: "trade_license.utils.print_utils.generate_bulk_ledger_zip",
		args: param,
		freeze: true,
		freeze_message: __("Initiating Ledger Prints..."),
		callback: function (r) {
			if (!r.exc) {
                frappe.msgprint(__("Ledger Generation is in Queue. Please, Come back shortly"))
				console.log("Queued")
        }
		},
	});
}


let sc_get_bill_print_log = (ulb) => {
	return new Promise((resolve, reject) => {
		frappe.call({
			method: "trade_license.utils.print_utils.sc_get_bill_print_logs",
			args: {
				ulb: ulb
			},
			freeze: true,
			freeze_message: __("Getting Bill Print Logs..."),
			callback: (r) => {
				if (r.message) {
					resolve(r.message)
				}
			},
		});
	});
};

let sc_show_bill_logs = (logs, page) => {
	if (logs.length > 0) {
		clear_results(page)
		const log_container = $('<div class="sc-logs-container" id="logs"></div>').appendTo(page.body);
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
						<th>${__('Satus')}</th>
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
				<td>
					${log.bill_prints
					? `<a href="${log.bill_prints}" download>${__('Download File')}</a>`
					: __("No File Available")}
				</td>
				</tr>
			`).appendTo(log_table.find("tbody"));

		})
	} else {
		display_no_results_message(page);
	}
}