frappe.ui.form.on("Purchase Order", {
    validate: function(frm) {
        if (frm.doc.supplier) {
            return frappe.db.get_value("Supplier", frm.doc.supplier, "supplier_group")
                .then(r => {
                    const supplier_group = r.message.supplier_group;
                    console.log("Supplier Group:", supplier_group);
                    
                    if (supplier_group === "Non GST Suppliers") {
                        // Clear item tax templates
                        frm.doc.items.forEach(row => {
                            if (row.item_tax_template) {
                                row.item_tax_template = "";
                            }
                        });
                        frm.refresh_field("items");

                        // Clear taxes and charges
                        frm.set_value("taxes_and_charges", "");
                        frm.doc.taxes = [];
                        frm.refresh_field("taxes");
                    }
                });
        }
    },
    onload: (frm) => {
	    frm.set_query('uom', 'items', function(doc, cdt, cdn) {
	        let row = locals[cdt][cdn]
	        return {query: "prosessed_order.bharat_foods.get_uom_list", "filters":{"item_code": row.item_code}}
	    })
	}
});
