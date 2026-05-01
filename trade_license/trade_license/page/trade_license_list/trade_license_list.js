frappe.pages['trade_license_list'].on_page_show = function (wrapper) {
    $(wrapper).empty();
    var page = frappe.ui.make_app_page({
        parent: wrapper,
        title: __('Trade License List'),
        single_column: true
    });

    const filters = [
        {
            fieldname: 'ulb_city_code', label: __('ULB'), fieldtype: 'Link', options: "ULB",reqd: true
        },
        { fieldname: "application_number", label: __("Application Number"), fieldtype: "Data" },
        { fieldname: "mobile", label: __("Mobile Number"), fieldtype: "Data" },
        { fieldname: "from_date", label: __("From Date"), fieldtype: "Date" },
        { fieldname: "to_date", label: __("To Date"), fieldtype: "Date" },
        { fieldname: "applicant_name", label: __("Applicant Name"), fieldtype: "Data" },
        { fieldname: 'ward', label: __('Ward'), fieldtype: 'Link', options: 'Ward', get_query: function () {
            return {
                query: "property_tax.controllers.queries.get_ward_filter",
                filters: {
                    "ulb_city_code": page.ulb_city_code.get_value()
                }
            };
        }},
        { fieldname: 'zone', label: __('Zone'), fieldtype: 'Link', options: 'Zone', get_query: function () {
            return {
                query: "property_tax.controllers.queries.get_zone_filter",
                filters: {
                    "ulb_city_code": page.ulb_city_code.get_value()
                }
            };
        }},
    ];

    frappe.require('assets/enp_theme/js/enp_report.js', function () {
        const button_wrapper = enp_reportPage.filters_load(page, filters);
        let permitted_ulb = frappe.defaults.get_user_permissions();
        const ulb_city_code = permitted_ulb.ULB && permitted_ulb.ULB.length > 0 ? permitted_ulb.ULB[0].doc : null;
        page.ulb_city_code.set_value(ulb_city_code);
        let fetchedData = null; 
        page_template = 'trade_license_list'
        let table_title = "Trade License List";
        let method = "trade_license.trade_license.page.trade_license_list.trade_license_list.get_license_list";
        const columns = [
            { id: 'application_number', name: __('Application Number'), editable: false },
            { id: 'applicant_name', name: __('Applicant Name'), editable: false },
            { id: 'zone', name: __('Zone'), editable: false },
            { id: 'ward', name: __('Ward'), editable: false },
            { id: 'created_by', name: __('Created By'), editable: false },
            { id: 'workflow_state', name: __('Level'), editable: false },
            { id: 'officer_id', name: __('Officer ID'), editable: false },
            { id: 'address', name: __('Address'), editable: false },
            { id: 'mobile', name: __('Mobile Number'), editable: false },
        ];
        enp_reportPage.set_call_data(filters,method,table_title,columns,page_template);
        $('.search-btn').on('click', function () {
            const filters_data = enp_reportPage.get_filter_values(page, filters);
            enp_reportPage.fetch_data(page, filters_data, method).then((data) => {
                enp_reportPage.store_data(data);
                fetchedData = data; 
                const table_wrapper = enp_reportPage.render_table(page, table_title);
                const table = $('.total-section').html($(frappe.render_template('trade_license_list', {})));
                $('.dt-dropdown').hide();
                $('.downloadPDF').remove();
                // $('.button-container').hide();
                enp_reportPage.set_datatable(table,columns,data);
                const pagination = enp_reportPage.update_pagination(page,table);
            });
        });
        $("#clear_btn").on("click", function () {
			$(".total-section").remove();
			$(".total-collection").remove();
			rowClicked = false;
		});
    
    $(document).on('click', '.downloadExcel', function () {
        const filters_data = enp_reportPage.get_filter_values(page, filters);
        filters_data.download_excel = 1;

        frappe.call({
            method: method,
            args: {
                filters: JSON.stringify(filters_data)
            },
            freeze: true,
            freeze_message: __("Preparing Excel, please wait..."),
            callback: function (r) {
    
                if (r.message && r.message.results && r.message.results.length > 0) {
    
                    const fullData = r.message.results;
    
                    const names = columns.map(column => column.name);
                    const ids = columns.map(column => column.id);
    
                    const reorderedData = fullData.map(row => {
                        return ids.map(id => row[id]);
                    });
    
                    const excelData = {
                        columns: names,
                        data: reorderedData
                    };
    
                    try {
                        enp_reportPage.generateExcel(excelData, 'Trade_License_List');
                    } catch (error) {
                        console.error('Excel generation error:', error);
                        frappe.msgprint(__('Error generating Excel file.'));
                    }
    
                } else {
                    frappe.msgprint(__('No data available to download.'));
                }
            }
        });
    });
    });
};
