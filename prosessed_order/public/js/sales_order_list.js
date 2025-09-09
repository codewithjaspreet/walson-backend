frappe.listview_settings['Sales Order'] = {
    onload: function (listview) {
        listview.page.add_inner_button('Print Picking List', function () {
            const selected = listview.get_checked_items().map(row => row.name);
            if (selected.length === 0) {
                frappe.msgprint("Please select at least one Sales Order.");
                return;
            }

            // Build query string with encoded sales_order_ids
            const query = '?sales_order_ids=' + encodeURIComponent(JSON.stringify(selected));
            const url = '/api/method/prosessed_order.utils.get_picking_list' + query;

            // Open the PDF in a new browser tab (will trigger print preview)
            window.open(url, '_blank');
        });
    }
};