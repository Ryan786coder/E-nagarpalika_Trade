frappe.pages['trade_license_bill'].on_page_show = function(wrapper) {
    $(wrapper).empty();
    var page = frappe.ui.make_app_page({
        parent: wrapper,
        title: __("Bill Download"),
        single_column: true
    });

    $(page.body).addClass("page-layout-main-section");

    page.start = 0;
    page.clear_actions();
    page.clear_menu();
    page.clear_custom_actions();
    page.current_page = 1;
    page.limit = 20;
    page.receipt_list = []; 

    $(`<h4 class="form-section-heading-fm-trd-itm">${__("Search Criteria")}</h4>`).appendTo(page.body);

    const filters = [
        { fieldname: 'ulb_city_code', label: __('ULB'), fieldtype: 'Link', options: "ULB", reqd: true },
        { fieldname: "from_amount", label: __("From Amount"), fieldtype: "Currency" },
        { fieldname: "to_amount", label: __("To Amount"), fieldtype: "Currency" },
        { fieldname: "numbersofrows", label: __("Numbers of Rows"), fieldtype: "Data" },
        { fieldname: "select_license_range_from", label: __("Select License Range From"), fieldtype: "Date" },
        { fieldname: "select_license_range_to", label: __("Select License Range To"), fieldtype: "Date" },
    ];

    const filterGroup = $('<div class="row"></div>').appendTo(page.body);
    const filterFields = {};

    filters.forEach((filter) => {
        const fieldWrapper = $('<div class="col-md-2"></div>').appendTo(filterGroup);
        const field = frappe.ui.form.make_control({
            df: filter,
            parent: fieldWrapper,
            render_input: true,
        });
        field.refresh();

        filterFields[filter.fieldname] = field;
        page[filter.fieldname] = field;

        let permitted_ulb = frappe.defaults.get_user_permissions();
        if (filter.fieldname === 'ulb_city_code' && permitted_ulb.ULB && permitted_ulb.ULB.length > 0) {
            field.set_value(permitted_ulb.ULB[0].doc);
        }
    });

    const buttonGroup = $(`
        <div class="form-group row mt-4">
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
        const filters = getFilterValues(filterFields);
        searchReceipts(filters, page.current_page);
    });

    $("#clear_btn_trd_itm").on("click", () => {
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
        page.body.find(".transaction-table-trd-itm, .pagination-controls-trd-itm").remove();
    }

    function displayResults(receipt_list, currentPage) {
        clearResults();
        page.receipt_list = receipt_list;

        const table_container = $(`<div class="transaction-table-trd-itm" style="margin-bottom: 50px;"></div>`).appendTo(page.body);
        const headerWrapper = $('<div class="transaction-header-trd-itm" style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;"></div>').appendTo(table_container);
        $(`<h4 style="color:#164897; margin-bottom: 20px;" class="form-section-heading-trd-itm"><u>${__('Trade License Bills')}</u></h4>`).appendTo(headerWrapper);

        const resultContainer = $('<div class="datatable-container-trd-itm"></div>').appendTo(table_container);

        const columns = [
            { id: "trade_license", name: __("Registration Number"), width: 220, editable: false },
            { id: "old_registration_no", name: __("Old Registration Number"), width: 220, editable: false },
            { id: "trader_name", name: __("Applicant Name"), width: 250, editable: false },
            { id: "creation", name: __("Applicant Date"), width: 150, editable: false },
            { id: "consumer_address", name: __("Address"), width: 250, editable: false },
            { id: "firm_name", name: __("Trader Name"), width: 220, editable: false },
            { id: "demand_amount", name: __("Demand Amount"), width: 150, editable: false },
         
        ];

        const dataTable = new frappe.DataTable(resultContainer[0], {
            columns: columns,
            data: receipt_list,
            layout: "fixed",
            serialNoColumn: true,
            noDataMessage: __("No Bill data found"),
        });

        const downloadButtonsWrapper = $('<div></div>').appendTo(headerWrapper);
        const downloadExcelButton = $(`<button class="btn btn-sm btn-primary" style="margin-right: 10px;"><i class="fa fa-file-excel-o" aria-hidden="true"></i> ${__('Excel')}</button>`).appendTo(downloadButtonsWrapper);

        downloadExcelButton.on('click', function() {
            if (receipt_list.length > 0) {
                downloadFile('excel', getFilterValues(filterFields));
            } else {
                frappe.throw(__("No data to export"));
            }
        });

        downloadPdfButton.on('click', function() {
            if (receipt_list.length > 0) {
                downloadFile('pdf', getFilterValues(filterFields));
            } else {
                frappe.throw(__("No data to export"));
            }
        });

        $(resultContainer).on('click', '.trade_bill_download-button', function() {
            const reg_no = $(this).data('reg-no');
            const rowData = receipt_list.find(item => item.trade_license === reg_no);
            
            if (rowData) {
                downloadReceipt(reg_no, rowData);
            } else {
                frappe.msgprint(__("Registration Number is missing."));
            }
        });

        if (receipt_list && receipt_list.length >= page.limit) {
            const pagination_controls = $(`
                <div class="pagination-controls-trd-itm text-center mt-4">
                    <button class="btn btn-secondary" id="prev_page">${__('Previous')}</button>
                    <button class="btn btn-secondary" id="next_page">${__('Next')}</button>
                </div>
            `).appendTo(table_container);

            $("#prev_page").on("click", function() {
                if (page.current_page > 1) {
                    page.current_page--;
                    searchReceipts(getFilterValues(filterFields), page.current_page);
                }
            });

            $("#next_page").on("click", function() {
                page.current_page++;
                searchReceipts(getFilterValues(filterFields), page.current_page);
            });
        }
    }

    function downloadFile(format, filters) {
        const api_url = '/api/method/trade_license.trade_license.page.trade_license_bill.trade_license_bill.get_bill_details';
        const data = { ...filters };
        
        if (format === 'excel') {
            data.for_excel = true;
        } else if (format === 'pdf') {
            data.for_pdf = true;
        }
        
        delete data.start;
        delete data.limit;
        
        open_url_post(api_url, data);
    }

    function downloadReceipt(reg_no, rowData) {
        if (!reg_no) {
            frappe.msgprint(__("Registration Number is missing."));
            return;
        }
        
        frappe.call({
            method: "trade_license.trade_license.page.trade_license_bill.trade_license_bill.download_trade_bill",
            args: {
                registration_no: reg_no,
                data: rowData
            },
            freeze: true,
            freeze_message: __("Generating Bill..."),
            callback: function(response) {
                if (response.message && response.message.file_url) {
                    window.open(response.message.file_url, '_blank');
                } else if (response.message) {
                    const blob = base64ToBlob(response.message);
                    const link = document.createElement("a");
                    link.href = window.URL.createObjectURL(blob);
                    link.download = `receipt_${reg_no}.pdf`;
                    link.click();
                }
            },
            error: function() {
                frappe.msgprint(__("Error generating Bill. Please try again."));
            }
        });
    }

    function base64ToBlob(base64) {
        const binaryString = window.atob(base64);
        const bytes = new Uint8Array(binaryString.length);
        for (let i = 0; i < binaryString.length; i++) {
            bytes[i] = binaryString.charCodeAt(i);
        }
        return new Blob([bytes], { type: 'application/pdf' });
    }

    function searchReceipts(filters, currentPage) {
        clearResults();
        
        frappe.call({
            method: 'trade_license.trade_license.page.trade_license_bill.trade_license_bill.get_bill_details',
            args: {
                ...filters,
                start: (currentPage - 1) * page.limit,
                limit: page.limit
            },
            freeze: true,
            freeze_message: __("Loading Data..."),
            callback: (r) => {
                if (r.message) {
                    displayResults(r.message.receipt_list, currentPage);
                }
            },
            error: () => {
                frappe.msgprint(__("An error occurred while searching. Please try again."));
            }
        });
    }
};