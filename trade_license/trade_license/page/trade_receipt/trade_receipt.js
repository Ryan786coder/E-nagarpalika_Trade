frappe.pages['trade_receipt'].on_page_show = function (wrapper) {
    $(wrapper).empty();
    var page = frappe.ui.make_app_page({
        parent: wrapper,
        title: __("Receipt Download"),
        single_column: true,
    });

    page.start = 0;
    page.clear_actions();
    page.clear_menu();
    page.clear_custom_actions();

    let rowClicked = false;
    const filters = [
        { fieldname: 'ulb_city_code', label: __('ULB'), fieldtype: 'Link', options: "ULB" ,reqd : true},
        { fieldname: "from_amount", label: __("From Amount"), fieldtype: "Currency" },
        { fieldname: "to_amount", label: __("To Amount"), fieldtype: "Currency" },
        { fieldname: "numbersofrows", label: __("Numbers of Rows"), fieldtype: "Data" },
        { fieldname: "select_license_range_from", label: __("Select License Range From"), fieldtype: "Date" },
        { fieldname: "select_license_range_to", label: __("Select License Range To"), fieldtype: "Date" },
    ];

    frappe.require("assets/enp_theme/js/enp_report.js", function () {
        const buttonWrapper = enp_reportPage.filters_load(page, filters);

        $(".search-btn").on("click", function () {
            const filtersData = enp_reportPage.get_filter_values(page, filters);
            let permitted_ulb = frappe.defaults.get_user_permissions();

            const ulb_city_code = permitted_ulb.ULB && permitted_ulb.ULB.length > 0 ? permitted_ulb.ULB[0].doc : null;
            page.ulb_city_code.set_value(ulb_city_code);
            let fetchedData = null;
            const method = "trade_license.trade_license.page.trade_receipt.trade_receipt.get_receipt_details";
            const table_title = __("Receipt Details");
            const columns = [
                { id: "consumer_number", name: __("Registration Number"), width: 120, editable: false },
                { id: "old_registration_no", name: __("Old Registration Number"), width: 120, editable: false },
                { id: "registration_date", name: __("Registration Date"), width: 120, editable: false },
                { id: "consumer_name", name: __("Applicant Name"), width: 120, editable: false },
                { id: "consumer_address", name: __("Address"), width: 120, editable: false },
                { id: "total_payable", name: __("Total Amount"), width: 120, editable: false },
                { id: "owner", name: __("Received by"), width: 120, editable: false },
            ];

            enp_reportPage.fetch_data(page, filtersData, method).then((data) => {
                enp_reportPage.store_data(data);
                enp_reportPage.render_table(page, table_title);

                enp_reportPage.set_datatable($(".total-section"), columns, data);
                hide_button();
                $(".total-section").on("click", ".dt-row", function () {
                    if (rowClicked) return;
                    const rowIndex = $(this).data("row-index");
                    if (rowIndex === undefined) return;
                    const rowData = data[rowIndex];

                    if (rowData) {
                        $(".button-container").hide();
                        $(".form-section-heading").hide();
                        $(".filter_group").hide();
                        $(".button-container, .filter_group").hide();
                        enp_reportPage.set_datatable($(".total-section"), columns, [rowData]);
                        addreceiptActions(rowData);
                        rowClicked = true;
                    }
                    $(buttonWrapper).hide();
                    $(".col-md-2").hide();
                    $(".filter_group").hide();
                    hide_button();
                });
            });
        });

        $("#clear_btn").on("click", function () {
            $(".total-section, .total-collection").remove();
            rowClicked = false;
        });
    });
    function hide_button() {
        $(".button-container").hide();
        $(".dt-dropdown").remove();
        $(".dt-dropdown__toggle").remove();
    }
    function addreceiptActions(rowData) {
        const actionsHtml = `
            <div style="display: flex; gap: 20px;">
                <button class="btn btn-primary download-btn" data-language="en">${__("Download in English")}</button>
                <button class="btn btn-primary download-btn" data-language="hi">${__("Download in Hindi")}</button>
            </div>
        `;
        $(".total-section").after(actionsHtml);
        $(".download-btn").on("click", function () {
            getReceipt(rowData.consumer_number, $(this).data("language"), rowData);
        });
    }

    function getReceipt(reg_no, language, rowData) {
        if (!reg_no) {
            frappe.msgprint(__("Registration Number is missing."));
            return;
        }
        const url = "/api/method/trade_license.trade_license.page.trade_receipt.trade_receipt.duplicate_receipt_pdf";
        const param = { language: language, data: rowData };
        fetchAndDownloadPDF(param, url, `receipt_${reg_no}_${language}`);
    }

    function fetchAndDownloadPDF(param, url, filename) {
        fetch(url, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-Frappe-CSRF-Token": frappe.csrf_token,
            },
            body: JSON.stringify(param),
        })
            .then(response => response.blob())
            .then(blob => {
                const link = document.createElement("a");
                link.href = window.URL.createObjectURL(blob);
                link.download = `${filename}.pdf`;
                link.click();
            })
            .catch(error => console.error(__("Error generating PDF:"), error));
    }
};