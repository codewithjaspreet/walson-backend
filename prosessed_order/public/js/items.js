frappe.ui.form.on('Item', {
    onload: function(frm) {
        console.log('Item loaded');
        if (frm.doc.item_code) {
            fetch_existing_prices(frm);
        }
    },

    buying_price: function(frm) {
        if (frm.doc.buying_price) {
            update_price_in_separate_table(frm, 'Standard Buying', "buying_price");
        }
    },

    selling_price: function(frm) {
        if (frm.doc.selling_price) {
            update_price_in_separate_table(frm, 'Standard Selling', "selling_price");
        }
    }
});

function fetch_existing_prices(frm) {
    frappe.call({
        method: "frappe.client.get_list",
        args: {
            doctype: "Item Price",
            filters: { item_code: frm.doc.item_code },
            fields: ["price_list", "price_list_rate"]
        },
        callback: function(response) {
            if (response.message.length > 0) {
                let sellingPrice = null;
                let buyingPrice = null;

                response.message.forEach(price => {
                    if (price.price_list === "Standard Selling") {
                        sellingPrice = price.price_list_rate;
                    }
                    if (price.price_list === "Standard Buying") {
                        buyingPrice = price.price_list_rate;
                    }
                });

                // Set values only if found
                if (sellingPrice !== null) {
                    frm.set_value("selling_price", sellingPrice);
                }
                if (buyingPrice !== null) {
                    frm.set_value("buying_price", buyingPrice);
                }
            } else {
                console.log("No existing prices found for this item.");
            }
        }
    });
}

function update_price_in_separate_table(frm, price_type, field_name) {
    if (!frm.doc.item_code || !frm.doc.stock_uom) {
        frappe.msgprint(__('Item Code and Stock UOM are required.'));
        return;
    }
    frappe.call({
        method: 'prosessed_order.api.update_item_price',
        args: {
            item_code: frm.doc.item_code,
            price_type: price_type,
            price: frm.doc[field_name],
            uom: frm.doc.stock_uom
        },
        callback: function(response) {
            if (response.message) {
                frappe.msgprint({
                    title: __('Success'),
                    message: __(price_type + ' price updated successfully.'),
                    indicator: 'green'
                });
            } else {
                frappe.msgprint({
                    title: __('Error'),
                    message: __('Failed to update ' + price_type + ' price.'),
                    indicator: 'red'
                });
            }
        }
    });
}