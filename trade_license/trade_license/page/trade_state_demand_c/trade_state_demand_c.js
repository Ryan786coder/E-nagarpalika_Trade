frappe.pages['trade-state-demand-c'].on_page_show = function(wrapper) {
	$(wrapper).empty();
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: 'State Demand vs Collection Summary Report',
		single_column: true
	});

	page.current_page_summary = 1;
	page.page_size_summary = 10;
	page.total_results_summary = 0;
	page.current_page_detail = 1;
	page.page_size_detail = 50;
	page.total_results_detail = 0;


	page.clear_actions();
	page.clear_menu();
	page.clear_custom_actions();
  
	$(page.body).addClass("page-layout-main-section");
  
	$(`<h4 class="form-section-heading">${__("Search Criteria")}</h4>`).appendTo(
	  page.body,
	);

	const search_filters = [
		
		{
            fieldname: "from_date",
            label: __("From Date"),
            fieldtype: "Date",
            reqd: true,
        },
        {
            fieldname: "to_date",
            label: __("To Date"),
            fieldtype: "Date",
            reqd: true,
        },
		{
			fieldname: "assessment_year",
			label: __("Year"),
			fieldtype: "Link",
			options: "Fiscal Year",
			reqd: true,
			read_only: true,
			hidden: true,
		},
		{
			fieldname: "ulb_no",
			label: __("ULB"),
			fieldtype: "Data",
			hidden: true,
		},
	
	];
  
	const filter_group = $('<div class="row"></div>').appendTo(page.body);
	search_filters.forEach((filter) => {
	  const field_wrapper = $('<div class="col-md-3"></div>').appendTo(
		filter_group,
	  );
	  const field = frappe.ui.form.make_control({
		df: filter,
		parent: field_wrapper,
		render_input: true,
	  });
	  field.refresh();
	  page[filter.fieldname] = field;
  
	  field.df.onchange = function () {
		page.body.find(".transaction-table").remove();
		page.body.find(".result-container").remove();
		page.body.find(".pagination-container").remove();
	  };
	});
  
	page.assessment_year.set_value(erpnext.utils.get_fiscal_year(frappe.datetime.get_today()));
  
	const _button_group = $(
	  `<div class="form-group row">
			  <div class="col-sm-12 text-right">
			  	  <button class="btn btn-outline-danger border border-danger clear-btn btn-md px-5 mr-2" id="reset_btn">${__("Reset")}</button>		
				  <button class="btn btn-outline-danger border border-danger clear-btn btn-md px-5 mr-2" id="clear_btn">${__("Clear")}</button>
				  <button class="btn btn-primary search-btn btn-md px-5" id="search_btn">${__("Search")}</button>
			  </div>
		  </div>`,
	).appendTo(page.body);
  
	$("#search_btn").on("click", function () {
	  if (!validate_filters(page)) return;
	  page.current_page_summary = 1;
	  const filters = gather_filters(page);
	  ward_wise_collections(filters, page);
	});
  
	$("#clear_btn").on("click", function () {
	  page.body.find(".transaction-table").remove();
	  page.body.find(".result-container").remove();
	  page.body.find(".pagination-container").remove();
	  search_filters.forEach((filter) => {
		page[filter.fieldname].set_value("");
	  });
	});

	$("#reset_btn").on("click", function () {
	 window.location.reload();
	});
  
	function validate_filters(page) {
	  	const from_date = page.from_date.get_value();
		const to_date = page.to_date.get_value();
  
		if (!from_date || !to_date) {
			frappe.msgprint(__('Please fill all the required fields'));
			return;
		}

		if (from_date > to_date) {
			frappe.msgprint(__('From Date cannot be greater than To Date'));
			return;
		}
		return true;
	}
  
	function gather_filters(page) {
	  const filters = {};
	  search_filters.forEach((filter) => {
		filters[filter.fieldname] = page[filter.fieldname].get_value();
	  });
	  return filters;
	}
  function ward_wise_collections(filters, page) {
	  page.body.find(".transaction-table").remove();
	  page.body.find(".result-container").remove();
	  page.body.find(".pagination-container").remove();
  
	  frappe.call({
		method:
		  "trade_license.trade_license.page.trade_state_demand_c.trade_state_demand_c.search_report",
		args: filters,
		freeze: true,
		freeze_message: __("Searching..."),
		callback: function (r) {
		  if (r.message) {
			if (r.message.summary.length > 0) {
			  demand_display_result(r.message.summary, page);
			  create_pagination_controls(filters, page, true);
			} else {
			  display_no_results_message(page);
			}
		  } else {
			display_no_results_message(page);
		  }
		},
	  });
	}
  
	function demand_display_result(data, page) {
	  $(page.body).find(".transaction-table").remove();
  
	  const table_container = $(
		`<div class="transaction-table" style="margin-bottom: 50px;"></div>`,
	  ).appendTo(page.body);
	  const headerWrapper = $(
		'<div class="transaction-header" style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;"></div>',
	  ).appendTo(table_container);
	  $(
		`<h4 style="color:#164897; margin-bottom: 20px;" class="form-section-heading"><u>${__("ULB Wise Collection Summary")}</u></h4>`,
	  ).appendTo(headerWrapper);
  
	  const tableDiv = $('<div class="datatable-container"></div>').appendTo(
		table_container,
	  );
  
	  const columns = [
		{
			id: "ulb_code",
			name: __("<strong>ULB Code</strong>"),
			width: 100,
			editable: false,
		},
		{
			id: "ulb",
			name: __("<strong>ULB</strong>"),
			width: 200,
			editable: false,
		},
	
		/*{
			id: "total_connection",
			name: __("<strong>Total Sewerage Connection Count</strong>"),
			width: 250,
			editable: false,
		},
		{
			id: "current_year_demand",
			name: __("<strong>Current Year Demand</strong>"),
			width: 180,
			editable: false,
			format: (val) => frappe.format(val, { fieldtype: "Currency" }) || "",

		},
		{
			id: "arrear_year_demand",
			name: __("<strong>Arrear Demand</strong>"),
			width: 180,
			editable: false,
			format: (val) => frappe.format(val, { fieldtype: "Currency" }) || "",

		},*/
		{
			id: "demand",
			name: __("<strong>Total Demand</strong>"),
			width: 200,
			editable: false,
			format: (val) => frappe.format(val, { fieldtype: "Currency" }) || "",

		},
		/*{
			id: "current_year_collection",
			name: __("<strong>Current Year Collection</strong>"),
			width: 250,
			editable: false,
			format: (val) => frappe.format(val, { fieldtype: "Currency" }) || "",

		},
		{
			id: "arrear_year_collection",
			name: __("<strong>Arrear Collection</strong>"),
			width: 180,
			editable: false,
			format: (val) => frappe.format(val, { fieldtype: "Currency" }) || "",

		},*/
		{
			id: "collection",
			name: __("<strong>Total Collection</strong>"),
			width: 200,
			editable: false,
			format: (val) => frappe.format(val, { fieldtype: "Currency" }) || "",
		},
		/*{
			id: "percentage",
			name: __("<strong>Percentage</strong>"),
			width: 120,
			editable: false,
			format: (val) => frappe.format(val, { fieldtype: "Percent" }) || "",
		},*/
		];
    

    page.data_for_table_summary = data;

    const dataTable = new frappe.DataTable(tableDiv[0], {
      columns: columns,
      data: data,
      layout: "fixed",
      height: 400,
    });

	$(tableDiv).on('mouseenter', '.dt-row', function () {
		$(this).css('cursor', 'pointer');
	});

	const filters = gather_filters(page);
  
	const excelPdfButtonGroup = $(`
	<div class="form-group row" id="dc_mis_downloadPdfBtnGroup" style="margin-bottom: 10px;">
		<div class="col-sm-12 text-right">
			<button class="btn btn-sm btn-primary" style="margin-right: 10px;" id="dc_mis_downloadPDFBtn">
				<i class="fa fa-file-pdf-o" aria-hidden="true"></i>
				${__('PDF')}
			</button>
			<button class="btn btn-sm btn-success" style="margin-right: 10px;" id="dc_mis_downloadExcelBtn">
				<i class="fa fa-file-excel-o" aria-hidden="true"></i>
				${__('Excel')}
			</button>
		</div>
	</div>
	`).appendTo(headerWrapper);

	$('#dc_mis_downloadPDFBtn').on('click', function () {
		downloadFiles("pdf", filters);
	});

	$('#dc_mis_downloadExcelBtn').on('click', function () {
		downloadFiles("excel", filters);

	});
  
	 
  
	  /*$(table_container).on("click", ".dt-row", function () {
		const rowIndex = $(this).data("row-index");
		const rowData = page.data_for_table_summary[rowIndex];
  
		if (rowData && rowData.ulb_code) {
		  //filter_group.hide();
		  $(page.body).find(".form-section-heading").hide();
		  //_button_group.hide();
			page["ulb_no"].set_value(rowData.ulb_code);
  
		  page.current_page_detail = 1;
  
		  setTimeout(() => {
			const filters = gather_filters(page);
			sewerage_ward_wise_collection(filters, page);
		  }, 100);
		}
	  });*/
	}
  
	function sewerage_ward_wise_collection(filters, page) {	
	  page.body.find(".transaction-table").remove();
	  page.body.find(".result-container").remove();
	  page.body.find(".pagination-container").remove();
  
	  frappe.call({
		method:
		  "trade_license.trade_license.page.trade_state_demand_c.trade_state_demand_c.get_ward_wise_transactions",
		args: {
		  ...filters,
		  page: page.current_page_detail,
		  page_size: page.page_size_detail,
		},
		freeze: true,
		freeze_message: __("Searching..."),
		callback: function (r) {
		  if (r.message) {
			page.total_results_detail = r.message.total_results;
			if (page.total_results_detail > 0) {
			  new_table_for_all_record(r.message.results, page);
			  create_pagination_controls(filters, page, false);
			} else {
			  display_no_results_message(page);
			}
		  } else {
			display_no_results_message(page);
		  }
		},
	  });
	}
  
	function new_table_for_all_record(data, page) {
	  const table_container = $(
		`<div class="transaction-table" style="margin-bottom: 50px;"></div>`,
	  ).appendTo(page.body);
	  const headerWrapper = $(
		'<div class="transaction-header" style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;"></div>',
	  ).appendTo(table_container);
	  $(
		`<h4 style="color:#164897; margin-bottom: 20px;" class="form-section-heading"><u>${__("ULB Wise Transactions Detail")}</u></h4>`,
	  ).appendTo(headerWrapper);
  
	  const tableDiv = $('<div class="datatable-container"></div>').appendTo(
		table_container,
	  );
  
	  const columns = [
		{ id: "ulb", name: __("ULB Code"), width: 100, editable: false },
		{ id: "name", name: __("Transaction ID"), width: 200, editable: false },
		{ id: "ward", name: __("Ward"), width: 200, editable: false },
		{ id: "zone", name: __("Zone"), width: 200, editable: false },
		{
		  id: "total_payable",
		  name: __("Total Payable"),
		  width: 200,
		  editable: false,
		  format: (val) => frappe.format(val, { fieldtype: "Currency" }) || "",
		},
		{
		  id: "collection_type",
		  name: __("Collection Type"),
		  width: 200,
		  editable: false,
		},
		{ id: "payment_status", name: __("Payment Status"), width: 200, editable: false },
		{ id: "owner", name: __("Collected By"), width: 200, editable: false },
		{ id: "creation", name: __("Collected On"), width: 200, editable: false },
	  ];
  
	  page.data_for_table_detail = data;
  
	  const dataTable = new frappe.DataTable(tableDiv[0], {
		columns: columns,
		data: data,
		layout: "fixed",
		height: 400,
	  });
  
	  const filters = gather_filters(page);
  
	  const excelPdfButtonGroup = $(`
		<div class="form-group row" id="dc_mis_downloadPdfBtnGroup" style="margin-bottom: 10px;">
			<div class="col-sm-12 text-right">
				<button class="btn btn-sm btn-primary" style="margin-right: 10px;" id="dc_mis_downloadPDFBtn">
					<i class="fa fa-file-pdf-o" aria-hidden="true"></i>
					${__('PDF')}
				</button>
				<button class="btn btn-sm btn-success" style="margin-right: 10px;" id="dc_mis_downloadExcelBtn">
					<i class="fa fa-file-excel-o" aria-hidden="true"></i>
					${__('Excel')}
				</button>
			</div>
		</div>
	`).appendTo(headerWrapper);

	$('#dc_mis_downloadPDFBtn').on('click', function () {
		downloadFiles("pdf", { ...filters, detail: true });
	});

	$('#dc_mis_downloadExcelBtn').on('click', function () {
		downloadFiles("excel", { ...filters, detail: true });

	});
  
  
	}
  
	function downloadFiles(format, filters) {
	  const api_url = filters.detail
		? "/api/method/trade_license.trade_license.page.trade_state_demand_c.trade_state_demand_c.get_ward_wise_transactions"
		: "/api/method/trade_license.trade_license.page.trade_state_demand_c.trade_state_demand_c.search_report";
  
	  const data = { ...filters };
  
	  if (format === "excel") {
		data.for_excel = true;
	  } else if (format === "pdf") {
		data.for_pdf = true;
	  }
  
	  const queryString = new URLSearchParams(data).toString();
	  window.open(api_url + "?" + queryString, "_blank");
	}
  
	function create_pagination_controls(filters, page, is_summary) {
	  const total_results = is_summary
		? page.total_results_summary
		: page.total_results_detail;
	  const current_page = is_summary
		? page.current_page_summary
		: page.current_page_detail;
	  const page_size = is_summary
		? page.page_size_summary
		: page.page_size_detail;
	  const total_pages = Math.ceil(total_results / page_size);
  
	  if (total_pages === 0) return;
  
	  const pagination_container = $(
		'<div class="pagination-container text-center" style="margin-top: 20px;"></div>',
	  ).appendTo(page.body);
  
	  $('<button id="prev_btn" class="btn btn-secondary">Previous</button>')
		.appendTo(pagination_container)
		.prop("disabled", current_page === 1)
		.on("click", function () {
		  if (is_summary) {
			if (page.current_page_summary > 1) {
			  page.current_page_summary--;
			  ward_wise_collections(filters, page);
			}
		  } else {
			if (page.current_page_detail > 1) {
			  page.current_page_detail--;
			  sewerage_ward_wise_collection(filters, page);
			}
		  }
		});
  
	  $('<span class="mx-2">')
		.text(`Page ${current_page} of ${total_pages}`)
		.appendTo(pagination_container);
  
	  $('<button id="next_btn" class="btn btn-secondary">Next</button>')
		.appendTo(pagination_container)
		.prop("disabled", current_page === total_pages)
		.on("click", function () {
		  if (is_summary) {
			if (page.current_page_summary < total_pages) {
			  page.current_page_summary++;
			  ward_wise_collections(filters, page);
			}
		  } else {
			if (page.current_page_detail < total_pages) {
			  page.current_page_detail++;
			  sewerage_ward_wise_collection(filters, page);
			}
		  }
		});
	}
  
	function display_no_results_message(page) {
	  const result_container = $('<div class="result-container"></div>').appendTo(
		page.body,
	  );
	  result_container.append(
		`<p class="text-center">${__("No results found for the given filters.")}</p>`,
	  );
	}
  };
  
