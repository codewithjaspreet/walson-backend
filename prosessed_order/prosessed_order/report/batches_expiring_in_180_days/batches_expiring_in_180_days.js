// Copyright (c) 2025, Prosessed and contributors
// For license information, please see license.txt

frappe.query_reports["Batches Expiring in 180 Days"] = {
    filters: [
        {
            fieldname: "item_code",
            label: __("Item Code"),
            fieldtype: "Link",
            options: "Item"
        },
        {
            fieldname: "item_group",
            label: __("Item Group"),
            fieldtype: "Link",
            options: "Item Group"
        }
    ]
};

console.log("Batches Expiring in 180 Days JS loaded");  // optional, to confirm loading
