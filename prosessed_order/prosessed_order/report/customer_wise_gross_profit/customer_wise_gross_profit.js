// Copyright (c) 2025, [Your Company] and contributors
// For license information, please see license.txt

frappe.query_reports["Customer Wise Gross Profit"] = {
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
			"default": frappe.datetime.add_months(frappe.datetime.get_today(), -1),
			"reqd": 1
		},
		{
			"fieldname": "to_date",
			"label": __("To Date"),
			"fieldtype": "Date",
			"default": frappe.datetime.get_today(),
			"reqd": 1
		},
		{
			"fieldname": "customer",
			"label": __("Customer"),
			"fieldtype": "Link",
			"options": "Customer"
		},
		// {
		// 	"fieldname": "customer_group",
		// 	"label": __("Customer Group"),
		// 	"fieldtype": "Link",
		// 	"options": "Customer Group"
		// },
		// {
		// 	"fieldname": "item_code",
		// 	"label": __("Item"),
		// 	"fieldtype": "Link",
		// 	"options": "Item"
		// },
		// {
		// 	"fieldname": "item_group",
		// 	"label": __("Item Group"),
		// 	"fieldtype": "Link",
		// 	"options": "Item Group"
		// },
		// {
		// 	"fieldname": "sales_invoice",
		// 	"label": __("Sales Invoice"),
		// 	"fieldtype": "Link",
		// 	"options": "Sales Invoice"
		// },
		// {
		// 	"fieldname": "sales_person",
		// 	"label": __("Sales Person"),
		// 	"fieldtype": "Link",
		// 	"options": "Sales Person"
		// },
		// {
		// 	"fieldname": "territory",
		// 	"label": __("Territory"),
		// 	"fieldtype": "Link",
		// 	"options": "Territory"
		// },
		// {
		// 	"fieldname": "project",
		// 	"label": __("Project"),
		// 	"fieldtype": "MultiSelectList",
		// 	"options": "Project",
		// 	get_data: function(txt) {
		// 		return frappe.db.get_link_options('Project', txt);
		// 	}
		// },
		// {
		// 	"fieldname": "cost_center",
		// 	"label": __("Cost Center"),
		// 	"fieldtype": "MultiSelectList",
		// 	"options": "Cost Center",
		// 	get_data: function(txt) {
		// 		return frappe.db.get_link_options('Cost Center', txt, {
		// 			company: frappe.query_report.get_filter_value("company")
		// 		});
		// 	}
		// },
		// {
		// 	"fieldname": "warehouse",
		// 	"label": __("Warehouse"),
		// 	"fieldtype": "Link",
		// 	"options": "Warehouse",
		// 	get_query: function() {
		// 		return {
		// 			filters: {
		// 				'company': frappe.query_report.get_filter_value("company")
		// 			}
		// 		};
		// 	}
		// }
	],
	
	"formatter": function(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		
		if (column.fieldname == "customer_name" && data && data.customer_name === __("Total")) {
			value = "<b>" + value + "</b>";
		}
		
		if (data && data.customer_name === __("Total")) {
			if (["selling_amount", "buying_amount", "gross_profit", "gross_profit_percent"].includes(column.fieldname)) {
				value = "<b>" + value + "</b>";
			}
		}
		
		return value;
	}
};