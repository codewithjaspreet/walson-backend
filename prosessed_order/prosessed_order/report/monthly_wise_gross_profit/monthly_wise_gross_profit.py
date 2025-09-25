# Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors
# License: GNU General Public License v3. See license.txt

from collections import OrderedDict

import frappe
from frappe import _, qb, scrub
from frappe.query_builder import Order
from frappe.utils import cint, flt, formatdate

from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import (
	get_accounting_dimensions,
	get_dimension_with_children,
)
from erpnext.accounts.report.financial_statements import get_cost_centers_with_children
from erpnext.controllers.queries import get_match_cond
from erpnext.stock.report.stock_ledger.stock_ledger import get_item_group_condition
from erpnext.stock.utils import get_incoming_rate


def execute(filters=None):
	if not filters:
		filters = frappe._dict()
	filters.currency = frappe.get_cached_value("Company", filters.company, "default_currency")

	# Generate gross profit data using the same logic
	gross_profit_data = MonthlyGrossProfitGenerator(filters)

	# Get columns for monthly report
	columns = get_monthly_columns(filters)
	
	# Get aggregated monthly data
	data = get_monthly_aggregated_data(gross_profit_data, filters)

	return columns, data


def get_monthly_columns(filters):
	"""Define columns for monthly gross profit report"""
	return [
		{
			"label": _("Month"),
			"fieldname": "month",
			"fieldtype": "Data",
			"width": 120,
		},
		{
			"label": _("No of Invoices"),
			"fieldname": "invoice_count",
			"fieldtype": "Int",
			"width": 120,
		},
		{
			"label": _("Overall Sales Total"),
			"fieldname": "sales_total",
			"fieldtype": "Currency",
			"options": "currency",
			"width": 150,
		},
		{
			"label": _("Overall Buying Total"),
			"fieldname": "buying_total",
			"fieldtype": "Currency",
			"options": "currency",
			"width": 150,
		},
		{
			"label": _("Gross Profit"),
			"fieldname": "gross_profit",
			"fieldtype": "Currency",
			"options": "currency",
			"width": 120,
		},
		{
			"label": _("Gross Profit %"),
			"fieldname": "gross_profit_percent",
			"fieldtype": "Percent",
			"width": 120,
		},
		{
			"fieldname": "currency",
			"label": _("Currency"),
			"fieldtype": "Link",
			"options": "Currency",
			"hidden": 1,
		}
	]


def get_monthly_aggregated_data(gross_profit_data, filters):
	"""Aggregate data by month"""
	monthly_data = {}
	currency_precision = cint(frappe.db.get_default("currency_precision")) or 3
	
	# Process each row to aggregate by month
	for row in gross_profit_data.si_list:
		if gross_profit_data.skip_row(row):
			continue
		
		# Check if month filter is applied
		if filters.get("month"):
			posting_month = formatdate(row.posting_date, "MM")  # Get month as "01", "02", etc.
			if posting_month != filters.get("month"):
				continue  # Skip this row if it doesn't match the selected month
			
		# Format month as MMM YYYY (e.g., "Jan 2024")
		month_key = formatdate(row.posting_date, "MMM yyyy")
		
		if month_key not in monthly_data:
			monthly_data[month_key] = {
				'month': month_key,
				'invoices': set(),
				'sales_total': 0.0,
				'buying_total': 0.0,
				'gross_profit': 0.0,
				'gross_profit_percent': 0.0
			}
		
		# Add invoice to set (for unique count)
		monthly_data[month_key]['invoices'].add(row.parent)
		
		# Add amounts (using the same calculation logic as original report)
		base_amount = flt(row.base_net_amount, currency_precision)
		
		# Calculate buying amount using same logic as original
		buying_amount = gross_profit_data.get_buying_amount_for_row(row)
		
		monthly_data[month_key]['sales_total'] += base_amount
		monthly_data[month_key]['buying_total'] += buying_amount
	
	# Convert to list format and calculate final values
	data = []
	total_sales = 0.0
	total_buying = 0.0
	total_invoices = 0
	
	# Sort months chronologically
	sorted_months = sorted(monthly_data.keys(), 
						  key=lambda x: frappe.utils.getdate(f"01 {x}"))
	
	for month_key in sorted_months:
		month_data = monthly_data[month_key]
		
		invoice_count = len(month_data['invoices'])
		sales_total = flt(month_data['sales_total'], currency_precision)
		buying_total = flt(month_data['buying_total'], currency_precision)
		gross_profit = flt(sales_total - buying_total, currency_precision)
		gross_profit_percent = flt((gross_profit / sales_total * 100.0) if sales_total else 0.0, currency_precision)
		
		data.append([
			month_key,
			invoice_count,
			sales_total,
			buying_total,
			gross_profit,
			gross_profit_percent,
			filters.currency
		])
		
		# Add to totals
		total_sales += sales_total
		total_buying += buying_total
		total_invoices += invoice_count
	
	# Add total row
	total_gross_profit = flt(total_sales - total_buying, currency_precision)
	total_gross_profit_percent = flt((total_gross_profit / total_sales * 100.0) if total_sales else 0.0, currency_precision)
	
	data.append([
		"<b>Total</b>",
		total_invoices,
		total_sales,
		total_buying,
		total_gross_profit,
		total_gross_profit_percent,
		filters.currency
	])
	
	return data


class MonthlyGrossProfitGenerator:
	"""Modified version of GrossProfitGenerator for monthly aggregation"""
	
	def __init__(self, filters=None):
		self.sle = {}
		self.data = []
		self.average_buying_rate = {}
		self.filters = frappe._dict(filters)
		self.currency_precision = cint(frappe.db.get_default("currency_precision")) or 3
		self.float_precision = cint(frappe.db.get_default("float_precision")) or 2
		
		# Load data using same methods as original
		self.load_invoice_items()
		self.get_delivery_notes()
		self.load_product_bundle()
		self.load_non_stock_items()
		self.get_returned_invoice_items()
		
	def skip_row(self, row):
		"""Same skip logic as original"""
		return False  # We want all rows for monthly aggregation
		
	def get_buying_amount_for_row(self, row):
		"""Calculate buying amount for a row using same logic as original"""
		item_code = row.item_code
		
		# Check if it's a product bundle
		product_bundles = []
		if row.update_stock:
			product_bundles = self.product_bundles.get(row.parenttype, {}).get(row.parent, frappe._dict())
		elif row.dn_detail:
			product_bundles = self.product_bundles.get("Delivery Note", {}).get(
				row.delivery_note, frappe._dict()
			)
			
		# Calculate buying amount
		if item_code in product_bundles:
			buying_amount = flt(
				self.get_buying_amount_from_product_bundle(row, product_bundles[item_code]),
				self.currency_precision,
			)
		else:
			buying_amount = flt(self.get_buying_amount(row, item_code), self.currency_precision)
			
		return buying_amount
	
	def get_buying_amount_from_product_bundle(self, row, product_bundle):
		"""Same logic as original report"""
		buying_amount = 0.0
		for packed_item in product_bundle:
			if packed_item.get("parent_detail_docname") == row.item_row:
				packed_item_row = row.copy()
				packed_item_row.warehouse = packed_item.warehouse
				packed_item_row.qty = packed_item.total_qty * -1
				packed_item_row.serial_and_batch_bundle = packed_item.serial_and_batch_bundle
				buying_amount += self.get_buying_amount(packed_item_row, packed_item.item_code)

		return flt(buying_amount, self.currency_precision)

	def get_buying_amount(self, row, item_code):
		"""Same logic as original report"""
		if item_code in self.non_stock_items and (row.project or row.cost_center):
			item_rate = self.get_last_purchase_rate(item_code, row)
			return flt(row.stock_qty) * item_rate
		else:
			my_sle = self.get_stock_ledger_entries(item_code, row.warehouse)
			if (row.update_stock or row.dn_detail) and my_sle:
				parenttype = row.parenttype
				parent = row.parent

				if row.dn_detail:
					parenttype, parent = "Delivery Note", row.delivery_note

				return self.calculate_buying_amount_from_sle(
					row, my_sle, parenttype, parent, row.item_row, item_code
				)
			elif self.delivery_notes.get((row.parent, row.item_code), None):
				dn = self.delivery_notes.get((row.parent, row.item_code))
				parenttype, parent, item_row, dn_warehouse = (
					"Delivery Note",
					dn["delivery_note"],
					dn["item_row"],
					dn["warehouse"],
				)
				my_sle = self.get_stock_ledger_entries(item_code, dn_warehouse)
				return self.calculate_buying_amount_from_sle(
					row, my_sle, parenttype, parent, item_row, item_code
				)
			elif row.sales_order and row.so_detail:
				incoming_amount = self.get_buying_amount_from_so_dn(row.sales_order, row.so_detail, item_code)
				if incoming_amount:
					return flt(row.stock_qty) * incoming_amount
			else:
				return flt(row.stock_qty) * self.get_average_buying_rate(row, item_code)

		return flt(row.stock_qty) * self.get_average_buying_rate(row, item_code)

	def calculate_buying_amount_from_sle(self, row, my_sle, parenttype, parent, item_row, item_code):
		"""Same logic as original report"""
		for i, sle in enumerate(my_sle):
			if (
				sle.voucher_type == parenttype
				and parent == sle.voucher_no
				and sle.voucher_detail_no == item_row
			):
				previous_stock_value = len(my_sle) > i + 1 and flt(my_sle[i + 1].stock_value) or 0.0

				if previous_stock_value:
					return abs(previous_stock_value - flt(sle.stock_value)) * flt(row.stock_qty) / abs(flt(sle.qty))
				else:
					return flt(row.stock_qty) * self.get_average_buying_rate(row, item_code)
		return 0.0

	def get_buying_amount_from_so_dn(self, sales_order, so_detail, item_code):
		"""Same logic as original report"""
		from frappe.query_builder.functions import Avg

		delivery_note_item = frappe.qb.DocType("Delivery Note Item")

		query = (
			frappe.qb.from_(delivery_note_item)
			.select(Avg(delivery_note_item.incoming_rate))
			.where(delivery_note_item.docstatus == 1)
			.where(delivery_note_item.item_code == item_code)
			.where(delivery_note_item.against_sales_order == sales_order)
			.where(delivery_note_item.so_detail == so_detail)
			.groupby(delivery_note_item.item_code)
		)

		incoming_amount = query.run()
		return flt(incoming_amount[0][0]) if incoming_amount else 0

	def get_average_buying_rate(self, row, item_code):
		"""Same logic as original report"""
		args = row
		key = (item_code, row.warehouse)
		if key not in self.average_buying_rate:
			args.update(
				{
					"voucher_type": row.parenttype,
					"voucher_no": row.parent,
					"allow_zero_valuation": True,
					"company": self.filters.company,
					"item_code": item_code,
				}
			)

			if row.serial_and_batch_bundle:
				args.update({"serial_and_batch_bundle": row.serial_and_batch_bundle})

			average_buying_rate = get_incoming_rate(args)
			self.average_buying_rate[key] = flt(average_buying_rate)

		return self.average_buying_rate[key]

	def get_last_purchase_rate(self, item_code, row):
		"""Same logic as original report"""
		purchase_invoice = frappe.qb.DocType("Purchase Invoice")
		purchase_invoice_item = frappe.qb.DocType("Purchase Invoice Item")

		query = (
			frappe.qb.from_(purchase_invoice_item)
			.inner_join(purchase_invoice)
			.on(purchase_invoice.name == purchase_invoice_item.parent)
			.select(
				purchase_invoice_item.base_rate / purchase_invoice_item.conversion_factor,
			)
			.where(purchase_invoice.docstatus == 1)
			.where(purchase_invoice.posting_date <= self.filters.to_date)
			.where(purchase_invoice_item.item_code == item_code)
			.where(purchase_invoice.is_return == 0)
			.where(purchase_invoice_item.parenttype == "Purchase Invoice")
		)

		if row.project:
			query = query.where(purchase_invoice_item.project == row.project)

		if row.cost_center:
			query = query.where(purchase_invoice_item.cost_center == row.cost_center)

		query = query.orderby(purchase_invoice.posting_date, order=frappe.qb.desc).limit(1)
		last_purchase_rate = query.run()

		return flt(last_purchase_rate[0][0]) if last_purchase_rate else 0

	def load_invoice_items(self):
		"""Same logic as original report but simplified for monthly aggregation"""
		conditions = ""
		if self.filters.company:
			conditions += " and `tabSales Invoice`.company = %(company)s"
		if self.filters.from_date:
			conditions += " and posting_date >= %(from_date)s"
		if self.filters.to_date:
			conditions += " and posting_date <= %(to_date)s"

		conditions += " and (is_return = 0 or (is_return=1 and return_against is null))"

		if self.filters.item_group:
			conditions += f" and {get_item_group_condition(self.filters.item_group)}"

		if self.filters.sales_person:
			conditions += """
				and exists(select 1
							from `tabSales Team` st
							where st.parent = `tabSales Invoice`.name
							and   st.sales_person = %(sales_person)s)
			"""

		if self.filters.get("sales_invoice"):
			conditions += " and `tabSales Invoice`.name = %(sales_invoice)s"

		if self.filters.get("item_code"):
			conditions += " and `tabSales Invoice Item`.item_code = %(item_code)s"

		if self.filters.get("cost_center"):
			self.filters.cost_center = frappe.parse_json(self.filters.get("cost_center"))
			self.filters.cost_center = get_cost_centers_with_children(self.filters.cost_center)
			conditions += " and `tabSales Invoice Item`.cost_center in %(cost_center)s"

		if self.filters.get("project"):
			self.filters.project = frappe.parse_json(self.filters.get("project"))
			conditions += " and `tabSales Invoice Item`.project in %(project)s"

		# Add accounting dimensions filter
		accounting_dimensions = get_accounting_dimensions(as_list=False)
		if accounting_dimensions:
			for dimension in accounting_dimensions:
				if self.filters.get(dimension.fieldname):
					if frappe.get_cached_value("DocType", dimension.document_type, "is_tree"):
						self.filters[dimension.fieldname] = get_dimension_with_children(
							dimension.document_type, self.filters.get(dimension.fieldname)
						)
						conditions += (
							f" and `tabSales Invoice Item`.{dimension.fieldname} in %({dimension.fieldname})s"
						)
					else:
						conditions += (
							f" and `tabSales Invoice Item`.{dimension.fieldname} in %({dimension.fieldname})s"
						)

		if self.filters.get("warehouse"):
			warehouse_details = frappe.db.get_value(
				"Warehouse", self.filters.get("warehouse"), ["lft", "rgt"], as_dict=1
			)
			if warehouse_details:
				conditions += f" and `tabSales Invoice Item`.warehouse in (select name from `tabWarehouse` wh where wh.lft >= {warehouse_details.lft} and wh.rgt <= {warehouse_details.rgt} and warehouse = wh.name)"

		self.si_list = frappe.db.sql(
			"""
			select
				`tabSales Invoice Item`.parenttype, `tabSales Invoice Item`.parent,
				`tabSales Invoice`.posting_date, `tabSales Invoice`.posting_time,
				`tabSales Invoice`.project, `tabSales Invoice`.update_stock,
				`tabSales Invoice`.customer, `tabSales Invoice`.customer_group, `tabSales Invoice`.customer_name,
				`tabSales Invoice`.territory, `tabSales Invoice Item`.item_code,
				`tabSales Invoice`.base_net_total as "invoice_base_net_total",
				`tabSales Invoice Item`.item_name, `tabSales Invoice Item`.description,
				`tabSales Invoice Item`.warehouse, `tabSales Invoice Item`.item_group,
				`tabSales Invoice Item`.brand, `tabSales Invoice Item`.so_detail,
				`tabSales Invoice Item`.sales_order, `tabSales Invoice Item`.dn_detail,
				`tabSales Invoice Item`.delivery_note, `tabSales Invoice Item`.stock_qty,
				`tabSales Invoice Item`.base_net_rate, `tabSales Invoice Item`.base_net_amount,
				`tabSales Invoice Item`.name as "item_row", `tabSales Invoice`.is_return,
				`tabSales Invoice Item`.cost_center, `tabSales Invoice Item`.serial_and_batch_bundle
			from
				`tabSales Invoice` inner join `tabSales Invoice Item`
					on `tabSales Invoice Item`.parent = `tabSales Invoice`.name
				join `tabItem` item on item.name = `tabSales Invoice Item`.item_code
			where
				`tabSales Invoice`.docstatus=1 and `tabSales Invoice`.is_opening!='Yes' {conditions} {match_cond}
			order by
				`tabSales Invoice`.posting_date desc, `tabSales Invoice`.posting_time desc""".format(
				conditions=conditions,
				match_cond=get_match_cond("Sales Invoice"),
			),
			self.filters,
			as_dict=1,
		)

	def get_delivery_notes(self):
		"""Same logic as original report"""
		self.delivery_notes = frappe._dict({})
		if self.si_list:
			invoices = [x.parent for x in self.si_list]
			dni = qb.DocType("Delivery Note Item")
			delivery_notes = (
				qb.from_(dni)
				.select(
					dni.against_sales_invoice.as_("sales_invoice"),
					dni.item_code,
					dni.warehouse,
					dni.parent.as_("delivery_note"),
					dni.name.as_("item_row"),
				)
				.where((dni.docstatus == 1) & (dni.against_sales_invoice.isin(invoices)))
				.groupby(dni.against_sales_invoice, dni.item_code)
				.orderby(dni.creation, order=Order.desc)
				.run(as_dict=True)
			)

			for entry in delivery_notes:
				self.delivery_notes[(entry.sales_invoice, entry.item_code)] = entry

	def load_product_bundle(self):
		"""Same logic as original report"""
		self.product_bundles = {}

		pki = qb.DocType("Packed Item")

		pki_query = (
			frappe.qb.from_(pki)
			.select(
				pki.parenttype,
				pki.parent,
				pki.parent_item,
				pki.item_code,
				pki.warehouse,
				(-1 * pki.qty).as_("total_qty"),
				pki.rate,
				(pki.rate * pki.qty).as_("base_amount"),
				pki.parent_detail_docname,
				pki.serial_and_batch_bundle,
			)
			.where(pki.docstatus == 1)
		)

		for d in pki_query.run(as_dict=True):
			self.product_bundles.setdefault(d.parenttype, frappe._dict()).setdefault(
				d.parent, frappe._dict()
			).setdefault(d.parent_item, []).append(d)

	def load_non_stock_items(self):
		"""Same logic as original report"""
		self.non_stock_items = frappe.db.sql_list(
			"""select name from tabItem
			where is_stock_item=0"""
		)

	def get_returned_invoice_items(self):
		"""Same logic as original report"""
		returned_invoices = frappe.db.sql(
			"""
			select
				si.name, si_item.item_code, si_item.stock_qty as qty, si_item.base_net_amount as base_amount, si.return_against
			from
				`tabSales Invoice` si, `tabSales Invoice Item` si_item
			where
				si.name = si_item.parent
				and si.docstatus = 1
				and si.is_return = 1
		""",
			as_dict=1,
		)

		self.returned_invoices = frappe._dict()
		for inv in returned_invoices:
			self.returned_invoices.setdefault(inv.return_against, frappe._dict()).setdefault(
				inv.item_code, []
			).append(inv)

	def get_stock_ledger_entries(self, item_code, warehouse):
		"""Same logic as original report"""
		if item_code and warehouse:
			if (item_code, warehouse) not in self.sle:
				sle = qb.DocType("Stock Ledger Entry")
				res = (
					qb.from_(sle)
					.select(
						sle.item_code,
						sle.voucher_type,
						sle.voucher_no,
						sle.voucher_detail_no,
						sle.stock_value,
						sle.warehouse,
						sle.actual_qty.as_("qty"),
					)
					.where(
						(sle.company == self.filters.company)
						& (sle.item_code == item_code)
						& (sle.warehouse == warehouse)
						& (sle.is_cancelled == 0)
					)
					.orderby(sle.item_code)
					.orderby(sle.warehouse, sle.posting_datetime, sle.creation, order=Order.desc)
					.run(as_dict=True)
				)

				self.sle[(item_code, warehouse)] = res

			return self.sle[(item_code, warehouse)]
		return []