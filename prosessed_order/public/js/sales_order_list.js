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

        // Second button - Update Email Status
        listview.page.add_inner_button("Update Email Status", async function() {
            frappe.show_alert({
                message: 'Updating email status...',
                indicator: 'blue'
            });
            
            frappe.call({
                method: "prosessed_order.api.update_email_status",
                args: {
                    doctype: "Sales Order",
                    doc_names: listview.data.map(d => d.name)
                },
                callback: function(r) {
                    if (r.message && r.message.success) {
                        frappe.show_alert({
                            message: `Updated ${r.message.updated_count} Sales Orders`,
                            indicator: "green"
                        });
                        listview.refresh();
                    } else {
                        frappe.msgprint({
                            title: 'Error',
                            message: r.message.error || 'Update failed',
                            indicator: 'red'
                        });
                    }
                }
            });
        });
    }
};

