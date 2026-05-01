frappe.pages['trade-action-item'].on_page_show = function (wrapper) {
    $(wrapper).empty();
    const page = frappe.ui.make_app_page({
        parent: wrapper,
        title: __('Action Item'),
        single_column: true
    });
    $(page.body).addClass("page-layout-main-section");

    // ====== Inline state ======
    page.current_page = 1;
    page.page_size = 10;
    page.total_results = 0;

    const filters = [
        { fieldname: 'ulb_city_code', label: __('ULB'), fieldtype: 'Link', options: "ULB" },
        { fieldname: "application_number", label: __("Application Number"), fieldtype: "Data" },
        { fieldname: "old_registration_number", label: __("Old Registration Number"), fieldtype: "Data" },
        { fieldname: "applicant_name", label: __("Applicant Name"), fieldtype: "Data" },
        {
            fieldname: "workflow_state",
            label: "Applicant Status",
            fieldtype: "Select",
            options: [
                "Pending",
                "Approved by Clerk",
                "Rejected by Clerk",
                "Approved by HOD",
                "Rejected by HOD",
                "Inspection Done",
                "Resubmitted",
                "Returned"
            ],
            placeholder: "Select"
        },
        { fieldname: "firm_name", label: "Firm Name", fieldtype: "Data" },
        {
            fieldname: 'ward', label: __('Ward'), fieldtype: 'Link', options: 'Ward', get_query: function () {
                return {
                    query: "property_tax.controllers.queries.get_ward_filter",
                    filters: { "ulb_city_code": page.ulb_city_code?.get_value() }
                };
            }
        },
        {
            fieldname: 'zone', label: __('Zone'), fieldtype: 'Link', options: 'Zone', get_query: function () {
                return {
                    query: "property_tax.controllers.queries.get_zone_filter",
                    filters: { "ulb_city_code": page.ulb_city_code?.get_value() }
                };
            }
        },
        { fieldname: "mobile", label: __("Mobile Number"), fieldtype: "Data" }
    ];

    const method = "trade_license.trade_license.page.trade_action_item.trade_action_item.trade_applicant_details";
    const table_title = "Action Item";
    const columns = [
        {
            id: 'trade_id',
            name: __('Application Number'),
            width: 250,
            editable: false,
            format: (value) => `<a href="#" class="trade-id-link" data-id="${value}">${value}</a>`
        },
        { id: 'applicant_name', name: __('Applicant Name'), width: 200, editable: false },
        { id: 'firm_name', name: __('Firm Name'), width: 300, editable: false },
        { id: 'ward', name: __('Ward'), width: 100, editable: false },
        { id: 'zone', name: __('Zone'), width: 100, editable: false },
        { id: 'mobile', name: __('Mobile Number'), width: 150, editable: false },
        { id: 'workflow_state', name: __('Current Status'), width: 200, editable: false }
    ];

    // Build Filters UI
    page.clear_actions();
    page.clear_menu();
    page.clear_custom_actions();
    $(`<h4 class="form-section-heading"><b>${__('Search Criteria')}</b></h4>`).appendTo(page.body);
    $(page.body).css({
        "background-color": "white",
        "padding": "20px",
        "border-radius": "10px"
    });
    const filter_group = $('<div class="row filter_group" style="margin-bottom: 20px;"></div>').appendTo(page.body);
    filters.forEach((filter) => {
        const field_wrapper = $('<div class="col-md-2" style="padding-right: 15px;"></div>').appendTo(filter_group);
        const field = frappe.ui.form.make_control({
            df: filter,
            parent: field_wrapper,
            render_input: true,
        });
        field.refresh();
        page[filter.fieldname] = field;
    });

    // Auto-fill ULB for non-Admin
    if (frappe.session.user !== "Administrator") {
        frappe.call({
            method: 'frappe.client.get_value',
            args: {
                'doctype': 'User Permission',
                'filters': { 'user': frappe.session.user, 'allow': "ULB" },
                'fieldname': ['for_value']
            },
            callback: function (r) {
                if (!r.exc) {
                    page["ulb_city_code"].set_value(r.message.for_value);
                }
            }
        });
    }

    // Buttons: Search / Clear / Export
    const button_group = $(`
		<div class="form-group row">
			<div class="col-sm-12 text-right" style="height:30px">
				<button class="btn btn-outline-danger border border-danger clear-btn btn-md px-5 mr-2 py-2 font-size: 12px;" id="clear_btn">Clear</button>
				<button class="btn btn-primary search-btn btn-md px-5 py-2 font-size: 12px;" id="search_btn">Search</button>
			</div>
		</div>
	`).appendTo(page.body);

    // 🔹 add placeholder for download buttons (hidden at first)
    const download_group = $(`
        <div id="download_buttons_group" class="text-right my-3" style="display:none;">
            <button class="btn btn-sm btn-primary" id="excel_btn"><i class="fa fa-file-excel-o" aria-hidden="true"></i> Excel</button>
            <button class="btn btn-sm btn-primary" id="pdf_btn"><i class="fa fa-file-pdf-o" aria-hidden="true"></i> PDF</button>
        </div>
    `).appendTo(page.body);

    $('#clear_btn').on('click', function () {
        page.body.find('.result-container').remove();
        filters.forEach(filter => {
            page[filter.fieldname].set_value('');
        });
        $('.total-section').remove();
    });

    function get_filter_values() {
        const filter_values = {};
        let missing_fields = [];
        filters.forEach((filter) => {
            const value = page[filter.fieldname]?.get_value();
            if (value) {
                filter_values[filter.fieldname] = value;
            } else if (filter.reqd) {
                missing_fields.push(filter.label || filter.fieldname);
            }
        });
        filter_values['page'] = page.current_page;
        filter_values['page_size'] = page.page_size;
        if (missing_fields.length > 0) {
            frappe.msgprint({
                title: __('Missing Required Fields'),
                indicator: 'red',
                message: __(`Please fill the following required fields: <ul>${missing_fields.map(f => `<li>${f}</li>`).join('')}</ul>`),
            });
            return null;
        }
        return filter_values;
    }

    function fetch_data(filters_data) {
        return new Promise((resolve, reject) => {
            frappe.call({
                method: method,
                args: { filters: filters_data },
                freeze: true,
                freeze_message: "Searching ...",
                async: true,
                callback: function (r) {
                    if (r.message) {
                        page.total_results = r.message.total_results;
                        resolve(r.message.results);
                    } else {
                        resolve([]);
                    }
                },
                error: function (err) {
                    reject(err);
                }
            });
        });
    }

    function render_table() {
        $(page.body).find('.transaction-table').remove();
        let html = `<div class="transaction-table" style="margin-bottom: 50px;">
            <div class="total-collection">
            <h2 class="collection-header">${__(table_title)}</h2>  
            <div class="total-section"> </div>
            </div>
            </div>`;
        return $(html).appendTo(page.body);
    }

    function set_datatable(table, data) {
        new frappe.DataTable(table[0], {
            columns: columns,
            data: data,
            serialNoColumn: true,
            pagination: true,
            pageLength: 20,
            checkboxColumn: true,
            noDataMessage: __('No Data Found')
        });
        $(table).find('.dt-header .dt-cell__content').css({ 'font-weight': 'bold', 'text-align': 'center' });
    }

    function update_pagination(table) {
        const pagination_controls = $(`
            <div class="form-group row text-center result-container-pcd">
                <div class="col-sm-12">
                    <button id="prev_btn_report" class="btn btn-secondary" ${page.current_page === 1 ? 'disabled' : ''}>${__('Previous')}</button>
                    <span id="page_info_report" style="margin: 0 10px;">Page ${page.current_page}</span>
                    <button id="next_btn_report" class="btn btn-secondary" ${page.current_page * page.page_size >= page.total_results ? 'disabled' : ''}>${__('Next')}</button>
                </div>
            </div>
        `).appendTo(table);

        $('#prev_btn_report').on('click', function () {
            if (page.current_page > 1) {
                page.current_page--;
                run_search();
            }
        });

        $('#next_btn_report').on('click', function () {
            if (page.current_page * page.page_size < page.total_results) {
                page.current_page++;
                run_search();
            }
        });
    }

    function run_search() {
        const filters_data = get_filter_values();
        if (!filters_data) return;

        fetch_data(filters_data).then((data) => {
            const table_wrapper = render_table();
            const table = $('.total-section');
            set_datatable(table, data);
            update_pagination(table);
            if (data && data.length) {
                $('#download_buttons_group').show();
            } else {
                $('#download_buttons_group').hide();
            }

              $('#excel_btn').off('click').on('click', async function () {
                const filters_data = get_filter_values();
                if (!filters_data) return;

                const allData = await frappe.call({
                    method: "trade_license.trade_license.page.trade_action_item.trade_action_item.export_trade_action_item",
                    args: {
                        filters: filters_data
                    }
                }).then(r => r.message || []);

                download_excel(allData);
            });

                
                $('#pdf_btn').off('click').on('click', async function () {
                    const filters_data = get_filter_values();
                    if (!filters_data) return;

                    const allData = await frappe.call({
                        method: "trade_license.trade_license.page.trade_action_item.trade_action_item.export_trade_action_item",
                        args: {
                            filters: filters_data
                        }
                    }).then(r => r.message || []);
                    
                    generateReport(allData);

                    
                });

            
            $(table).off('click').on('click', '.dt-row .trade-id-link', function () {
                const trade_id = $(this).data('id');
                if (trade_id) {
                    open_details(trade_id);
                } else {
                    frappe.msgprint(__('Trade ID is missing or invalid.'));
                }
            });
        });
    }

    // Search button click
    $('#search_btn').on('click', function () {
        page.current_page = 1;
        run_search();
    });


   function download_excel(results) {

    let workbook = `<?xml version="1.0" encoding="UTF-8"?>
    <Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet"
              xmlns:o="urn:schemas-microsoft-com:office:office"
              xmlns:x="urn:schemas-microsoft-com:office:excel"
              xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet">
      <Worksheet ss:Name="Applications">
        <Table>
          <Row>
            <Cell><Data ss:Type="String">Application Number</Data></Cell>
            <Cell><Data ss:Type="String">Applicant Name</Data></Cell>
            <Cell><Data ss:Type="String">Firm Name</Data></Cell>
            <Cell><Data ss:Type="String">Ward</Data></Cell>
            <Cell><Data ss:Type="String">Zone</Data></Cell>
            <Cell><Data ss:Type="String">Mobile Number</Data></Cell>
            <Cell><Data ss:Type="String">Current Status</Data></Cell>
          </Row>`;

    results.results.forEach(transaction => {
        workbook += `
          <Row>
            <Cell><Data ss:Type="String">${transaction.trade_id || ''}</Data></Cell>
            <Cell><Data ss:Type="String">${transaction.applicant_name || ''}</Data></Cell>
            <Cell><Data ss:Type="String">${transaction.firm_name || ''}</Data></Cell>
            <Cell><Data ss:Type="String">${transaction.ward || ''}</Data></Cell>
            <Cell><Data ss:Type="String">${transaction.zone || ''}</Data></Cell>
            <Cell><Data ss:Type="String">${transaction.mobile || ''}</Data></Cell>
            <Cell><Data ss:Type="String">${transaction.workflow_state || ''}</Data></Cell>
          </Row>`;
    });

    workbook += `
        </Table>
      </Worksheet>
    </Workbook>`;

    const blob = new Blob([workbook], { type: 'application/vnd.ms-excel' });
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = 'Action_Status_Report.xls';
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    }


    function generateReport(data) {
		frappe.dom.freeze(__("Generating PDF, please wait..."));

		const url =  frappe.urllib.get_full_url("/api/method/trade_license.trade_license.page.trade_action_item.trade_action_item.download_pdf");
		fetch(url, {
			method: 'POST',
			headers: {
				'Content-Type': 'application/json',
				'X-Frappe-CSRF-Token': frappe.csrf_token
			},
			body: JSON.stringify({
				data: data
				
			})
		})
			.then(response => response.blob())
			.then(blob => {
				const file_name = `Action_Status_Report.pdf`;
				const link = document.createElement('a');
				link.href = window.URL.createObjectURL(blob);
				link.download = file_name;
				link.click();
			})
			.catch(error => {
				console.error("Error generating PDF:", error);
			})
			.finally(() => {
				frappe.dom.unfreeze();
			});
	}



    // inline open_details
    function open_details(trade_id) {
        frappe.db.get_doc('Trade License Application', trade_id)
            .then(doc => {
                let frm = { "doc": doc };
                open_application_details_model(frm);
            });
    }

    async function open_application_details_model(frm) {
        if (frm.doc.__islocal) {
            return;
        }
        let certificate_status = "";
        let certificate_date = "";

        await frappe.call({
            method: 'trade_license.trade_license.page.trade_action_item.trade_action_item.trade_certificate_status',
            args: {
                is_paid: frm.doc.paid,
                trade_id: frm.doc.name
            },
            callback: function (r) {
                if (r.message) {
                    certificate_status = r.message[0];
                    certificate_date = r.message[1];
                }
            }
        });

        let dialog = new frappe.ui.Dialog({
            title: __('Action Item Details'),
            fields: [
                { fieldtype: 'HTML', fieldname: 'html_field' }
            ],
            secondary_action_label: __("Close"),
            secondary_action: function () {
                dialog.hide();
                frappe.set_route(`/app/trade-license`);    
            }
        });
      
        dialog.$wrapper.find('.modal-dialog').css({ "max-width": "75%", "height": "50vh" });

        const header = getWorkflowHeader(frm.doc.workflow_state);
        const actions = await get_workflow_actions(frm);
        let application_status = frm.doc.application_status || [];

        application_status.forEach(item => {
            if (item.feedback_attachment) {
                try {
                    item.feedback_attachment = JSON.parse(item.feedback_attachment);
                } catch (e) {
                    console.error("Failed to parse JSON:", e);
                }
            }
        });

        let relation_type = "";
        let relation_result = await frappe.db.get_value("Relation", { relation_code: frm.doc.applicant_relationship }, "relation_name");
        if (relation_result && relation_result.message) {
            relation_type = relation_result.message.relation_name;
        }
        let formatted = frappe.datetime.str_to_user(frm.doc.creation).slice(0, 16);

        dialog.fields_dict.html_field.$wrapper.html(
            frappe.render_template("action_items", {
                data: {
                    ...frm.doc,
                    relation_type: relation_type,
                    formatted_application_date: formatted,
                    formatted_paid_date: frm.doc.paid_date,
                    certificate_status: certificate_status,
                    certificate_date: certificate_date,
                    trade_firm_type: frm.doc.trade_firm_type
                },
                workflow_header: header,
                actions: actions
            })
        );
        dialog.show();
        dialog.$wrapper.on('click', '.close-btn', function () { dialog.hide(); });

        dialog.$wrapper.find('.btn-group-custom .btn').on('click', function () {
            const $buttons = dialog.$wrapper.find('.btn-group-custom .btn');
            const $tabs = dialog.$wrapper.find('.tab-content-dialog');
            const targetId = $(this).data('target');
            $buttons.removeClass('active_tab');
            $tabs.removeClass('active_tab');
            $(this).addClass('active_tab');
            dialog.$wrapper.find(`#${targetId}`).addClass('active_tab');
        });
    }

    function getWorkflowHeader(state) {
        const workflowMap = {
            "Pending": "Document Verification (Pending)",
            "Returned": "Document Verification (Returned)",
            "Resubmitted": "Document Verification (Resubmitted)",
            "Rejected by Clerk": "Rejected by Clerk",
            "Approved by Clerk": "Document Verification (Approved by Clerk)",
            "Inspection Done": "Document Verification (Inspection Done)",
            "Approved by HOD": "Document Verification (Approved by HOD)",
            "Rejected by HOD": "Document Verification (Rejected by HOD)"
        };
        return workflowMap[state];
    }

    function get_workflow_actions(frm) {
        return new Promise((resolve, reject) => {
            frappe.call({
                method: "trade_license.utils.workflow.get_action",
                args: {
                    "doctype": "Trade License Application",
                    "docname": frm.doc.name
                },
                callback: function (r) {
                    if (r && r.message) {
                        resolve(r.message);
                    } else {
                        reject("No message in response");
                    }
                },
                error: function (err) {
                    reject(err);
                }
            });
        });
    }
};
