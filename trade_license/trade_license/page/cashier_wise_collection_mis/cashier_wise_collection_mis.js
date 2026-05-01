frappe.pages['cashier-wise-collection-mis'].on_page_show = function(wrapper) {
	$(wrapper).empty();
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __('Cashier Wise Collection Report'),
		single_column: true
	});
	$(page.body).addClass("page-layout-main-section");

	page.start = 0;
	page.clear_actions();
	page.clear_menu();
	page.clear_custom_actions();
	// Header Section
	$(`<h4 class="form-section-heading"><b>${__('Search Criteria')}</b></h4>`).appendTo(page.body);
	
	// Filter Section
	const filters = [
		{   fieldname: 'ulb', 
			label: __('ULB'), 
			fieldtype: 'Link', 
			options: "ULB",
			reqd: true,
		},
		{
			fieldname: "user_id", label: "User By",	fieldtype: "Link",	options: "User", placeholder: "User ID",
			reqd: false,
			get_query: function () {
				return {
					query: 'trade_license.controllers.queries.get_username_filter',
				};
			}
		},
		{   fieldname: 'ward', 
			label: __('Ward'), 
			fieldtype: 'Link', 
			options: "Ward" 
		},
		{ 	fieldname: 'zone',
			label: __('Zone'), 
			fieldtype: 'Link', 
			options: "Zone" 
		},
		{
			fieldname: "from_date",
			label: __("From Date"),
			fieldtype: "Date",
			reqd: true,
		},
		{
			fieldname: "to_date",
			label: __("To Date"),
			fieldtype: "Date",
			reqd: true,
		}
	];

	const filter_group = $('<div class="form-row" style="margin-bottom: 20px;"></div>').appendTo(page.body);

	filters.forEach((filter) => {
		const field_wrapper = $('<div class="form-group col"></div>').appendTo(filter_group);

		const field = frappe.ui.form.make_control({
			df: filter,
			parent: field_wrapper,
			render_input: true,
		});
		field.refresh();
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
		page["ulb"].set_value(r.message.for_value);
		}
		}
		});
	}

	const button_wrapper = $('<div class="form-group col-md-12" style="text-align: right;"></div>').appendTo(filter_group);
	const filterFields = {};

	$(`<button class="btn btn-primary search-btn btn-md px-5" id="search_btn">${__('Search')}</button>`)
		.appendTo(button_wrapper)
		.on('click', function () {
			const from_date = page.from_date.get_value();
			const ulb = page.ulb.get_value();
			const ward = page.ward.get_value();
			const zone = page.zone.get_value();
			const to_date = page.to_date.get_value();
			const user_id = page.user_id.get_value();
			const filters = getFilterValues(filterFields);

			if (!ulb) {
				frappe.msgprint(__('Please fill ULB the required fields'));
				return;
			}

			if (!from_date || !to_date) {
				frappe.msgprint(__('Please fill all the required fields'));
				return;
			}

			if (from_date > to_date) {
				frappe.msgprint(__('From Date cannot be greater than To Date'));
				return;
			}

			frappe.call({
				method: "trade_license.trade_license.page.cashier_wise_collection_mis.cashier_wise_collection_mis.trade_cashier_collection_details",
				args: {
					...filters,
					ulb: ulb,
					ward: ward,
					zone: zone,
					from_date: from_date,
					to_date: to_date,
					start:  (page.current_page - 1) * page.limit,
					limit: page.limit,
					user: user_id
				},
				freeze: true,
				freeze_message: __("Searching Result..."),
				callback: function (r) {
					if (r.message) {						
						display_total_table(r.message.results, r.message.total_by_mode, r.message.arrear_total_by_mode, r.message.is_katta);
						populate_transaction_tables(r.message.results, r.message.total_by_mode, r.message.arrear_total_by_mode);
					}
				}
			});
		});

	function getFilterValues(filters) {
		return Object.fromEntries(
			Object.entries(filters).map(([key, field]) => [key, field.get_value()]).filter(([, value]) => value)
		);
	}

	function display_total_table(data, total, arrear_total_by_mode, is_katta) {
		$(page.body).find('.total-amount-fields').remove();
		let kattaField = '';
        if (is_katta) {
            kattaField = `
				<div class="form-group col-md-3">
						<label>${__('Katta Collection')}</label>
						<input type="text" class="form-control" readonly value="${total['Katta']['total_paid'].toFixed(2) || 0}">
				</div>
            `;
        }

		// Safely get totals
		const cashTotal        = Number(total?.Cash?.total_paid || 0);
		const chequeTotal     = Number(total?.Cheque?.total_paid || 0);
		const posTotal        = Number(total?.POS?.total_paid || 0);
		const netBankingTotal = Number(total?.NetBanking?.total_paid || 0);
		const neftTotal       = Number(total?.NEFT?.total_paid || 0);
		const rtgsTotal       = Number(total?.RTGS?.total_paid || 0);
		const ddTotal         = Number(total?.DD?.total_paid || 0);

		// Calculate grand total
		const grandTotal =
			cashTotal +
			chequeTotal +
			posTotal +
			netBankingTotal +
			neftTotal +
			rtgsTotal +
			ddTotal;

		const totalFields = $(`
			<div class="total-amount-fields" style="margin-bottom: 30px;">
				<h4 style="color:#164897; margin-bottom: 20px;" class="form-section-heading">
					<u>${__('Total Collection')}</u>
				</h4>
				<div class="form-row">
					<div class="form-group col-md-2">
						<label>${__('Cash Total')}</label>
						<input type="text" class="form-control" readonly value="${cashTotal.toFixed(2)}">
					</div>
					<div class="form-group col-md-2">
						<label>${__('Cheque Total')}</label>
						<input type="text" class="form-control" readonly value="${chequeTotal.toFixed(2)}">
					</div>
					<div class="form-group col-md-2">
						<label>${__('POS Collection')}</label>
						<input type="text" class="form-control" readonly value="${posTotal.toFixed(2)}">
					</div>
					<div class="form-group col-md-2">
						<label>${__('NetBanking Collection')}</label>
						<input type="text" class="form-control" readonly value="${netBankingTotal.toFixed(2)}">
					</div>
					<div class="form-group col-md-2">
						<label>${__('NEFT Collection')}</label>
						<input type="text" class="form-control" readonly value="${neftTotal.toFixed(2)}">
					</div>
					<div class="form-group col-md-2">
						<label>${__('RTGS Collection')}</label>
						<input type="text" class="form-control" readonly value="${rtgsTotal.toFixed(2)}">
					</div>
					<div class="form-group col-md-2">
						<label>${__('Demand Draft Collection')}</label>
						<input type="text" class="form-control" readonly value="${ddTotal.toFixed(2)}">
					</div>
					<div class="form-group col-md-2">
						<label><strong>${__('Total Collection')}</strong></label>
						<input type="text" class="form-control font-weight-bold" readonly value="${grandTotal.toFixed(2)}">
					</div>
					${kattaField}
				</div>
			</div>
		`).appendTo(page.body);

	}

	function populate_transaction_tables(data, amount_total_by_mode, arrear_total_by_mode) {
		$(page.body).find('.transaction-table').remove();

		let totalTransactionSum = {
			Cash: 0,
			Cheque: 0,
			POS: 0,
			UPI: 0,
			NEFT: 0,
			RTGS: 0,
			DD: 0
		};
	
		function createTable(type, transactions) {
			const table_container = $(`<div class="transaction-table" style="margin-bottom: 50px;"></div>`).appendTo(page.body);
			const headerWrapper = $('<div class="transaction-header" style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;"></div>').appendTo(table_container);

			$(`<h4 style="color:#164897; margin-bottom: 20px;" class="form-section-heading">
				<u>${__(type)} ${__('Transactions')}</u>
			</h4>`).appendTo(headerWrapper);

			const downloadButtonsWrapper = $('<div></div>').appendTo(headerWrapper);

			const downloadExcelButton = $(`<button class="btn btn-sm btn-primary" style="margin-right: 10px;"><i class="fa fa-file-excel-o" aria-hidden="true"></i> ${__('Excel')}</button>`).appendTo(downloadButtonsWrapper);
			const downloadPdfButton = $(`<button class="btn btn-sm btn-primary"><i class="fa fa-file-pdf-o" aria-hidden="true"></i> ${__('PDF')}</button>`).appendTo(downloadButtonsWrapper);

			const tableDiv = $('<div class="datatable-container"></div>').appendTo(table_container);

			const columns = [
				{ id: 'name', name: __('Receipt'), width: 200, editable: false },
				{ id: 'registration_no', name: __('Registration No'), width: 150, editable: false },
				{ id: 'firm_owner', name: __('Name'), width: 150, editable: false },
				{ id: 'firm_name', name: __('Firm Name'), width: 200, editable: false },
				{ id: 'description', name: __('Description'), width: 250, editable: false },
				{ id: 'ward', name: __('Ward'), width: 140, editable: false },
				{ id: 'zone', name: __('Zone'), width: 140, editable: false },
				{ id: 'consumer_address', name: __('Address'), width: 250, editable: false },
				{ id: 'mobile', name: __('Mobile'), width: 150, editable: false },
				{ id: 'total_paid', name: __('Amount'), width: 150, editable: false },
				{ id: 'trade_type', name: __('Trade Type'), width: 150, editable: false },
				{ id: 'owner', name: __('Cashier ID'), width: 140, editable: false },
				{ id: 'owner_full_name', name: __('Cashier Full Name'), width: 140, editable: false },
				{ id: 'owner_email', name: __('Cashier Email'), width: 140, editable: false },
				{ id: 'remark', name: __('Remark'), width: 200, editable: false },
			];
		

			const upi_columns = [
				{ id: 'name', name: __('Receipt'), width: 200, editable: false },
				{ id: 'registration_no', name: __('Registration No'), width: 140, editable: false },
				{ id: 'firm_owner', name: __('Name'), width: 140, editable: false },
				{ id: 'firm_name', name: __('Firm Name'), width: 140, editable: false },
				{ id: 'description', name: __('Description'), width: 140, editable: false },
				{ id: 'ward', name: __('Ward'), width: 140, editable: false },
				{ id: 'zone', name: __('Zone'), width: 140, editable: false },
				{ id: 'consumer_address', name: __('Address'), width: 140, editable: false },
				{ id: 'mobile', name: __('Mobile'), width: 100, editable: false },
				{ id: 'total_paid', name: __('Amount'), width: 100, editable: false },
				{ id: 'transaction_date', name: __('UPI Date'), width: 140, editable: false },
				{ id: 'upi_transaction_no', name: __('UPI No'), width: 140, editable: false },
				{ id: 'upi_bank', name: __('UPI Bank Name'), width: 140, editable: false },
				{ id: 'trade_type', name: __('Trade Type'), width: 140, editable: false },
				{ id: 'owner', name: __('Cashier ID'), width: 140, editable: false },
				{ id: 'owner_full_name', name: __('Cashier Full Name'), width: 140, editable: false },
				{ id: 'owner_email', name: __('Cashier Email'), width: 140, editable: false },
				{ id: 'remark', name: __('Remark'), width: 200, editable: false },
			];
		

			const cheque_columns = [
				{ id: 'name', name: __('Receipt'), width: 200, editable: false },
				{ id: 'registration_no', name: __('Registration No'), width: 140, editable: false },
				{ id: 'firm_owner', name: __('Name'), width: 140, editable: false },
				{ id: 'firm_name', name: __('Firm Name'), width: 140, editable: false },
				{ id: 'description', name: __('Description'), width: 140, editable: false },
				{ id: 'ward', name: __('Ward'), width: 140, editable: false },
				{ id: 'zone', name: __('Zone'), width: 140, editable: false },
				{ id: 'consumer_address', name: __('Address'), width: 140, editable: false },
				{ id: 'mobile', name: __('Mobile'), width: 100, editable: false },
				{ id: 'total_paid', name: __('Amount'), width: 100, editable: false },
				{ id: 'cheque_no', name: __('Cheque Reference No'), width: 160, editable: false },
				{ id: 'posting_date', name: __('Transaction Date'), width: 140, editable: false },
				{ id: 'cheque_date', name: __('Cheque Date'), width: 140, editable: false },
				{ id: 'cheque_clearance_date', name: __('Cheque Clearance Date'), width: 140, editable: false },
				{ id: 'cheque_issued_bank', name: __('Bank Name'), width: 140, editable: false },
				{ id: 'trade_type', name: __('Trade Type'), width: 140, editable: false },
				{ id: 'owner', name: __('Cashier ID'), width: 140, editable: false },
				{ id: 'owner_full_name', name: __('Cashier Full Name'), width: 140, editable: false },
				{ id: 'owner_email', name: __('Cashier Email'), width: 140, editable: false },
				{ id: 'remark', name: __('Remark'), width: 200, editable: false },
			];
		


			const pos_columns = [
				{ id: 'name', name: __('Receipt'), width: 200, editable: false },
				{ id: 'registration_no', name: __('Registration No'), width: 140, editable: false },
				{ id: 'firm_owner', name: __('Name'), width: 140, editable: false },
				{ id: 'firm_name', name: __('Firm Name'), width: 140, editable: false },
				{ id: 'description', name: __('Description'), width: 140, editable: false },
				{ id: 'ward', name: __('Ward'), width: 140, editable: false },
				{ id: 'zone', name: __('Zone'), width: 140, editable: false },
				{ id: 'consumer_address', name: __('Address'), width: 140, editable: false },
				{ id: 'mobile', name: __('Mobile'), width: 100, editable: false },
				{ id: 'total_paid', name: __('Amount'), width: 100, editable: false },
				{ id: 'pos_reference_no', name: __('POS Ref. No'), width: 140, editable: false },
				{ id: 'last_4_digits_of_card', name: __('Card Last 4 Digit No'), width: 140, editable: false },
				{ id: 'pos_bank_name', name: __('Bank Name'), width: 140, editable: false },
				{ id: 'trade_type', name: __('Trade Type'), width: 150, editable: false },
				{ id: 'owner', name: __('Cashier ID'), width: 140, editable: false },
				{ id: 'owner_full_name', name: __('Cashier Full Name'), width: 140, editable: false },
				{ id: 'owner_email', name: __('Cashier Email'), width: 140, editable: false },
				{ id: 'remark', name: __('Remark'), width: 200, editable: false },
			];

			const neft_columns = [
				{ id: 'name', name: __('Receipt'), width: 200, editable: false },
				{ id: 'registration_no', name: __('Registration No'), width: 150, editable: false },
				{ id: 'firm_owner', name: __('Name'), width: 150, editable: false },
				{ id: 'firm_name', name: __('Firm Name'), width: 200, editable: false },
				{ id: 'description', name: __('Description'), width: 250, editable: false },
				{ id: 'ward', name: __('Ward'), width: 140, editable: false },
				{ id: 'zone', name: __('Zone'), width: 140, editable: false },
				{ id: 'consumer_address', name: __('Address'), width: 250, editable: false },
				{ id: 'mobile', name: __('Mobile'), width: 150, editable: false },
				{ id: 'total_paid', name: __('Amount'), width: 150, editable: false },
				{ id: 'neft_payment_details', name: __('Payment Date'), width: 150, editable: false },
				{ id: 'neft_ref_number', name: __('Reference Number'), width: 150, editable: false },
				{ id: 'neft_account_holder_name', name: __('Account Holder Name'), width: 150, editable: false },
				{ id: 'neft_bank_name', name: __('Bank Name'), width: 150, editable: false },
				{ id: 'trade_type', name: __('Trade Type'), width: 150, editable: false },
				{ id: 'owner', name: __('Cashier ID'), width: 140, editable: false },
				{ id: 'owner_full_name', name: __('Cashier Full Name'), width: 140, editable: false },
				{ id: 'owner_email', name: __('Cashier Email'), width: 140, editable: false },
				{ id: 'remark', name: __('Remark'), width: 200, editable: false },
			];

			const rtgs_columns = [
				{ id: 'name', name: __('Receipt'), width: 200, editable: false },
				{ id: 'registration_no', name: __('Registration No'), width: 150, editable: false },
				{ id: 'firm_owner', name: __('Name'), width: 150, editable: false },
				{ id: 'firm_name', name: __('Firm Name'), width: 200, editable: false },
				{ id: 'description', name: __('Description'), width: 250, editable: false },
				{ id: 'ward', name: __('Ward'), width: 140, editable: false },
				{ id: 'zone', name: __('Zone'), width: 140, editable: false },
				{ id: 'consumer_address', name: __('Address'), width: 250, editable: false },
				{ id: 'mobile', name: __('Mobile'), width: 150, editable: false },
				{ id: 'total_paid', name: __('Amount'), width: 150, editable: false },
				{ id: 'trade_type', name: __('Trade Type'), width: 150, editable: false },
				{ id: 'rtgs_payment_details', name: __('Payment Date'), width: 150, editable: false },
				{ id: 'rtgs_ref_number', name: __('Reference Number'), width: 150, editable: false },
				{ id: 'rtgs_account_holder_name', name: __('Account Holder Name'), width: 150, editable: false },
				{ id: 'rtgs_bank_name', name: __('Bank Name'), width: 150, editable: false },
				{ id: 'owner', name: __('Cashier ID'), width: 140, editable: false },
				{ id: 'owner_full_name', name: __('Cashier Full Name'), width: 140, editable: false },
				{ id: 'owner_email', name: __('Cashier Email'), width: 140, editable: false },
				{ id: 'remark', name: __('Remark'), width: 200, editable: false },
			];
		
			const dd_columns = [
				{ id: 'name', name: __('Receipt'), width: 200, editable: false },
				{ id: 'registration_no', name: __('Registration No'), width: 150, editable: false },
				{ id: 'firm_owner', name: __('Name'), width: 150, editable: false },
				{ id: 'firm_name', name: __('Firm Name'), width: 200, editable: false },
				{ id: 'description', name: __('Description'), width: 250, editable: false },
				{ id: 'ward', name: __('Ward'), width: 140, editable: false },
				{ id: 'zone', name: __('Zone'), width: 140, editable: false },
				{ id: 'consumer_address', name: __('Address'), width: 250, editable: false },
				{ id: 'mobile', name: __('Mobile'), width: 150, editable: false },
				{ id: 'total_paid', name: __('Amount'), width: 150, editable: false },
				{ id: 'dd_number', name: __('DD Number'), width: 150, editable: false },
				{ id: 'dd_date', name: __('DD Date'), width: 150, editable: false },
				{ id: 'dd_bank', name: __('DD Bank Name'), width: 150, editable: false },
				{ id: 'dd_branch', name: __('DD Branch Name'), width: 150, editable: false },
				{ id: 'dd_applicant_name', name: __('DD Applicant Name'), width: 150, editable: false },
				{ id: 'dd_payee_name', name: __('DD Payee Name'), width: 150, editable: false },
				{ id: 'trade_type', name: __('Trade Type'), width: 150, editable: false },
				{ id: 'owner', name: __('Cashier ID'), width: 140, editable: false },
				{ id: 'owner_full_name', name: __('Cashier Full Name'), width: 140, editable: false },
				{ id: 'owner_email', name: __('Cashier Email'), width: 140, editable: false },
				{ id: 'remark', name: __('Remark'), width: 200, editable: false },
			];
			
			
			const katta_columns = [
				{ id: 'name', name: __('Receipt'), width: 200, editable: false },
				{ id: 'registration_no', name: __('Registration No'), width: 140, editable: false },
				{ id: 'firm_owner', name: __('Name'), width: 140, editable: false },
				{ id: 'firm_name', name: __('Firm Name'), width: 140, editable: false },
				{ id: 'description', name: __('Description'), width: 140, editable: false },
				{ id: 'ward', name: __('Ward'), width: 140, editable: false },
				{ id: 'zone', name: __('Zone'), width: 140, editable: false },
				{ id: 'consumer_address', name: __('Address'), width: 140, editable: false },
				{ id: 'mobile', name: __('Mobile'), width: 100, editable: false },
				{ id: 'total_paid', name: __('Amount'), width: 100, editable: false },
				{ id: 'katta_receipt_date', name: __('Katta Receipt Date'), width: 140, editable: false },
				{ id: 'katta_receipt_no', name: __('Katta Receipt No'), width: 140, editable: false },
				{ id: 'katta_book_no', name: __('Katta Book No'), width: 140, editable: false },
				{ id: 'trade_type', name: __('Trade Type'), width: 140, editable: false },
				{ id: 'payment_mode', name: __('Payment Mode'), width: 140, editable: false },
				{ id: 'owner', name: __('Cashier ID'), width: 140, editable: false },
				{ id: 'owner_full_name', name: __('Cashier Full Name'), width: 140, editable: false },
				{ id: 'owner_email', name: __('Cashier Email'), width: 140, editable: false },
				{ id: 'remark', name: __('Remark'), width: 200, editable: false },
			];

			if (type === 'Katta') {
				katta_columns.splice(9, 0);
			}

			transactions = transactions.map(transaction => ({
				...transaction,
				owner_full_name: transaction.owner_full_name || transaction.owner || '',
				transaction_date: frappe.format(transaction.posting_date, { fieldtype: 'Date' }) || '',
				transaction_time: frappe.format(transaction.creation, { fieldtype: 'Time' }) || '',
				day_closure_date: frappe.format(transaction.day_closure_date, { fieldtype: 'Date' }) || ''
			}));

			let selectedColumns;
				if (type === 'Cash') {
					selectedColumns = columns;
				} else if (type === 'NetBanking') {
					selectedColumns = upi_columns;
				} else if (type === 'Cheque') {
					selectedColumns = cheque_columns;
				} else if (type === 'POS') {
					selectedColumns = pos_columns;
				} else if (type === 'NEFT') {
					selectedColumns = neft_columns;
				} else if (type === 'RTGS') {
					selectedColumns = rtgs_columns;
				} else if (type === 'DD') {
					selectedColumns = dd_columns;
				} else if (type === 'Katta') {
					selectedColumns = katta_columns;
				} else {
					selectedColumns = columns;
				}

			const dataTable = new frappe.DataTable(tableDiv[0], {
				columns : selectedColumns,
				// data : data?.transactions || [],
				data: transactions,
				layout: 'fixed',
				noDataMessage: __("No records found"),
				cellHeight: 40,
			});
			const currentTransactionSum = transactions.reduce((acc, transaction) => acc + (transaction.total_paid || 0), 0);
			totalTransactionSum[type] += currentTransactionSum;

			downloadExcelButton.on('click', function () {
				download_excel(transactions, type, amount_total_by_mode, arrear_total_by_mode);
			});

			downloadPdfButton.on('click', function () {
				const from_date = page.from_date.get_value();
				const to_date = page.to_date.get_value();
				const ulb = page.ulb.get_value();
				user_id = page.user_id.get_value();
	
				const nonZeroTransactions = transactions.filter(transaction => 
					(transaction.total_paid > 0)
				);
	
				if (nonZeroTransactions.length === 0) {
					alert("No transactions to display in the PDF report.");
					return;
				}
	
				generateReport(user_id, from_date, to_date, nonZeroTransactions, type, totalTransactionSum[type], ulb, amount_total_by_mode, arrear_total_by_mode);
			});
		}
		const cash_transactions = data.filter(transaction => transaction.payment_mode === 'Cash' && transaction.is_katta_payment !== 1);
		const cheque_transactions = data.filter(transaction => transaction.payment_mode === 'Cheque' && transaction.is_katta_payment !== 1);
		const pos_transactions = data.filter(transaction => transaction.payment_mode === 'POS' && transaction.is_katta_payment !== 1);
		const upi_transactions =data.filter(transaction => transaction.payment_mode === 'NetBanking' && transaction.is_katta_payment !== 1);
		const neft_transactions =data.filter(transaction => transaction.payment_mode === 'NEFT' && transaction.is_katta_payment !== 1);
		const rtgs_transactions =data.filter(transaction => transaction.payment_mode === 'RTGS' && transaction.is_katta_payment !== 1);
		const dd_transactions =data.filter(transaction => transaction.payment_mode === 'DD' && transaction.is_katta_payment !== 1);
		const katta_transactions =data.filter(transaction => transaction.is_katta_payment === 1);	
		
		if (cash_transactions.length > 0) createTable('Cash', cash_transactions);
		if (cheque_transactions.length > 0) createTable('Cheque', cheque_transactions);
		if (pos_transactions.length > 0) createTable('POS', pos_transactions);
		if (upi_transactions.length > 0) createTable('NetBanking', upi_transactions);
		if (neft_transactions.length > 0) createTable('NEFT', neft_transactions);
		if (rtgs_transactions.length > 0) createTable('RTGS', rtgs_transactions);
		if (dd_transactions.length > 0) createTable('DD', dd_transactions);
		if (katta_transactions.length > 0) createTable('Katta', katta_transactions);
	}
	
	
	function download_excel(results, type, amount_total_by_mode, arrear_total_by_mode) {
		
		const typeMapping = {
			'Cash': 'Cash',
			'Cheque': 'Cheque',
			'POS': 'POS',
			'NetBanking': 'NetBanking',
			'NEFT': 'NEFT',
			'RTGS': 'RTGS',
			'DD': 'DD',
			'Katta': 'Katta'
		};

		// Get the collection_type code for the selected type
		const collectionTypeCode = typeMapping[type];

		let workbook = `<?xml version="1.0" encoding="UTF-8"?>
		<Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet"
				  xmlns:o="urn:schemas-microsoft-com:office:office"
				  xmlns:x="urn:schemas-microsoft-com:office:excel"
				  xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet">
		  <Worksheet ss:Name="Transactions">
			<Table>
			  <Row>
				<Cell><Data ss:Type="String">Receipt</Data></Cell>
				<Cell><Data ss:Type="String">Registartion No</Data></Cell>
				<Cell><Data ss:Type="String">Consumer Name</Data></Cell>
				<Cell><Data ss:Type="String">Firm Name</Data></Cell>
				<Cell><Data ss:Type="String">Description</Data></Cell>
				<Cell><Data ss:Type="String">Ward</Data></Cell>
				<Cell><Data ss:Type="String">Zone</Data></Cell>
				<Cell><Data ss:Type="String">Mobile Number</Data></Cell>
				<Cell><Data ss:Type="String">Amount</Data></Cell>
				<Cell><Data ss:Type="String">Address</Data></Cell>
				<Cell><Data ss:Type="String">Trade type</Data></Cell>
				<Cell><Data ss:Type="String">Cashier ID</Data></Cell>
				<Cell><Data ss:Type="String">Cashier Name</Data></Cell>
				<Cell><Data ss:Type="String">Cashier Email</Data></Cell>
				<Cell><Data ss:Type="String">Remark</Data></Cell>`;
	
		if (typeMapping[type] === 'Katta') {
			workbook += `
				<Cell><Data ss:Type="String">Payment Mode</Data></Cell>
				<Cell><Data ss:Type="String">Katta Receipt Date</Data></Cell>
				<Cell><Data ss:Type="String">Katta Receipt No</Data></Cell>
				<Cell><Data ss:Type="String">Katta Book No</Data></Cell>`;
		}

		// if type is 'Cheque'
		if (typeMapping[type] === 'Cheque') {
			workbook += `
				<Cell><Data ss:Type="String">Cheque Reference No</Data></Cell>
				<Cell><Data ss:Type="String">Transaction Date</Data></Cell>
				<Cell><Data ss:Type="String">Cheque Reference Date</Data></Cell>
				<Cell><Data ss:Type="String">Cheque Clearance Date</Data></Cell>
				<Cell><Data ss:Type="String">Cheque Bank Name</Data></Cell>`;
		}
		if (typeMapping[type] === 'NEFT') {
			workbook += `
				<Cell><Data ss:Type="String">Payment Date</Data></Cell>
				<Cell><Data ss:Type="String">Reference Number</Data></Cell>
				<Cell><Data ss:Type="String">Account Holder Name</Data></Cell>
				<Cell><Data ss:Type="String">Bank Name</Data></Cell>`;
		}
		if (typeMapping[type] === 'RTGS') {
			workbook += `
				<Cell><Data ss:Type="String">Payment Date</Data></Cell>
				<Cell><Data ss:Type="String">Reference Number</Data></Cell>
				<Cell><Data ss:Type="String">Account Holder Name</Data></Cell>
				<Cell><Data ss:Type="String">Bank Name</Data></Cell>`;
		}
		if (typeMapping[type] === 'DD') {
			workbook += `
				<Cell><Data ss:Type="String">DD Number</Data></Cell>
				<Cell><Data ss:Type="String">DD Date</Data></Cell>
				<Cell><Data ss:Type="String">Issuing Bank Name</Data></Cell>
				<Cell><Data ss:Type="String">Issuing Branch Name</Data></Cell>
				<Cell><Data ss:Type="String">Drawer Name</Data></Cell>
				<Cell><Data ss:Type="String">Payee Name</Data></Cell>`;
				
		}
		if (typeMapping[type] === 'POS') {
			workbook += `
				<Cell><Data ss:Type="String">Bank Name</Data></Cell>
				<Cell><Data ss:Type="String">POS Ref. No</Data></Cell>
				<Cell><Data ss:Type="String">Card Last 4 Digit No</Data></Cell>`;
		}
		
		if (typeMapping[type] === 'NetBanking') {
			workbook += `
			<Cell><Data ss:Type="String">UPI Date</Data></Cell>
			<Cell><Data ss:Type="String">UPI No</Data></Cell>
			<Cell><Data ss:Type="String">UPI Bank Name</Data></Cell>`;
		}
		
		workbook += `
				
			  </Row>`;

		results.forEach(transaction => {
			if (type === 'Katta' && transaction.is_katta_payment === 1) {
                workbook += `
                <Row>
                  <Cell><Data ss:Type="String">${transaction.name || ''}</Data></Cell>
                  <Cell><Data ss:Type="String">${transaction.registration_no || ''}</Data></Cell>
                  <Cell><Data ss:Type="String">${transaction.firm_owner || ''}</Data></Cell>
                  <Cell><Data ss:Type="String">${transaction.firm_name || ''}</Data></Cell>
                  <Cell><Data ss:Type="String">${transaction.description || ''}</Data></Cell>
                  <Cell><Data ss:Type="String">${transaction.ward || ''}</Data></Cell>
                  <Cell><Data ss:Type="String">${transaction.zone || ''}</Data></Cell>
                  <Cell><Data ss:Type="Number">${transaction.mobile || ''}</Data></Cell>
                  <Cell><Data ss:Type="Number">${transaction.total_paid || ''}</Data></Cell>
                  <Cell><Data ss:Type="String">${transaction.consumer_address || ''}</Data></Cell>
                  <Cell><Data ss:Type="String">${transaction.trade_type || ''}</Data></Cell>
                  <Cell><Data ss:Type="String">${transaction.owner || ''}</Data></Cell>
				  <Cell><Data ss:Type="String">${transaction.owner_full_name || transaction.owner || ''}</Data></Cell>
				  <Cell><Data ss:Type="String">${transaction.owner_email || ''}</Data></Cell>
				  <Cell><Data ss:Type="String">${transaction.remark || ''}</Data></Cell>
                  <Cell><Data ss:Type="String">${transaction.payment_mode || ''}</Data></Cell>
                  <Cell><Data ss:Type="String">${transaction.katta_receipt_date || ''}</Data></Cell>
                  <Cell><Data ss:Type="String">${transaction.katta_receipt_no || ''}</Data></Cell>
                  <Cell><Data ss:Type="String">${transaction.katta_book_no || ''}</Data></Cell>
                </Row>`;
            } else if (transaction.payment_mode === collectionTypeCode) {
				
				workbook += `
				<Row>
				  <Cell><Data ss:Type="String">${transaction.name || ''}</Data></Cell>
				  <Cell><Data ss:Type="String">${transaction.registration_no || ''}</Data></Cell>
				  <Cell><Data ss:Type="String">${transaction.firm_owner || ''}</Data></Cell>
				  <Cell><Data ss:Type="String">${transaction.firm_name || ''}</Data></Cell>
				  <Cell><Data ss:Type="String">${transaction.description || ''}</Data></Cell>
				  <Cell><Data ss:Type="String">${transaction.ward || ''}</Data></Cell>
				  <Cell><Data ss:Type="String">${transaction.zone || ''}</Data></Cell>
				  <Cell><Data ss:Type="Number">${transaction.mobile || ''}</Data></Cell>
				  <Cell><Data ss:Type="Number">${transaction.total_paid || ''}</Data></Cell>
				  <Cell><Data ss:Type="String">${transaction.consumer_address || ''}</Data></Cell>
				  <Cell><Data ss:Type="String">${transaction.trade_type || ''}</Data></Cell>
				  <Cell><Data ss:Type="String">${transaction.owner || ''}</Data></Cell>
				  <Cell><Data ss:Type="String">${transaction.owner_full_name || transaction.owner || ''}</Data></Cell>
				  <Cell><Data ss:Type="String">${transaction.owner_email || ''}</Data></Cell>
				  <Cell><Data ss:Type="String">${transaction.remark || ''}</Data></Cell>`;
	
				// if type is 'Cheque'
				if (typeMapping[type] === 'Cheque') {
					workbook += `
					<Cell><Data ss:Type="String">${transaction.cheque_reference_number || ''}</Data></Cell>
					<Cell><Data ss:Type="String">${transaction.posting_date ? frappe.format(transaction.posting_date, { fieldtype: 'Date' }) : ''}</Data></Cell>
					<Cell><Data ss:Type="String">${transaction.cheque_date ? frappe.format(transaction.cheque_date, { fieldtype: 'Date' }) : ''}</Data></Cell>
					<Cell><Data ss:Type="String">${transaction.cheque_clearance_date ? frappe.format(transaction.cheque_clearance_date, { fieldtype: 'Date' }) : ''}</Data></Cell>
					<Cell><Data ss:Type="String">${transaction.cheque_issued_bank || ''}</Data></Cell>`;
				}
				if (typeMapping[type] === 'NEFT') {
					workbook += `
					<Cell><Data ss:Type="String">${transaction.neft_payment_details ? frappe.format(transaction.neft_payment_details, { fieldtype: 'Date' }) : ''}</Data></Cell>
					<Cell><Data ss:Type="String">${transaction.neft_ref_number || ''}</Data></Cell>
					<Cell><Data ss:Type="String">${transaction.neft_account_holder_name || ''}</Data></Cell>
					<Cell><Data ss:Type="String">${transaction.neft_bank_name || ''}</Data></Cell>`;
				}
				if (typeMapping[type] === 'RTGS') {
					workbook += `
					<Cell><Data ss:Type="String">${transaction.rtgs_payment_details ? frappe.format(transaction.rtgs_payment_details, { fieldtype: 'Date' }) : ''}</Data></Cell>
					<Cell><Data ss:Type="String">${transaction.rtgs_ref_number || ''}</Data></Cell>
					<Cell><Data ss:Type="String">${transaction.rtgs_account_holder_name || ''}</Data></Cell>
					<Cell><Data ss:Type="String">${transaction.rtgs_bank_name || ''}</Data></Cell>`;
				}
				if (typeMapping[type] === 'DD') {
					workbook += `
					<Cell><Data ss:Type="String">${transaction.dd_number || ''}</Data></Cell>
					<Cell><Data ss:Type="String">${transaction.dd_date ? frappe.format(transaction.dd_date, { fieldtype: 'Date' }) : ''}</Data></Cell>
					<Cell><Data ss:Type="String">${transaction.dd_bank || ''}</Data></Cell>
					<Cell><Data ss:Type="String">${transaction.dd_branch || ''}</Data></Cell>
					<Cell><Data ss:Type="String">${transaction.dd_applicant_name || ''}</Data></Cell>
					<Cell><Data ss:Type="String">${transaction.dd_payee_name || ''}</Data></Cell>`;
				}
				if (typeMapping[type] === 'POS') {
					workbook += `
					<Cell><Data ss:Type="String">${transaction.pos_bank_name || ''}</Data></Cell>
					<Cell><Data ss:Type="String">${transaction.pos_reference_no || ''}</Data></Cell>
					<Cell><Data ss:Type="String">${transaction.last_4_digits_of_card || ''}</Data></Cell>`;
				}
				
				if (typeMapping[type] === 'NetBanking') {
					workbook += `
					<Cell><Data ss:Type="String">${transaction.transaction_date || ''}</Data></Cell>
					<Cell><Data ss:Type="String">${transaction.upi_bank || ''}</Data></Cell>
					<Cell><Data ss:Type="String">${transaction.upi_transaction_no || ''}</Data></Cell>`;
				}
				workbook += `
				</Row>`;
			}
			
		});
		
		if (typeMapping[type] === 'Cash') {
			workbook += `
		<Row><Cell><Data ss:Type="String"></Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Current Summary</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Fees</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['Cash']['item_fees'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">GST Service Tax</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['Cash']['service_charge'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Penalty</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['Cash']['penalty'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Form Fees</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['Cash']['form_fees'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear Summary</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear Fees</Data></Cell><Cell><Data ss:Type="Number">${arrear_total_by_mode['Cash']['item_fees'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear GST Service Tax</Data></Cell><Cell><Data ss:Type="Number">${arrear_total_by_mode['Cash']['service_charge'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear Penalty</Data></Cell><Cell><Data ss:Type="Number">${arrear_total_by_mode['Cash']['penalty'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear Form Fees</Data></Cell><Cell><Data ss:Type="Number">${arrear_total_by_mode['Cash']['form_fees'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Total</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['Cash']['total_paid'] || 0}</Data></Cell></Row>`;

		}
		if (typeMapping[type] === 'Cheque') {
			workbook += `
		<Row><Cell><Data ss:Type="String"></Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Current Summary</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Fees</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['Cheque']['item_fees'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">GST Service Tax</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['Cheque']['service_charge'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Penalty</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['Cheque']['penalty'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Form Fees</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['Cheque']['form_fees'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear Summary</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear Fees</Data></Cell><Cell><Data ss:Type="Number">${arrear_total_by_mode['Cash']['item_fees'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear GST Service Tax</Data></Cell><Cell><Data ss:Type="Number">${arrear_total_by_mode['Cash']['service_charge'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear Penalty</Data></Cell><Cell><Data ss:Type="Number">${arrear_total_by_mode['Cash']['penalty'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear Form Fees</Data></Cell><Cell><Data ss:Type="Number">${arrear_total_by_mode['Cash']['form_fees'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Total</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['Cheque']['total_paid'] || 0}</Data></Cell></Row>;
				`
		}
		if (typeMapping[type] === 'POS') {
			workbook += `
		<Row><Cell><Data ss:Type="String"></Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Current Summary</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Fees</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['POS']['item_fees'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">GST Service Tax</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['POS']['service_charge'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Penalty</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['POS']['penalty'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Form Fees</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['POS']['form_fees'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear Summary</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear Fees</Data></Cell><Cell><Data ss:Type="Number">${arrear_total_by_mode['POS']['item_fees'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear GST Service Tax</Data></Cell><Cell><Data ss:Type="Number">${arrear_total_by_mode['POS']['service_charge'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear Penalty</Data></Cell><Cell><Data ss:Type="Number">${arrear_total_by_mode['POS']['penalty'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear Form Fees</Data></Cell><Cell><Data ss:Type="Number">${arrear_total_by_mode['POS']['form_fees'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Total</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['POS']['total_paid'] || 0}</Data></Cell></Row>;
		`
		}
		
		if (typeMapping[type] === 'NetBanking') {
			workbook += `
		<Row><Cell><Data ss:Type="String"></Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Current Summary</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Fees</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['NetBanking']['item_fees'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">GST Service Tax</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['NetBanking']['service_charge'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Penalty</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['NetBanking']['penalty'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Form Fees</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['NetBanking']['form_fees'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear Summary</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear Fees</Data></Cell><Cell><Data ss:Type="Number">${arrear_total_by_mode['NetBanking']['item_fees'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear GST Service Tax</Data></Cell><Cell><Data ss:Type="Number">${arrear_total_by_mode['NetBanking']['service_charge'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear Penalty</Data></Cell><Cell><Data ss:Type="Number">${arrear_total_by_mode['NetBanking']['penalty'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear Form Fees</Data></Cell><Cell><Data ss:Type="Number">${arrear_total_by_mode['NetBanking']['form_fees'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Total</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['NetBanking']['total_paid'] || 0}</Data></Cell></Row>;
				`
		}

		if (typeMapping[type] === 'NEFT') {
			workbook += `
		<Row><Cell><Data ss:Type="String"></Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Current Summary</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Fees</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['NEFT']['item_fees'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">GST Service Tax</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['NEFT']['service_charge'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Penalty</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['NEFT']['penalty'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Form Fees</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['NEFT']['form_fees'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear Summary</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear Fees</Data></Cell><Cell><Data ss:Type="Number">${arrear_total_by_mode['NEFT']['item_fees'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear GST Service Tax</Data></Cell><Cell><Data ss:Type="Number">${arrear_total_by_mode['NEFT']['service_charge'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear Penalty</Data></Cell><Cell><Data ss:Type="Number">${arrear_total_by_mode['NEFT']['penalty'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear Form Fees</Data></Cell><Cell><Data ss:Type="Number">${arrear_total_by_mode['NEFT']['form_fees'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Total</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['NEFT']['total_paid'] || 0}</Data></Cell></Row>`;

		}

		if (typeMapping[type] === 'RTGS') {
			workbook += `
		<Row><Cell><Data ss:Type="String"></Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Current Summary</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Fees</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['RTGS']['item_fees'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">GST Service Tax</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['RTGS']['service_charge'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Penalty</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['RTGS']['penalty'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Form Fees</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['RTGS']['form_fees'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear Summary</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear Fees</Data></Cell><Cell><Data ss:Type="Number">${arrear_total_by_mode['RTGS']['item_fees'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear GST Service Tax</Data></Cell><Cell><Data ss:Type="Number">${arrear_total_by_mode['RTGS']['service_charge'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear Penalty</Data></Cell><Cell><Data ss:Type="Number">${arrear_total_by_mode['RTGS']['penalty'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear Form Fees</Data></Cell><Cell><Data ss:Type="Number">${arrear_total_by_mode['RTGS']['form_fees'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Total</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['RTGS']['total_paid'] || 0}</Data></Cell></Row>`;

		}


		if (typeMapping[type] === 'DD') {
			workbook += `
		<Row><Cell><Data ss:Type="String"></Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Current Summary</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Fees</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['DD']['item_fees'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">GST Service Tax</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['DD']['service_charge'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Penalty</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['DD']['penalty'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Form Fees</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['DD']['form_fees'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear Summary</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear Fees</Data></Cell><Cell><Data ss:Type="Number">${arrear_total_by_mode['DD']['item_fees'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear GST Service Tax</Data></Cell><Cell><Data ss:Type="Number">${arrear_total_by_mode['DD']['service_charge'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear Penalty</Data></Cell><Cell><Data ss:Type="Number">${arrear_total_by_mode['DD']['penalty'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Arrear Form Fees</Data></Cell><Cell><Data ss:Type="Number">${arrear_total_by_mode['DD']['form_fees'] || 0}</Data></Cell></Row>
		<Row><Cell><Data ss:Type="String">Total</Data></Cell><Cell><Data ss:Type="Number">${amount_total_by_mode['DD']['total_paid'] || 0}</Data></Cell></Row>`;

		}

		workbook += 
			`</Table>
		  </Worksheet>
		</Workbook>`;

		const blob = new Blob([workbook], { type: 'application/vnd.ms-excel' });
		const link = document.createElement('a');
		link.href = URL.createObjectURL(blob);
		link.download = type + '_cashier_wise_Collection_Report.xls';
		document.body.appendChild(link);
		link.click();
		document.body.removeChild(link);
	}

	function generateReport(user_id, from_date, to_date, transactions, type, total_sum, ulb, amount_total_by_mode, arrear_total_by_mode) {
		frappe.dom.freeze(__("Generating PDF, please wait..."));

		const url =  frappe.urllib.get_full_url("/api/method/trade_license.trade_license.page.cashier_wise_collection_mis.cashier_wise_collection_mis.download_pdf_files_cashier");
		fetch(url, {
			method: 'POST',
			headers: {
				'Content-Type': 'application/json',
				'X-Frappe-CSRF-Token': frappe.csrf_token
			},
			body: JSON.stringify({
				user_id: user_id,
				from_date: from_date,
				to_date: to_date,
				transactions: transactions,
				total_sum:total_sum,
				type: type,
				ulb: ulb,
				amount_total_by_mode: amount_total_by_mode,
				arrear_total_by_mode: arrear_total_by_mode
				
			})
		})
			.then(response => response.blob())
			.then(blob => {
				const file_name = `${type}_Collection_Report.pdf`;
				const link = document.createElement('a');
				link.href = window.URL.createObjectURL(blob);
				link.download = file_name;
				link.click();
			})
			.catch(error => {
				console.error("Error generating PDF:", error);
			})
			.finally(() => {
				// Remove the freeze message
				frappe.dom.unfreeze();
			});
	}

}