frappe.pages['ulb-wise-collection-'].on_page_show = function(wrapper) {
	frappe.route_flags.replace_route = true;

    // Open your Query Report
    frappe.set_route("query-report", "ULB Wise Collection Summary");
}