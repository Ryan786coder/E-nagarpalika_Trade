frappe.pages["trade_duplicate_receipt"].on_page_show = function (wrapper) {
    $(wrapper).empty();
    var page = frappe.ui.make_app_page({
        parent: wrapper,
        title: __("Duplicate Receipt Download"),
        single_column: true,
    });

    page.start = 0;
    page.clear_actions();
    page.clear_menu();
    page.clear_custom_actions();

    let rowClicked = false;
    const filters = [{ fieldname: "registration_no", label: __("Registration Number"), fieldtype: "Data", reqd : true }];

    frappe.require("assets/enp_theme/js/enp_report.js", function () {
        const buttonWrapper = enp_reportPage.filters_load(page, filters);

        $(".search-btn").on("click", function () {
            const registration_no = page.registration_no.get_value();
            if (!registration_no) {
                frappe.msgprint({
                    title: __('Warning'),
                    indicator: 'orange',
                    message: __('Please provide Trade License Number')
                });
                return;
            }
            const filtersData = enp_reportPage.get_filter_values(page, filters);
            const method = "trade_license.trade_license.page.trade_duplicate_receipt.trade_duplicate_receipt.get_receipt_details";
            const table_title = __("License Details");
            const columns = [
                { id: "collection_name", name: __("Receipt Number"), width: 220, editable: false },
                { id: "creation", name: __("Receipt Date"), width: 120, editable: false },
                { id: "consumer_number", name: __("Registration Number"), width: 120, editable: false },
                { id: "registration_date", name: __("Registration Date"), width: 120, editable: false },
                { id: "owner_name", name: __("Applicant Name"), width: 120, editable: false },
                { id: "firm_name", name: __("Firm Name"), width: 120, editable: false },
                { id: "firm_address", name: __("Address"), width: 120, editable: false },
                { id: "total_paid", name: __("Total"), width: 120, editable: false },
                { id: "amount_in_words", name: __("Amount In Words"), width: 120, editable: false },
                { id: "owner", name: __("Received by"), width: 120, editable: false },
                { id: "mobile", name: __("Mobile"), width: 120, editable: false },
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
                        addReceiptActions(rowData);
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

    function addReceiptActions(rowData) {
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

    async function checkCashdeskExists(cashdesk_id) {
        if (!cashdesk_id) return false;

        try {
            const response = await fetch(`/api/resource/Trade Cash Desk/${cashdesk_id}`, {
                method: "GET",
                headers: {
                    "Accept": "application/json"
                }
            });

            if (response.status === 200) {
                const data = await response.json();
                return !!data.data;
            } else if (response.status === 404) {
                return false;
            } else {
                console.warn(`Unexpected response status: ${response.status}`);
                return false;
            }

        } catch (error) {
            console.error("Unexpected error checking cashdesk existence:", error);
            return false;
        }
    }


    function getReceipt(reg_no, language, rowData) {
        console.log(rowData)
        if (!reg_no) {
            frappe.msgprint(__("Registration Number is missing."));
            return;
        }
        (async () => {
            if (rowData.cashdesk_id && await checkCashdeskExists(rowData.cashdesk_id)) {
                const url = "/api/method/trade_license.trade_license.page.trade_receipt.trade_receipt.duplicate_receipt_pdf";
                const param = {
                    "registration_no": reg_no,
                    "language": language,
                    "data": rowData,
                    "katta_receipt_date": rowData.creation,
                    "type": "Duplicate"
                };
                fetchAndDownloadPDF(param, url, `Receipt_${reg_no}_${language}`);
            } else {
                const url = "/api/method/trade_license.trade_license.page.trade_receipt.trade_receipt.duplicate_receipt_pdf_no_cashdesk";
                const param = {
                    "registration_no": reg_no,
                    "language": language,
                    "data": rowData,
                    "katta_receipt_date": rowData.creation,
                    "type": "Duplicate"
                };
                fetchAndDownloadPDF(param, url, `Receipt_${reg_no}_${language}`);
            }
    })();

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