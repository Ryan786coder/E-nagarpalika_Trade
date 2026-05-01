
frappe.pages['freeze-trade'].on_page_show = function (wrapper) {
    $(wrapper).empty();
    var page = frappe.ui.make_app_page({
        parent: wrapper,
        title: __('Freeze Trade'),
        single_column: true,
    });
    page.start = 0;
    page.clear_actions();
    page.clear_menu();
    page.clear_custom_actions();

    const filters = [
        { fieldname: 'ulb_city_code', label: __('ULB'), fieldtype: 'Link', options: "ULB", reqd: true },
        { fieldname: "registration_number", label: __("Registration Number"), fieldtype: "Data" },
        { fieldname: "old_registration_number", label: __("Old Registration Number"), fieldtype: "Data" },
        { fieldname: "applicant", label: __("Applicant Name"), fieldtype: "Data" },
        { fieldname: "firm_name", label: __("Firm Name"), fieldtype: "Data" },
        { fieldname: "mobile", label: __("Mobile Number"), fieldtype: "Data" },
        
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
        {
            fieldname: "freeze_status",
            label: "Freeze Status",
            fieldtype: "Select",
            options: "\nActive\nTemporary Freeze\nPermanent Freeze",  
            default: "Active"
        }
        
    ];
    frappe.require('assets/enp_theme/js/enp_report.js', function () {
        const button_wrapper = enp_reportPage.filters_load(page, filters);
        let permitted_ulb = frappe.defaults.get_user_permissions();
        const ulb_city_code = permitted_ulb.ULB && permitted_ulb.ULB.length > 0 ? permitted_ulb.ULB[0].doc : null;
        page.ulb_city_code.set_value(ulb_city_code);
        // Set default value after rendering
        if (page && page.freeze_status) {
            page.freeze_status.set_value("Active");
        }
        let method = "trade_license.trade_license.page.freeze_trade.freeze_trade.fetch_filtered_data";
		const table_title = __("Trade License Details");
		let page_template = ""
        const columns = [
            { id: 'name', name: __('Registration No'), width: 150, editable: false },
            { id: 'firm_name', name: __('Firm Name'), width: 200, editable: false },
            { id: 'owner_name', name: __('Applicant Name'), width: 200, editable: false },
            { id: 'address', name: __('Address'), width: 500, editable: false },
            { id: 'mobile', name: __('Mobile No'), width: 120, editable: false }
        ];
        enp_reportPage.set_call_data(filters,method,table_title,columns,page_template);
        $('.search-btn').on('click', function () {

            const ulb = page.ulb_city_code.get_value();
            if (!ulb) {
                frappe.msgprint({
                    title: __('Warning'),
                    indicator: 'orange',
                    message: __('Please select ULB first.')
                });
                return;
            }
            const filters_data = enp_reportPage.get_filter_values(page, filters);
            
            enp_reportPage.fetch_data(page, filters_data, method).then((data) => {
                enp_reportPage.store_data(data);
                
                const table_wrapper = enp_reportPage.render_table(page, table_title);
                $('.button-container').hide();
                
                const table = $('.total-section');
                enp_reportPage.set_datatable(table,columns,data);
                const pagination = enp_reportPage.update_pagination(page,table)
                $(table).on('click', '.dt-row', function (e) {
                    e.preventDefault();
                    const target = $(e.target);
                    if (target.closest('thead').length > 0) {
                        return;
                    }
                    const rowIndex = $(this).data('row-index');
                    const rowData = data[rowIndex];
                    if (rowData) {
                        frappe.new_doc("Trade Freeze", { trade_license: rowData.name });
                    }
                });
           
            });
        });
        
       $("#clear_btn").on("click", function () {
			$(".total-section").remove();
			$(".total-collection").remove();
			rowClicked = false;
		});
    });
}




  