frappe.pages['trade_zone_wise_mis'].on_page_show = function (wrapper) {
    $(wrapper).empty();
    var page = frappe.ui.make_app_page({
        parent: wrapper,
        title: __('Zone Wise Collection MIS'),
        single_column: true
    });

    $(page.body).addClass("page-layout-main-section");

    page.start = 0;
    page.limit = 20;
    page.current_page = 1;
    page.clear_actions();
    page.clear_menu();
    page.clear_custom_actions();
    $(`<h4 class="form-section-heading-zone-coln">${__("Search Criteria")}</h4>`).appendTo(page.body);
    const filters = [
        { fieldname: 'ulb_city_code', label: __('ULB'), fieldtype: 'Link', options: "ULB", reqd: true },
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
                fieldname: "collection_type",
                label: "Status",
                fieldtype: "Select",
                options: ["New Collection", "Renewal Collection", "Over All"].join("\n"),
                default: "New Collection",
                reqd: true ,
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
                <button class="btn btn-outline-danger border border-danger clear-btn btn-md px-5 mr-2" id="clear_btn_zone_coln">${__('Clear')}</button>
                <button class="btn btn-primary search-btn btn-md px-5" id="search_btn_zone_coln">${__('Search')}</button>
            </div>
        </div>
    `).appendTo(page.body);

    $("#search_btn_zone_coln").on("click", () => {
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
        searchZoneCollection(filters, page.current_page);
    });

    $("#clear_btn_zone_coln").on("click", () => {
        clearFilters(filterFields);
        clearResults();
    });

    function getFilterValues(filters) {
        return Object.fromEntries(
            Object.entries(filters).map(([key, field]) => [key, field.get_value()]).filter(([, value]) => value)
        );
    }

    function clearFilters(filters) {
        Object.values(filters).forEach((field) => field.set_value(""));
    }

    function clearResults() {
        page.body.find(".transaction-table-zone-coln").remove();
    }

    function displayResults(results, currentPage) {
        $(page.body).find('.transaction-table-zone-coln').remove();

        const table_container = $(`<div class="transaction-table-zone-coln" style="margin-bottom: 50px;"></div>`).appendTo(page.body);
        const headerWrapper = $('<div class="transaction-header-zone-coln" style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;"></div>').appendTo(table_container);
        $(`<h4 style="color:#164897; margin-bottom: 20px;" class="form-section-heading-zone-coln"><u>${__('Zone Wise Collection Report')}</u></h4>`).appendTo(headerWrapper);

        const resultContainer = $('<div class="datatable-container-zone-coln"></div>').appendTo(table_container);

        const columns = [
            { id: 'zone', name: __('Zone'), width: 450, editable: false },
            { id: 'count', name: __('Receipt Count'), width: 450, editable: false },
            { id: 'amount', name: __('Amount'), width: 450, editable: false }
        ];

        const dataTable = new frappe.DataTable(resultContainer[0], {
            columns: columns,
            data: results,
            layout: "fixed",
            serialNoColumn: false,
            noDataMessage: __("No collection data found"),
        });
        const filters = gather_filters(page);
        const downloadButtonsWrapper = $('<div></div>').appendTo(headerWrapper);
        const downloadExcelButton = $(`<button class="btn btn-sm btn-primary" style="margin-right: 10px;"><i class="fa fa-file-excel-o" aria-hidden="true"></i> ${__('Excel')}</button>`).appendTo(downloadButtonsWrapper);
        const downloadPdfButton = $(`<button class="btn btn-sm btn-primary"><i class="fa fa-file-pdf-o" aria-hidden="true"></i> ${__('PDF')}</button>`).appendTo(downloadButtonsWrapper);

        downloadExcelButton.on('click', function () {
            if(results.length>0){
             
                downloadFile('excel', { ...filters });
            } else {
                frappe.throw(__("No data to export"));

                
            }
            
        });

        downloadPdfButton.on('click', function () {
            if(results.length>0){
            downloadFile('pdf', { ...filters });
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
                searchZoneCollection(getFilterValues(filterFields), page.current_page);
            }
        });

        $("#next_page").on("click", function () {
            page.current_page++;
            searchZoneCollection(getFilterValues(filterFields), page.current_page);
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
        const api_url = '/api/method/trade_license.trade_license.page.trade_zone_wise_mis.trade_zone_wise_mis.fetch_zone_collection_data';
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
    const collection_type = page.collection_type.get_value();
    const from_date = page.from_date.get_value();
	const to_date = page.to_date.get_value();

    if (from_date > to_date) {
        frappe.msgprint(__('From Date cannot be greater than To Date'));
        return false;
    }

    if (!ulb_city_code) {
        frappe.msgprint({
            title: __('Missing Data'),
            indicator: 'red',
            message: __('Please select the ULB before searching.')
        });
        return false;
    }

     if (!from_date) {
        frappe.msgprint({
            title: __('Missing Data'),
            indicator: 'red',
            message: __('Please select From Date before searching.')
        });
        return false;
    }

     if (!to_date) {
        frappe.msgprint({
            title: __('Missing Data'),
            indicator: 'red',
            message: __('Please select To Date before searching.')
        });
        return false;
    }


    if (!collection_type) {
        frappe.msgprint({
            title: __('Missing Data'),
            indicator: 'red',
            message: __('Please select the Collection Type before searching.')
        });
        return false;
    }

        return true;
    }

    function searchZoneCollection(filters, currentPage) {
        clearResults();

        const start = (currentPage - 1) * page.limit;
        frappe.call({
            method: "trade_license.trade_license.page.trade_zone_wise_mis.trade_zone_wise_mis.fetch_zone_collection_data",
            args: {
                ...filters,
                start: start,
                limit: page.limit,
            },
            freeze: true,
            freeze_message: __("Loading Collection Data..."),
            callback: (r) => {
                if (r.message) {
                    displayResults(r.message, currentPage);
                }
            },
            error: () => {
                frappe.msgprint(__("An error occurred while searching. Please try again."));
            },
        });
    }
};