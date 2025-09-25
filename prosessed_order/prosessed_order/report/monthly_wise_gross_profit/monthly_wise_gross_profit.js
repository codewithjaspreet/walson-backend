// Copyright (c) 2025, Prosessed and contributors
// For license information, please see license.txt

frappe.query_reports["Monthly Wise Gross Profit"] = {
    "filters": [
        {
            "fieldname": "company",
            "label": __("Company"),
            "fieldtype": "Link",
            "options": "Company",
            "default": frappe.defaults.get_user_default("Company"),
            "reqd": 1
        },
        {
            "fieldname": "from_date",
            "label": __("From Date"),
            "fieldtype": "Date",
            "default": frappe.datetime.add_months(frappe.datetime.get_today(), -12),
            "reqd": 0
        },
        {
            "fieldname": "to_date",
            "label": __("To Date"),
            "fieldtype": "Date",
            "default": frappe.datetime.get_today(),
            "reqd": 0
        },
        {
            "fieldname": "month",
            "label": __("Month"),
            "fieldtype": "Select",
            "options": [
                "",
                { "value": "01", "label": __("January") },
                { "value": "02", "label": __("February") },
                { "value": "03", "label": __("March") },
                { "value": "04", "label": __("April") },
                { "value": "05", "label": __("May") },
                { "value": "06", "label": __("June") },
                { "value": "07", "label": __("July") },
                { "value": "08", "label": __("August") },
                { "value": "09", "label": __("September") },
                { "value": "10", "label": __("October") },
                { "value": "11", "label": __("November") },
                { "value": "12", "label": __("December") }
            ],
            "reqd": 0
        }
    ]
};