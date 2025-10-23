frappe.ui.form.on('Stock Entry', {
    onload(frm) {
        frm.set_query('uom', 'items', function(doc, cdt, cdn) {
            const row = locals[cdt][cdn];
            if (!row.item_code) {
                return {}; // No query if item_code not selected
            }
            return {
                query: "prosessed_order.bharat_foods.get_uom_list",
                filters: {
                    item_code: row.item_code
                }
            };
        });
    }
});
