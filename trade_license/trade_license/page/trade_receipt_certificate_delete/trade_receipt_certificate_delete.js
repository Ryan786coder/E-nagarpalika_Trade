frappe.pages['trade_receipt_certificate_delete'].on_page_show = function (wrapper) {
    $(wrapper).empty();
    var page = frappe.ui.make_app_page({
        parent: wrapper,
        title: __('Receipt/Certificate Delete'),
        single_column: true
    });

    $(page.body).addClass("page-layout-main-section");

    page.start = 0;
    page.clear_actions();
    page.clear_menu();
    page.clear_custom_actions();

    const filters = [
        { fieldname: 'ulb_city_code', label: __('ULB'), fieldtype: 'Link', options: "ULB", reqd: true },
        { fieldname: "registration_no", label: __("Registration Number"), fieldtype: "Data", reqd: true  },
        { fieldname: "delete_type", label: __("Delete Type"), fieldtype: "Select", options: "Certificate\nReceipt", reqd: true },
        { 
            fieldname: "dynamic_field", 
            label: __("Certificate Number / Receipt Number"), 
            fieldtype: "Data", 
            placeholder: __("Enter Certificate or Receipt Number"),
            hidden: 1,
            reqd: true 
        }
    ];

    const filterGroup = $('<div class="row"></div>').appendTo(page.body);
    const filterFields = {};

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
    const buttonGroup = $(`
        <div class="form-group row mt-4">
            <div class="col-sm-12 text-right">
                <button class="btn btn-outline-danger border border-danger clear-btn btn-md px-5 mr-2" id="clear_btn">${__('Clear')}</button>
                <button class="btn btn-primary search-btn btn-md px-5" id="search_btn">${__('Search')}</button>
            </div>
        </div>
    `).appendTo(page.body);

    $("#search_btn").on("click", () => {
        if (!validate_filters(page)) return;
        const filters = getFilterValues(filterFields);
        fetchAndUpdateTable(filters);
    });

    $("#clear_btn").on("click", () => {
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
        page.body.find(".result-container").remove();
    }

    function fetchAndUpdateTable(filters) {
        frappe.call({
            method: "trade_license.trade_license.page.trade_receipt_certificate_delete.trade_receipt_certificate_delete.fetch_filtered_data",
            args: { filters: JSON.stringify(filters) },  
            freeze: true,
            freeze_message: __("Fetching Records..."),
            callback: function(response) {
                if (response.message && response.message.results) {
                    displayResults(response.message.results);
                } else {
                    frappe.msgprint(__('No records found.'));
                }
            },
            error: function(error) {
                frappe.msgprint(__('Error fetching data. Please check the logs.'));
            }
        });
    }

    function displayResults(results) {
        clearResults();

        const tableContainer = $('<div class="result-container"></div>').appendTo(page.body);
        const headerWrapper = $('<div class="transaction-header" style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;"></div>').appendTo(tableContainer);
        $('<h4 style="color:#164897; margin-bottom: 20px;" class="form-section-heading"><u>' + __('Trade License Details') + '</u></h4>').appendTo(headerWrapper);
        
        const tableWrapper = $('<div class="datatable-container"></div>').appendTo(tableContainer);

        const columns = [
            { id: 'owner_name', name: __('Owner Name'), width: 180 },
            { id: 'registration_no', name: __('Registration No'), width: 150 },
            { id: 'start_date', name: __('Start Date'), width: 200 },
            { id: 'renewal_date', name: __('Renewal Date'), width: 200 },
            { id: 'firm_address', name: __('Address'), width: 300 },
            { id: 'total_amount_sum', name: __('Amount'), width: 120 }
        ];

        if (page.delete_type.get_value() === "Certificate") {
            columns.push({ id: 'certificate_no', name: __('Certificate Number'), width: 200 });
        } else if (page.delete_type.get_value() === "Receipt") {
            columns.push({ id: 'receipt_number', name: __('Receipt Number'), width: 200 });
        }

        const dataTable = new frappe.DataTable(tableWrapper[0], {
            columns: columns,
            data: results,
            layout: "fixed",
            serialNoColumn: false,
            noDataMessage: __("No records found"),
        });

        $(tableWrapper).on('click', '.dt-row', function(e) {
            e.preventDefault();
            const rowIndex = $(this).data('row-index');
            const rowData = results[rowIndex];

            if (rowData) {
                
                openDeleteRequestForm(rowData, page.delete_type.get_value());
            }
        });
    }

    function openDeleteRequestForm(rowData, deleteType) {
        if (deleteType === "Certificate") {
            frappe.new_doc('Trade Certificate Delete', {      
                registration_no: rowData.registration_no,
                certificate_no: rowData.certificate_no,
            });
        } else if (deleteType === "Receipt") {
            frappe.new_doc('Trade Receipt Delete', {
                registration_no: rowData.registration_no,
                receipt_number: rowData.receipt_number || '',

            });
        }
    }

 function validate_filters(page) {
    const deleteType = page.delete_type.get_value();
    const dynamicValue = page.dynamic_field.get_value();

    const validations = [
        {
            isInvalid: !page.ulb_city_code.get_value(),
            label: 'ULB'
        },
        {
            isInvalid: !deleteType,
            label: 'Delete Type'
        },
        {
            isInvalid: !page.registration_no.get_value(),
            label: 'Registration Number'
        },
        {
            isInvalid: deleteType === 'Certificate' && !dynamicValue,
            label: 'Certificate Number'
        },
        {
            isInvalid: deleteType === 'Receipt' && !dynamicValue,
            label: 'Receipt Number'
        }
    ];

    const missingFields = validations
        .filter(rule => rule.isInvalid)
        .map(rule => `<li>${rule.label}</li>`);

    if (missingFields.length > 0) {
        frappe.msgprint({
            title: __('Missing Required Fields'),
            indicator: 'red',
            message: __(
                `Please fill the following required fields: <ul>${missingFields.join('')}</ul>`
            )
        });
        return false;
    }

    return true;
}



    page.delete_type.$input.on("change", function() {
        const selectedOption = $(this).val().trim();
        if (selectedOption === "Certificate") {
            page.dynamic_field.df.label = "Certificate Number";
            page.dynamic_field.df.hidden = 0;
        } else if (selectedOption === "Receipt") {
            page.dynamic_field.df.label = "Receipt Number";
            page.dynamic_field.df.hidden = 0;
        } else {
            page.dynamic_field.df.hidden = 1;
        }
        page.dynamic_field.refresh();
    });
};
