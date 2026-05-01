frappe.pages['trade-neft-rtgs-dd-a'].on_page_show = function(wrapper) {
	$(wrapper).empty();
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: 'NEFT/RTGS/DD Payment Status',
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
		{ fieldname: 'category', label: __('Mode of Payment'), fieldtype: 'Select', options: ['NEFT','RTGS','DD'], reqd: true},
		{ fieldname: 'payment_date', label: __('Payment Date'), fieldtype: 'Date' },
		{ fieldname: 'owner', label: __('User ID'), fieldtype: 'Data'},
		{ fieldname: 'payment_reference_number', label: __('Reference Number'), fieldtype: 'Data' },
		{ fieldname: 'trade_id', label: __('Trade ID'), fieldtype: 'Data' }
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
		<button class="btn btn-primary search-btn btn-md px-5" id="search_btn">${__('Get Pending Payments')}</button>
	</div></div>`).appendTo(page.body);
	$('#search_btn').on('click', function () {
		const category = page.category.get_value();
		if (!category) {
			frappe.msgprint({
				title: __('Warning'),
				indicator: 'orange',
				message: __('Please select Mode of Payment first.')
			});
			return;
		}
		if(page.category.get_value()=="NEFT") {	
			const neft_filters = gather_neft_filters(page);
			if (!neft_search_data(neft_filters)) {
				return;
			}		
		}else if(page.category.get_value()=="RTGS") {
			const rtgs_filters = gather_rtgs_filters(page);
			if (!rtgs_search_data(rtgs_filters)) {
				return;
			}	
		}else{
			const dd_filters = gather_dd_filters(page);
			if (!dd_search_data(dd_filters)) {
				return;
			}	
		}
	});

	function neft_search_data(filters) {
		frappe.call({
			method: "trade_license.trade_license.doctype.trade_neft_status.trade_neft_status.get_trade_neft_collection_details",
			args: { ...filters },
			freeze: true,
			freeze_message: __('Searching...'),
			callback: function (r) {
				let data = r.message;
				if (data && data.length > 0) {
					frappe.new_doc('Trade NEFT Status', {
						'payment_mode': filters.category  ||'',
						'payment_date': filters.neft_payment_details || '',
						'user_id': filters.owner || '',
						'reference_number': filters.neft_ref_number || '',
						'trade_registration_id': filters.registration_no || ''
					});
				}
			}
		})
		
	}

	function rtgs_search_data(filters) {
		frappe.call({
			method: "trade_license.trade_license.doctype.trade_neft_status.trade_neft_status.get_trade_rtgs_collection_details",
			args: { ...filters },
			freeze: true,
			freeze_message: __('Searching...'),
			callback: function (r) {
				let data = r.message;
				if (data && data.length > 0) {
					frappe.new_doc('Trade NEFT Status', {
						'payment_mode': filters.category  ||'',
						'payment_date': filters.rtgs_payment_details || '',
						'user_id': filters.owner || '',
						'reference_number': filters.rtgs_ref_number || '',
						'trade_registration_id': filters.registration_no || ''
					});
				}
			}
		})
		
	}

	function dd_search_data(filters) {
		frappe.call({
			method: "trade_license.trade_license.doctype.trade_neft_status.trade_neft_status.get_trade_dd_collection_details",
			args: { ...filters },
			freeze: true,
			freeze_message: __('Searching...'),
			callback: function (r) {
				let data = r.message;
				if (data && data.length > 0) {
					frappe.new_doc('Trade NEFT Status', {
						'payment_mode': filters.category  ||'',
						'payment_date': filters.dd_date || '',
						'user_id': filters.owner || '',
						'reference_number': filters.dd_number || '',
						'trade_registration_id': filters.registration_no || ''
					});
				}
			}
		})
		
	}
}

function gather_neft_filters(page) {
	return {
		category: page.category.get_value(),
		neft_payment_details: page.payment_date.get_value(),
		owner: page.owner.get_value(),
		neft_ref_number: page.payment_reference_number.get_value(),
		registration_no: page.trade_id.get_value()
	};
}

function gather_rtgs_filters(page) {
	return {
		category: page.category.get_value(),
		rtgs_payment_details: page.payment_date.get_value(),
		owner: page.owner.get_value(),
		rtgs_ref_number: page.payment_reference_number.get_value(),
		registration_no: page.trade_id.get_value()
	};
}

function gather_dd_filters(page) {
	return {
		category: page.category.get_value(),
		dd_date: page.payment_date.get_value(),
		owner: page.owner.get_value(),
		dd_number: page.payment_reference_number.get_value(),
		registration_no: page.trade_id.get_value()
	};
}