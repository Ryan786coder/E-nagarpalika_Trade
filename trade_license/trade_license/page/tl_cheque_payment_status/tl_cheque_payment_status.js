frappe.pages['tl-cheque-payment-status'].on_page_show = function(wrapper) {
	$(wrapper).empty();
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: 'Cheque Status',
		single_column: true
	});
		$(page.body).addClass("page-layout-main-section");
	
		page.start = 0;
		page.clear_actions();
		page.clear_menu();
		page.clear_custom_actions();
		// Header Section
		$(`<h4 class="form-section-heading">${__('Search Criteria')}</h4>`).appendTo(page.body);
	const filters = [
		{ fieldname: 'cheque_date', label: __('Cheque Date'), fieldtype: 'Date' },
		{ fieldname: 'owner', label: __('User ID'), fieldtype: 'Data'},
		{ fieldname: 'cheque_reference_number', label: __('Cheque Number'), fieldtype: 'Data' },
		{ fieldname: 'registration_no', label: __('Trade ID'), fieldtype: 'Data' }
	];
	const filter_group = $('<div class="row"></div>').appendTo(page.body);
	filters.forEach(filter => {
		const field_wrapper = $('<div class="col-md-3"></div>').appendTo(filter_group);
		const field = frappe.ui.form.make_control({
			df: filter,
			parent: field_wrapper,
			render_input: true
		});
		field.refresh();
		page[filter.fieldname] = field;
	});

	// Create Search Button
	$(`<div class="form-group row"><div class="col-sm-12 text-right">
		<button class="btn btn-primary search-btn btn-md px-5" id="search_btn">${__('Get Pending Cheques')}</button>
	</div></div>`).appendTo(page.body);
	$('#search_btn').on('click', function () {
		const filters = gather_filters(page);
		
		if (!validate_filters(filters)) {
			return;
		}
	});
	function validate_filters(filters) {
		frappe.call({
			method: "trade_license.trade_license.doctype.trade_cheque_status.trade_cheque_status.get_trade_cheque_collection_details",
			args: { ...filters },
			freeze: true,
			freeze_message: __('Searching...'),
			callback: function (r) {
				let data = r.message;
				if (data && data.length > 0) {
					frappe.new_doc('Trade Cheque Status', {
						'cheque_reference_date': filters.cheque_date || '',
						'user_id': filters.owner || '',
						'cheque_reference_number': filters.cheque_reference_number || '',
						'registration_number': filters.registration_no || ''
					});
				}
			}
		})
		
	}
}

function gather_filters(page) {
	return {
		cheque_date: page.cheque_date.get_value(),
		owner: page.owner.get_value(),
		cheque_reference_number: page.cheque_reference_number.get_value(),
		registration_no: page.registration_no.get_value()
	};
}