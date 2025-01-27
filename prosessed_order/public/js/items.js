frappe.ui.form.on('Item', {
    onload: function(frm) {
        console.log('Item loaded');
    },
    buying_price: function(frm) {
        update_price_in_separate_table(frm, 'Standard Buying',"buying_price");
    },
    selling_price: function(frm) {
        update_price_in_separate_table(frm, 'Standard Selling',"selling_price");
    }
});

function update_price_in_separate_table(frm,price_type,field_name){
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


                
            }
        }
    });
}