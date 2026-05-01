frappe.pages['digital-signature'].on_page_show = async function (wrapper) {
    $(wrapper).empty();
    const page = frappe.ui.make_app_page({
        parent: wrapper,
        title: __('Digital Signature'),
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
        { fieldname: 'ulb_city_code', label: __('ULB'), fieldtype: 'Link', options: 'ULB', reqd: true },
        { fieldname: 'fiscal_year', label: __('Fiscal Year'), fieldtype: 'Link', options: "Fiscal Year", reqd: true },
        { fieldname: 'registration_number', label: __('Registration Number'), fieldtype: 'Data' },
        { fieldname: 'application_no', label: __('Application Number'), fieldtype: 'Data' },
        { fieldname: 'old_registration_number', label: __('Old Registration Number'), fieldtype: 'Data' },
        { fieldname: 'applicant', label: __('Applicant Name'), fieldtype: 'Data' },
        { fieldname: 'firm_name', label: __('Firm Name'), fieldtype: 'Data' },
        { fieldname: 'mobile', label: __('Mobile Number'), fieldtype: 'Data' },
        { fieldname: 'from_date', label: __('From Date'), fieldtype: 'Date' },
        { fieldname: 'to_date', label: __('To Date'), fieldtype: 'Date' },
        { fieldname: 'certificate_type', label: __('Certificate Type'), fieldtype: 'Select', options: ['All','New','Renewal'] }
        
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

        if (filter.fieldname === 'certificate_type' && !field.get_value()) {
            field.set_value('All');
        }


		filterFields[filter.fieldname] = field;
		page[filter.fieldname] = field;

        //based on current date fetch fiscal year automatically
            const today = frappe.datetime.get_today();
            frappe.call({
                method: "erpnext.accounts.utils.get_fiscal_year",
                args: {
                    date: today
                },
                callback: function(response) {
                    if (response.message) {
                        let fiscal_year = response.message[0];
                        page.fiscal_year.set_value(fiscal_year);		
                    }
                }
            });

		$(page.body).find(`.pagination-controls-trd-itm, .datatable-container-trd-itm, .form-section-heading-trd-itm, .transaction-header-trd-itm, .transaction-table-trd-itm
			.form-section-heading-fm-trd-itm`).remove(); 
	});

    const savedFilters = localStorage.getItem('digital_signature_filters');
    if (savedFilters) {
        const filtersToLoad = JSON.parse(savedFilters);
        Object.entries(filtersToLoad).forEach(([key, value]) => {
            if (page[key]) {
                page[key].set_value(value);
            }
        });
        setTimeout(() => {
            searchTrade(filtersToLoad, page.current_page);
        }, 1000); 

    }

    const desc_msg = __('Click Clear button to clear saved filters');
    const desc_msg2 = __('Before proceeding with the Digital Signature, please verify the certificate details by selecting ‘Certificate without DS’.');
    const desc_msg3 = __('डिजिटल सिग्नेचर करने से पहले, कृपया ‘Certificate without DS’ पर क्लिक करके प्रमाणपत्र के विवरण की जाँच कर लें।');

    const buttonGroup = $(`
        <div class="form-group row mt-4">
            <div class="col-sm-12">
                <div class="text-danger font-weight-bold h5">Note :</div>
                <div class="ml-3">
                    <div class="mb-1">${desc_msg}</div>
                    <div class="mb-1">${desc_msg2}</div>
                    <div class="mb-3">${desc_msg3}</div>
                </div>
            </div>
            <div class="col-sm-12 text-right">
                <button class="btn btn-outline-danger border border-danger clear-btn btn-md px-5 mr-2" id="clear_btn_trd_itm">${__('Clear')}</button>
                <button class="btn btn-primary search-btn btn-md px-5" id="search_btn_trd_itm">${__('Search')}</button>
            </div>
        </div>
    `).appendTo(page.body);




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

        const fiscal_year = page.fiscal_year.get_value();
		if (!fiscal_year) {
			frappe.msgprint({
				title: __('Warning'),
				indicator: 'orange',
				message: __('Please select Fiscal Year.')
			});
			return;
		}

		$(page.body).find(`.pagination-controls-trd-itm, .datatable-container-trd-itm, .form-section-heading-trd-itm, .transaction-header-trd-itm, .transaction-table-trd-itm
			.form-section-heading-fm-trd-itm`).remove(); 
        const filters = getFilterValues(filterFields);
		searchTrade(filters, page.current_page);
	});

    $("#clear_btn_trd_itm").on("click", () => {
        localStorage.removeItem('digital_signature_filters');
        Object.values(filterFields).forEach(field => field.set_value(''));
		clearFilters(filterFields);

	});

    function saveFilters() {
        const filterValues = {};
        Object.keys(filterFields).forEach(key => {
            filterValues[key] = page[key].get_value();
        });
        localStorage.setItem('digital_signature_filters', JSON.stringify(filterValues));
    }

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

		$(page.body).find(`.pagination-controls-trd-itm, .datatable-container-trd-itm, .form-section-heading-trd-itm, .transaction-header-trd-itm, .transaction-table-trd-itm
			.form-section-heading-fm-trd-itm`).remove(); 

		const table_container = $(`<div class="transaction-table-trd-itm" style="margin-bottom: 50px;"></div>`).appendTo(page.body);
		const headerWrapper = $('<div class="transaction-header-trd-itm" style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;"></div>').appendTo(table_container);
		$(`<h4 style="color:#164897; margin-bottom: 20px;" class="form-section-heading-trd-itm"><u>${__('Trade License Details')}</u></h4>`).appendTo(headerWrapper);

		const resultContainer = $('<div class="datatable-container-trd-itm"></div>').appendTo(table_container);

        const columns = [
            { id: 'name', name: __('Registration No'), width: 150 },
            { id: 'application_no', name: __('Application No'), width: 150 },
            { id: 'firm_name', name: __('Firm Name'), width: 200 },
            { id: 'owner_name', name: __('Applicant Name'), width: 200 },
            { id: 'address', name: __('Address'), width: 400 },
            { id: 'mobile', name: __('Mobile No'), width: 120 },
            { id: 'certificate_without_ds', name: __('Certificate Without DS'), format: () => `<button class="certificate_without_ds-button btn btn-sm btn-info">${__('Certificate Without DS')}</button>`, width: 200 },
            { id: 'digital_signature', name: __('Digital Signature'), format: () => `<button class="signature-button btn btn-sm btn-info">${__('Digital Signature')}</button>`, width: 200 },
        ];

		const dataTable = new frappe.DataTable(resultContainer[0], {
			columns: columns,
			serialNoColumn: true,
			data: results,
			layout: "fixed",
			noDataMessage: __("No data found"),
		});
        
        // const table = $('.total-section');
        
        const table = $('.datatable-container-trd-itm');  // FIXED

        $(table).on('click', '.signature-button', function (event) {
            event.preventDefault();
            const rowIndex = $(this).closest('.dt-row').attr('data-row-index');
            const rowData = results[rowIndex];

            if (rowData) {
                signature_button(rowData);
                // $(button_wrapper).hide();
                $(".filter_group").hide();
            }
        });

        $(table).on('click', '.certificate_without_ds-button', function (event) {
            event.preventDefault();
            const rowIndex = $(this).closest('.dt-row').attr('data-row-index');
            const rowData = results[rowIndex]; // <-- This 'data' is undefined; see note below

            if (rowData && rowData.name) {
                frappe.call({
                    method: 'trade_license.trade_license.page.digital_signature.digital_signature.download_without_ds_certificate_pdf',
                    args: {
                        registration_no: rowData.name,
                        fiscal_year: page.fiscal_year.get_value()
                    },
                    freeze: true, 
                    freeze_message: __("Certificate generation is in progress. Please wait..."), 
                    callback: function (r) {
                        if (r.message?.file_url) {
                            const link = document.createElement("a");
                            link.href = r.message.file_url;
                            link.download = "";
                            document.body.appendChild(link);
                            link.click();
                            document.body.removeChild(link);
                        } else {
                            frappe.msgprint("Your certificate is now available. Kindly click the button again to initiate the download.");
                        }
                    }
                });
            } else {
                frappe.msgprint(__("Registration Number is missing."));
            }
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

    function searchTrade(filters, currentPage) {
        saveFilters();
		page.body.find('.scnpr-pagination-container').remove();
		clearResults();
        const start = (currentPage - 1) * page.page_size;

        if (filters["certificate_type"]=="All") {
            frappe.call({
                method: "trade_license.trade_license.page.digital_signature.digital_signature.fetch_trade_item_filtered_data",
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
        }else{
            frappe.call({
                method: "trade_license.trade_license.page.digital_signature.digital_signature.fetch_trade_item_filtered_data_new_renew",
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
	}

        $('#clear_btn').on("click", () => {
            clearFilters(filterFields);
        });

    async function signature_button(rowData) {
        const result = await frappe.call({
            method: 'trade_license.trade_license.page.digital_signature.digital_signature.digi_sign_method',
            args: { name: rowData.name },
        });

        if (result.message) {
            const [esigner_url, digi_id, trade_id] = result.message;
            try {
                const res = await enp_integration.emudra.emudra_status_check(trade_id, esigner_url); 
                if (res.status === 'Completed') {
                    await frappe.call({
                        method: 'trade_license.trade_license.page.digital_signature.digital_signature.update_digi_sign',
                        args: {
                            digi_id,
                            e_sig_url: res.file_url,
                            user_info: rowData,
                            ulb: page.ulb_city_code.get_value()
                        },
                        callback: (r) => {frappe.msgprint(__(`Certificate is digitally signed for ${trade_id}`))
                        //frappe.set_route('/app/trade-license')
                        window.location.reload()

                    }
                    });
                }
            } catch (err) {
                frappe.msgprint(__('Failed to fetch signature status.'));
                // Send error to backend for logging
                await frappe.call({
                    method: 'trade_license.trade_license.page.digital_signature.digital_signature.error_log_digital_signature',
                    args: {
                        trade_id,
                        error_message: err.message || "Unknown error",
                        error_stack: err.stack || "",
                    }
                });

                console.error("Signature Check Error:", err);
            }
        }
    }



    function create_pagination_controls(filters, page) {
        const total_pages = Math.ceil(page.total_results / page.page_size);
        if (total_pages === 0) return;

        const pagination_container = $('<div class="scnpr-pagination-container text-center" style="margin-top: 20px;"></div>').appendTo(page.body);

        $('<button class="btn btn-secondary">Previous</button>')
            .prop('disabled', page.current_page === 1)
            .appendTo(pagination_container)
            .on('click', () => {
                if (page.current_page > 1) {
                    page.current_page--;
                    $('.search-btn').click();
                }
            });

        $('<span class="mx-2">')
            .text(__('Page {0} of {1}', [page.current_page, total_pages]))
            .appendTo(pagination_container);

        $('<button class="btn btn-secondary">Next</button>')
            .prop('disabled', page.current_page === total_pages)
            .appendTo(pagination_container)
            .on('click', () => {
                if (page.current_page < total_pages) {
                    page.current_page++;
                    $('.search-btn').click();
                }
            });
    }

};
