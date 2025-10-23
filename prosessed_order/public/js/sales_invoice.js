frappe.ui.form.on('Sales Invoice', {
    on_submit: function (frm) {
        console.log('Sales Invoice submitted, calculating gross profit...');

        frappe.show_alert({
            message: __('Calculating gross profit...'),
            indicator: 'blue'
        });

        frappe.call({
            method: 'prosessed_order.crud_events.calculate_sales_invoice_gross_profit',
            args: {
                doc: frm.doc
            },
            callback: function (r) {
                if (r.message) {
                    // Update fields directly without reload
                    frm.set_value("custom_sales_invoice_gross_profit", r.message.gross_profit);
                    frm.set_value("custom_sales_invoice_gross_profit_percent", r.message.gross_profit_percent);

                    frm.refresh_field("custom_sales_invoice_gross_profit");
                    frm.refresh_field("custom_sales_invoice_gross_profit_percent");

                    frappe.show_alert({
                        message: __('Gross profit calculated successfully'),
                        indicator: 'green'
                    });
                }
            },
            error: function (err) {
                console.error('Error calculating gross profit:', err);
                frappe.show_alert({
                    message: __('Error calculating gross profit. Please refresh the page.'),
                    indicator: 'red'
                });
            }
        });
    },

    onload: function (frm) {
        toggle_stock_entry_button(frm);
        show_gp_fields(frm);
    },

    update_stock: function (frm) {
        toggle_stock_entry_button(frm);
    },

    // validate: function (frm) {
    //     show_gp_fields(frm);
    // },

    validate: function(frm) {
        //Handle return case
        if (frm.doc.is_return) {
            frm.set_value('naming_series', "CN-.YY.-");
            frm.refresh_field("naming_series");
        }
    
        //Always show GP fields
        show_gp_fields(frm);
    
        // Handle Non-GST Customer logic
        if (frm.doc.customer) {
            return frappe.db.get_value("Customer", frm.doc.customer, "customer_group")
                .then(r => {
                    const customer_group = r.message.customer_group;
    
                    if (customer_group === "Non GST Customer") {
                        frm.doc.items.forEach(row => {
                            if (row.item_tax_template) {
                                row.item_tax_template = "";
                            }
                        });
                        frm.refresh_field("items");
                        frm.set_value("taxes_and_charges", "");
                        frm.doc.taxes = [];
                        frm.refresh_field("taxes");
                    }
                });
        }
    },

    refresh: function (frm) {
        show_gp_fields(frm);

        // if (frm.doc.docstatus === 1) {
        //     frm.add_custom_button(__('Calculate Gross Profit'), function () {
        //         frappe.call({
        //             method: 'prosessed_order.crud_events.calculate_sales_invoice_gross_profit',
        //             args: {
        //                 doc: frm.doc
        //             },
        //             callback: function (r) {
        //                 if (r.message) {
        //                     frm.set_value("custom_sales_invoice_gross_profit", r.message.gross_profit);
        //                     frm.set_value("custom_sales_invoice_gross_profit_percent", r.message.gross_profit_percent);
        //                     frm.refresh_field("custom_sales_invoice_gross_profit");
        //                     frm.refresh_field("custom_sales_invoice_gross_profit_percent");
        //                     frappe.msgprint(__('Gross profit calculated and updated.'));
        //                 }
        //             }
        //         });
        //     });
        // }

        frm.add_custom_button(__('Add Stock'), function () {
            if (!frm.doc.items || !Array.isArray(frm.doc.items)) {
                frappe.msgprint(__('No items found in the Sales Invoice.'));
                return;
            }

            const items_to_add = frm.doc.items.filter(item => item.stock_qty > item.actual_qty);

            if (items_to_add.length === 0) {
                frappe.msgprint(__('No items available for Stock Entry.'));
                return;
            }

            const dialog = new frappe.ui.Dialog({
                title: __('Create Stock Entry'),
                fields: [{
                    fieldtype: 'Table',
                    fieldname: 'items_table',
                    label: 'Items',
                    fields: [
                        {
                            fieldtype: 'Link',
                            fieldname: 'item_code',
                            label: __('Item Code'),
                            options: 'Item',
                            in_list_view: 1
                        },
                        {
                            fieldtype: 'Float',
                            fieldname: 'stock_qty',
                            label: __('Stock Qty (Available for Transfer)'),
                            in_list_view: 1
                        },
                        {
                            fieldtype: 'Data',
                            fieldname: 'uom',
                            label: __('Stock UOM'),
                            in_list_view: 1
                        }
                    ],
                    data: items_to_add.map(item => ({
                        item_code: item.item_code,
                        stock_qty: item.stock_qty - item.actual_qty,
                        uom: item.stock_uom
                    })),
                    get_data: function () {
                        return items_to_add.map(item => ({
                            item_code: item.item_code,
                            stock_qty: item.stock_qty - item.actual_qty,
                            uom: item.stock_uom
                        }));
                    }
                }],
                primary_action: function () {
                    const data = dialog.get_values();
                    if (!data || !data.items_table || data.items_table.length === 0) {
                        frappe.msgprint(__('Please fill in all required fields.'));
                        return;
                    }

                    const stock_entry_data = {
                        doctype: 'Stock Entry',
                        stock_entry_type: 'Material Receipt',
                        company: frm.doc.company || 'Your Company Name',
                        posting_date: frappe.datetime.now_date(),
                        posting_time: frappe.datetime.now_time(),
                        items: data.items_table.map(row => ({
                            item_code: row.item_code,
                            qty: row.stock_qty,
                            uom: row.uom,
                            stock_uom: row.uom,
                            t_warehouse: frm.doc.set_warehouse
                        }))
                    };

                    frappe.call({
                        method: 'frappe.client.insert',
                        args: {
                            doc: stock_entry_data
                        },
                        callback: function (r) {
                            if (r.message) {
                                const stock_entry_name = r.message.name;

                                frappe.call({
                                    method: 'frappe.client.submit',
                                    args: {
                                        doc: r.message
                                    },
                                    callback: function () {
                                        frappe.msgprint(__('Stock Entry created and submitted successfully.'));

                                        frappe.call({
                                            method: 'frappe.desk.form.utils.add_comment',
                                            args: {
                                                reference_doctype: 'Stock Entry',
                                                reference_name: stock_entry_name,
                                                content: `Created from Sales Invoice <a href="/app/sales-invoice/${frm.doc.name}">${frm.doc.name}</a>`,
                                                comment_email: frappe.session.user,
                                                comment_by: frappe.session.user_fullname
                                            }
                                        });

                                        dialog.hide();
                                        frm.refresh();
                                    },
                                    error: function (err) {
                                        console.error(err);
                                        frappe.msgprint(__('An error occurred while submitting the Stock Entry.'));
                                    }
                                });
                            }
                        },
                        error: function (err) {
                            console.error(err);
                            frappe.msgprint(__('An error occurred while creating the Stock Entry.'));
                        }
                    });
                },
                primary_action_label: __('Submit')
            });

            dialog.show();
        });
    }
});

// Helper to show gross profit fields
function show_gp_fields(frm) {
    frm.toggle_display(['custom_sales_invoice_gross_profit', 'custom_sales_invoice_gross_profit_percent'], true);
}

// Optional: toggle button logic placeholder
function toggle_stock_entry_button(frm) {
    // Custom logic can go here if needed later
}
