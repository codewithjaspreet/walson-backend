frappe.ui.form.on('Purchase Receipt Item', {
    item_code: function(frm, cdt, cdn) {
        let row = locals[cdt][cdn];

        if (row.item_code) {
            // Last Buying Price
            frappe.call({
                method: "prosessed_order.api.get_last_buying_price",
                args: {
                    item_code: row.item_code
                },
                callback: function(r) {
                    frappe.model.set_value(cdt, cdn, "custom_last_buying_price", r.message || 0);
                }
            });

            // Average Buying Price
            frappe.call({
                method: "prosessed_order.api.get_average_buying_price",
                args: {
                    item_code: row.item_code
                },
                callback: function(r) {
                    frappe.model.set_value(cdt, cdn, "custom_average_buying_price", r.message || 0);
                }
            });
        }
    }
});
