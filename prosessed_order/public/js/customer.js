frappe.ui.form.on('Customer',{

    custom_give_mobile_app_access:function(frm){
        // Show/hide price fields based on mobile app access
        if (frm.doc.custom_give_mobile_app_access) {
            frm.set_df_property('custom_hide_price', 'hidden', 0);
            frm.set_df_property('custom_price_range', 'hidden', 0);
        } else {
            frm.set_df_property('custom_hide_price', 'hidden', 1);
            frm.set_df_property('custom_price_range', 'hidden', 1);
            frm.set_df_property('custom_range', 'hidden', 1);
            // Clear the values when hiding
            frm.set_value('custom_hide_price', '');
            frm.set_value('custom_price_range', '');
            frm.set_value('custom_range', '');
        }

        frappe.call({
            method: 'prosessed_order.api.give_mobile_app_access',
            args: {
              doc:frm.doc,
            },
        });
    },

    custom_hide_price: function(frm) {
        // If custom_hide_price is selected, hide custom_price_range and custom_range
        if (frm.doc.custom_hide_price) {
            frm.set_df_property('custom_price_range', 'hidden', 1);
            frm.set_df_property('custom_range', 'hidden', 1);
            frm.set_value('custom_price_range', '');
            frm.set_value('custom_range', '');
        } else {
            // If custom_hide_price is cleared, show custom_price_range again
            if (frm.doc.custom_give_mobile_app_access) {
                frm.set_df_property('custom_price_range', 'hidden', 0);
            }
        }
    },

    custom_price_range: function(frm) {
        // If custom_price_range is selected, hide custom_hide_price and show custom_range
        if (frm.doc.custom_price_range) {
            frm.set_df_property('custom_hide_price', 'hidden', 1);
            frm.set_df_property('custom_range', 'hidden', 0);
            frm.set_value('custom_hide_price', '');
        } else {
            // If custom_price_range is cleared, show custom_hide_price again and hide custom_range
            if (frm.doc.custom_give_mobile_app_access) {
                frm.set_df_property('custom_hide_price', 'hidden', 0);
            }
            frm.set_df_property('custom_range', 'hidden', 1);
            frm.set_value('custom_range', '');
        }
    },

    refresh: function(frm) {
        // Set initial visibility on form load
        if (frm.doc.custom_give_mobile_app_access) {
            frm.set_df_property('custom_hide_price', 'hidden', 0);
            frm.set_df_property('custom_price_range', 'hidden', 0);
            
            // Show custom_range if custom_price_range is selected
            if (frm.doc.custom_price_range) {
                frm.set_df_property('custom_range', 'hidden', 0);
            }
        } else {
            frm.set_df_property('custom_hide_price', 'hidden', 1);
            frm.set_df_property('custom_price_range', 'hidden', 1);
            frm.set_df_property('custom_range', 'hidden', 1);
        }
    }
     
});

