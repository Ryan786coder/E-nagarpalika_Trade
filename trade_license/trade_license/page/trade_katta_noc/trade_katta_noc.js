frappe.pages['trade-katta-noc'].on_page_load = function(wrapper) {
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: 'Trade Katta NOC',
		single_column: true
	});
	$(page.body).addClass("page-layout-main-section");

	page.start = 0;
	page.clear_actions();
	page.clear_menu();
	page.clear_custom_actions();
	// Header Section
	$(`<h4 class="form-section-heading"><b>${__('Search Criteria')}</b></h4>`);
	
	// Filter Section
	const filters = [
		{   fieldname: 'ulb_city_code', 
			label: __('ULB'), 
			fieldtype: 'Link', 
			options: "ULB",
			reqd: true,
		},
		{
			fieldname: "user_id", label: "User By",	fieldtype: "Link",	options: "User", placeholder: "User ID",
			reqd: false,
			reqd: true,
			get_query: function () {
				return {
					query: 'trade_license.controllers.queries.get_username_filter',
				};
			}
		},
		{
			fieldname: "assessment_year",
			label: __("Assessment Year"),
			fieldtype: 'Link',
			options: "Fiscal Year",
			reqd: true
		}
	];
    frappe.require('assets/enp_theme/js/enp_report.js', function () {
        const button_wrapper = enp_reportPage.filters_load(page, filters);
        let permitted_ulb = frappe.defaults.get_user_permissions();
        const ulb_city_code = permitted_ulb.ULB && permitted_ulb.ULB.length > 0 ? permitted_ulb.ULB[0].doc : null;
        page.ulb_city_code.set_value(ulb_city_code);

        let method = "trade_license.trade_license.page.trade_katta_noc.trade_katta_noc.fetch_filtered_data";
		const table_title = __("Trade License Details");
		let page_template = ""
        const columns = [
            { id: 'parent', name: __('ULB'), width: 150, editable: false },
            { id: 'user', name: __('Katta User ID'), width: 200, editable: false },
            { id: 'katta_book_number', name: __('Katta Number'), width: 200, editable: false },
            { id: 'assessment_year', name: __('Assessment Year'), width: 200, editable: false },
            { id: 'page_number_from', name: __('From Serial no'), width: 120, editable: false },
            { id: 'page_number_to', name: __('To Serial no'), width: 120, editable: false },
            { id: 'payment_mode', name: __('Katta Type'), width: 120, editable: false },
            { id: 'unused_receipts', name: __('Remaining Katta Numbbers'), width: 400, editable: false }
        ];
        enp_reportPage.set_call_data(filters,method,table_title,columns,page_template);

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

        $('.search-btn').on('click', function () {
            page.body.find(".transaction-table-mwwc").remove();
            const ulb = page.ulb_city_code.get_value();
            const user_id = page.user_id.get_value();
            const assessment_year = page.assessment_year.get_value();
            if (!ulb) {
                frappe.msgprint({
                    title: __('Warning'),
                    indicator: 'orange',
                    message: __('Please select ULB first.')
                });
                return;
            }
            if (!user_id) {
                frappe.msgprint({
                    title: __('Warning'),
                    indicator: 'orange',
                    message: __('Please select User ID first.')
                });
                return;
            }
            if (!assessment_year) {
                frappe.msgprint({
                    title: __('Warning'),
                    indicator: 'orange',
                    message: __('Please select Assessment Year first.')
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
                // const pagination = enp_reportPage.update_pagination(page,table)
                $(table).on('click', '.dt-row', function (e) {
                    e.preventDefault();
                    const target = $(e.target);
                    if (target.closest('thead').length > 0) {
                        return;
                    }
                    const rowIndex = $(this).data('row-index');
                    const rowData = data[rowIndex];

                    new_table_for_katta_record(rowData.katta_book_number, rowData.parent, page.assessment_year.get_value())
  
                });
           
            });
        });
        
       $("#clear_btn").on("click", function () {
			$(".total-section").remove();
			$(".total-collection").remove();
			rowClicked = false;
		});
    });


    function new_table_for_katta_record(book_number, ulb, assessment_year) {
        page.body.find(".transaction-table-mwwc").remove();
        const table_container = $(`<div class="transaction-table-mwwc" style="margin-bottom: 50px;"></div>`).appendTo(page.body);
        const headerWrapper = $('<div class="transaction-header-trd-frz" style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;"></div>').appendTo(table_container);
		$(`<h4 style="color:#164897; margin-bottom: 20px;" class="form-section-heading-trd-frz"><u>${__('')}</u></h4>`).appendTo(headerWrapper);
        
        const downloadButtonsWrapperDetail = $('<div></div>').appendTo(headerWrapper);
        const downloadExcelButtonDetail = $(`<button class="btn btn-sm btn-primary" style="margin-right: 10px;"><i class="fa fa-file-excel-o" aria-hidden="true"></i> ${__('Excel')}</button>`).appendTo(downloadButtonsWrapperDetail);
        const downloadPdfButtonDetail = $(`<button class="btn btn-sm btn-primary"><i class="fa fa-file-pdf-o" aria-hidden="true"></i> ${__('PDF')}</button>`).appendTo(downloadButtonsWrapperDetail);

        let receipt_method = "trade_license.trade_license.page.trade_katta_noc.trade_katta_noc.fetch_collection_katta_details";
        const receipt_table_title = __("Trade License Details");
        let page_template = ""
        const receipt_columns = [
            { id: 'katta_book_no', name: __('Katta Number'), width: 200, editable: false },
            { id: 'katta_receipt_no', name: __('Katta Receipt No'), width: 200, editable: false },
            { id: 'katta_collection_user', name: __('Cashier Name'),width:200,editable:false  },
            { id: 'cashdesk_id', name: __('Receipt No.'),width:200,editable:false  },
            { id: 'registration_no', name: __('Registration No.'), width: 200, editable: false },
            { id: 'firm_name', name: __('Firm Name'), width: 200, editable: false },
			{ id: 'total_paid', name: __('Total'), width: 200, editable: false },
			{ id: 'katta_receipt_date', name: __('Collection Date'), width: 200, editable: false },
			{ id: 'katta_collection_user', name: __('User ID'), width: 200, editable: false },
			{ id: 'payment_mode', name: __('Pay Type'), width: 200, editable: false },
			{ id: 'katta_receipt_date', name: __('Posting Date'), width: 200, editable: false },
        ];

        const filters = gather_filters(page)
        page.data_for_table_detail = book_number;
        filters.book_number = book_number;
        enp_reportPage.set_call_data(filters,receipt_method,receipt_table_title,receipt_columns,page_template);

        enp_reportPage.fetch_data(page, filters, receipt_method).then((data) => {
            enp_reportPage.store_data(data);

            const table = $('.total-section');
            enp_reportPage.set_datatable(table,receipt_columns,data);

            filters.book_number = book_number;
            
            downloadExcelButtonDetail.on('click', function () {
                downloadFile('excel', { ...filters, detail: true });
            });
    
            downloadPdfButtonDetail.on('click', function () {
                downloadFile('pdf', { ...filters, detail: true });
            });

        });
    }


	function downloadFile(format, filters) {
		const api_url = '/api/method/trade_license.trade_license.page.trade_katta_noc.trade_katta_noc.fetch_collection_katta_details';
        
		const data = { ...filters };

		if (format === 'excel') {
			data.for_excel = true;
		} else if (format === 'pdf') {
			data.for_pdf = true;
		}
        
		open_url_post(api_url, data);
	}

    function gather_filters(page) {
		const filters_field = {};
		filters.forEach(filter => {
			filters_field[filter.fieldname] = page[filter.fieldname].get_value();
		});
		return filters_field;
	}

}