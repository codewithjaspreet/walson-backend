// Copyright (c) 2025, Prosessed and contributors
// For license information, please see license.txt

frappe.query_reports["Item Group Wise Gross Profit"] = {
    "filters": [
        {
            "fieldname": "from_date",
            "label": __("From Date"),
            "fieldtype": "Date",
            "reqd": 0
        },
        {
            "fieldname": "to_date",
            "label": __("To Date"),
            "fieldtype": "Date",
            "reqd": 0
        }
    ]
};
