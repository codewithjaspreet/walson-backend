frappe.listview_settings['Sales Invoice'] = {
    onload: function(listview) {
        listview.page.add_inner_button("Update Email Status", async function() {
            frappe.show_alert({
                message: 'Updating email status...',
                indicator: 'blue'
            });
            
            frappe.call({
                method: "prosessed_order.api.update_email_status",
                args: {
                    doctype: "Sales Invoice",
                    doc_names: listview.data.map(d => d.name)
                },
                callback: function(r) {
                    if (r.message && r.message.success) {
                        frappe.show_alert({
                            message: `Updated ${r.message.updated_count} Sales Invoices`,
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