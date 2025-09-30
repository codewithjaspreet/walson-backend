# Copyright (c) 2025, [Your Company] and Contributors
# License: GNU General Public License v3. See license.txt

import frappe
from frappe import _, qb
from frappe.utils import cint, flt

from erpnext.accounts.report.gross_profit.gross_profit import GrossProfitGenerator


def execute(filters=None):
	if not filters:
		filters = frappe._dict()
	
	filters.currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	
	# Set group_by to Customer to use the same logic as Gross Profit report
	filters.group_by = "Customer"
	
	# Use the existing GrossProfitGenerator - same as original report
	gross_profit_data = GrossProfitGenerator(filters)
	
	data = []
	columns = get_columns(filters)
	
	# Use the EXACT same logic as get_data_when_not_grouped_by_invoice
	process_customer_data(gross_profit_data, data, filters)
	
	return columns, data


def get_columns(filters):
	"""Define columns for the customer-wise report"""
	return [
		{
			"label": _("Customer"),
			"fieldname": "customer",
			"fieldtype": "Link",
			"options": "Customer",
			"width": 150
		},
		{
			"label": _("Customer Name"),
			"fieldname": "customer_name",
			"fieldtype": "Data",
			"width": 150
		},
		{
			"label": _("Address"),
			"fieldname": "address",
			"fieldtype": "Small Text",
			"width": 200
		},
		{
			"label": _("Sales Representative"),
			"fieldname": "sales_rep",
			"fieldtype": "Data",
			"width": 150
		},
		{
			"label": _("Overall Sales Total"),
			"fieldname": "base_amount",
			"fieldtype": "Currency",
			"options": "currency",
			"width": 150
		},
		{
			"label": _("Overall Buying Total"),
			"fieldname": "buying_amount",
			"fieldtype": "Currency",
			"options": "currency",
			"width": 150
		},
		{
			"label": _("Gross Profit"),
			"fieldname": "gross_profit",
			"fieldtype": "Currency",
			"options": "currency",
			"width": 150
		},
		{
			"label": _("Gross Profit %"),
			"fieldname": "gross_profit_percent",
			"fieldtype": "Percent",
			"width": 140
		},
		{
			"fieldname": "currency",
			"label": _("Currency"),
			"fieldtype": "Link",
			"options": "Currency",
			"hidden": 1
		}
	]


def process_customer_data(gross_profit_data, data, filters):
	"""
	Process customer data using the EXACT same logic as the original report's
	get_data_when_not_grouped_by_invoice function
	"""
	
	currency_precision = cint(frappe.db.get_default("currency_precision")) or 3
	
	# Initialize totals
	total_base_amount = 0
	total_buying_amount = 0
	total_gross_profit_sum = 0  # Sum of individual gross_profit values
	
	# Use grouped_data which contains the properly aggregated customer totals
	if hasattr(gross_profit_data, 'grouped_data') and gross_profit_data.grouped_data:
		for src in gross_profit_data.grouped_data:
			# Get additional customer information
			customer = src.get("customer")
			address = get_customer_primary_address(customer) if customer else ""
			sales_rep = get_customer_sales_rep(customer, filters) if customer else ""
			
			# Match the Gross Profit report's display (which has swapped columns when grouped by Customer)
			row = {
				"customer": src.get("customer"),
				"customer_name": src.get("customer_name"),
				"address": address,
				"sales_rep": sales_rep,
				"base_amount": src.get("buying_rate"),  # Matches GP's "Selling Amount" (buying_rate)
				"buying_amount": src.get("base_amount"),  # Matches GP's "Buying Amount" (base_amount)
				"gross_profit": src.get("buying_amount"),  # Matches GP's "Gross Profit" (buying_amount)
				"gross_profit_percent": src.get("gross_profit_percent"),
				"currency": filters.currency
			}
			
			# Accumulate totals
			total_base_amount += flt(src.get("base_amount", 0), currency_precision)
			total_buying_amount += flt(src.get("buying_amount", 0), currency_precision)
			total_gross_profit_sum += flt(src.get("buying_amount", 0), currency_precision)
			
			data.append(row)
	
	# Sort by customer name
	data.sort(key=lambda x: x.get("customer_name", "") or "")
	
	# Calculate gross profit percentage for total row
	gross_profit_percent = (total_gross_profit_sum / total_base_amount * 100.0) if total_base_amount else 0
	
	# Add total row
	total_row = {
		"customer": "",
		"customer_name": _("Total"),
		"address": "",
		"sales_rep": "",
		"base_amount": None,
		"buying_amount": total_base_amount,
		"gross_profit": total_gross_profit_sum,
		"gross_profit_percent": flt(gross_profit_percent, currency_precision),
		"currency": filters.currency
	}
	
	data.append(total_row)


def get_customer_primary_address(customer):
	"""Get the primary address for a customer"""
	address = frappe.db.sql("""
		SELECT 
			addr.address_line1,
			addr.address_line2,
			addr.city,
			addr.state,
			addr.pincode,
			addr.country
		FROM 
			`tabAddress` addr
		INNER JOIN 
			`tabDynamic Link` dl ON dl.parent = addr.name
		WHERE 
			dl.link_doctype = 'Customer'
			AND dl.link_name = %(customer)s
			AND addr.is_primary_address = 1
		LIMIT 1
	""", {"customer": customer}, as_dict=1)
	
	if address:
		addr = address[0]
		address_parts = [
			addr.get("address_line1"),
			addr.get("address_line2"),
			addr.get("city"),
			addr.get("state"),
			addr.get("pincode"),
			addr.get("country")
		]
		return ", ".join(filter(None, address_parts))
	
	return ""


def get_customer_sales_rep(customer, filters):
	"""Get the sales representative(s) for a customer based on their invoices"""
	sales_reps = frappe.db.sql("""
		SELECT DISTINCT
			st.sales_person
		FROM 
			`tabSales Invoice` si
		INNER JOIN 
			`tabSales Team` st ON st.parent = si.name
		WHERE 
			si.customer = %(customer)s
			AND si.docstatus = 1
			AND si.company = %(company)s
			AND si.posting_date BETWEEN %(from_date)s AND %(to_date)s
		ORDER BY 
			st.sales_person
	""", {
		"customer": customer,
		"company": filters.company,
		"from_date": filters.from_date,
		"to_date": filters.to_date
	})
	
	if sales_reps:
		return ", ".join([rep[0] for rep in sales_reps if rep[0]])
	
	return ""