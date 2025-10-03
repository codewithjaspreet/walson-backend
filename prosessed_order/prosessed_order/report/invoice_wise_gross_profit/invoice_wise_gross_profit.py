# -*- coding: utf-8 -*-
import frappe
from frappe import _, qb, scrub
from frappe.query_builder import Order
from frappe.utils import cint, flt, formatdate
from collections import OrderedDict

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

    # Ensure company is set - critical for buying amount calculation
    if not filters.get('company'):
        filters.company = frappe.defaults.get_user_default("Company") or frappe.get_single("Global Defaults").default_company
    
    # Set currency like ERPNext does
    filters.currency = frappe.get_cached_value("Company", filters.company, "default_currency")
    
    # CRITICAL: Set group_by to "Invoice" to trigger proper processing
    filters.group_by = "Invoice"

    # Use ERPNext's EXACT GrossProfitGenerator logic
    gross_profit_generator = InvoiceGrossProfitGenerator(filters)
    
    columns = get_columns()
    data = get_invoice_wise_data(gross_profit_generator, filters)
    
    return columns, data


def get_invoice_wise_data(gross_profit_generator, filters):
    """Extract invoice-wise data from ERPNext's processed results"""
    invoice_data = {}
    currency_precision = cint(frappe.db.get_default("currency_precision")) or 3
    
    # Process ERPNext's si_list (which has the hierarchical structure)
    for row in gross_profit_generator.si_list:
        # Skip header rows (indent = 0.0), we only want item rows (indent = 1.0)
        if not hasattr(row, 'indent') or row.indent != 1.0:
            continue
        
        # Debug: Log the row data to see what's happening
        # frappe.log_error(f"Processing row: {row.item_code}, Buying Amount: {row.buying_amount}, Parent: {row.parent_invoice}", "Debug Row Processing")
            
        invoice_id = row.parent_invoice  # This is set by ERPNext's grouping
        
        if invoice_id not in invoice_data:
            invoice_data[invoice_id] = {
                'invoice_info': {
                    'invoice_id': invoice_id,
                    'invoice_date': row.posting_date,
                    'customer_id': row.customer,
                    'customer_display_name': row.customer_name,
                    'sales_rep': 'Unassigned',
                    # 'invoice_total': 0.0,
                    'total_sales': 0.0,
                    'total_buying': 0.0,
                },
                'items': []
            }
        
        # Add item data with ERPNext's calculated values
        item_data = {
            'invoice_id': invoice_id,
            'invoice_date': row.posting_date,
            'customer_id': row.customer,
            'customer_display_name': row.customer_name,
            'sales_rep': 'Unassigned',
            # 'invoice_total': 0.0,
            'invoice_gross_profit': 0.0,
            'invoice_gross_profit_percent': 0.0,
            'item_code': row.item_code,
            'item_name': row.item_name,
            'qty': row.qty,
            'uom': getattr(row, 'stock_uom', ''),
            'rate': flt(row.base_rate, currency_precision) if hasattr(row, 'base_rate') else 0,
            'selling_amount': flt(row.base_amount, currency_precision),
            'buying_amount': flt(row.buying_amount, currency_precision),
            'valuation_rate': flt(row.buying_rate, currency_precision) if hasattr(row, 'buying_rate') else 0,
            'item_gross_profit': flt(row.gross_profit, currency_precision),
            'item_gross_profit_percent': flt(row.gross_profit_percent, currency_precision)
        }
        
        invoice_data[invoice_id]['items'].append(item_data)
        
        # Update invoice totals
        invoice_data[invoice_id]['invoice_info']['total_sales'] += flt(row.base_amount, currency_precision)
        invoice_data[invoice_id]['invoice_info']['total_buying'] += flt(row.buying_amount, currency_precision)
    
    # Get sales person and invoice totals from database
    invoices = list(invoice_data.keys())
    if invoices:
        # Get sales person data
        sales_person_data = frappe.db.sql("""
            SELECT st.parent as invoice_id, st.sales_person
            FROM `tabSales Team` st
            WHERE st.parent IN %(invoices)s
              AND st.parenttype = 'Sales Invoice'
        """, {'invoices': invoices}, as_dict=True)
        
        sales_person_map = {}
        for sp in sales_person_data:
            if sp.invoice_id not in sales_person_map:
                sales_person_map[sp.invoice_id] = sp.sales_person
        
        # Get invoice totals
        # invoice_totals = frappe.db.sql("""
        #     SELECT name as invoice_id, grand_total
        #     FROM `tabSales Invoice`
        #     WHERE name IN %(invoices)s
        # """, {'invoices': invoices}, as_dict=True)
        
        # invoice_total_map = {it.invoice_id: it.grand_total for it in invoice_totals}
        
        # Update invoice info and item data
        for invoice_id, invoice_info in invoice_data.items():
            # Calculate invoice-level gross profit
            total_sales = invoice_info['invoice_info']['total_sales']
            total_buying = invoice_info['invoice_info']['total_buying']
            invoice_gross_profit = total_sales - total_buying
            invoice_gp_percent = (invoice_gross_profit / total_sales * 100.0) if total_sales else 0.0
            
            invoice_info['invoice_info']['invoice_gross_profit'] = flt(invoice_gross_profit, currency_precision)
            invoice_info['invoice_info']['invoice_gross_profit_percent'] = flt(invoice_gp_percent, currency_precision)
            # invoice_info['invoice_info']['invoice_total'] = invoice_total_map.get(invoice_id, 0.0)
            invoice_info['invoice_info']['sales_rep'] = sales_person_map.get(invoice_id, 'Unassigned')
            
            # Update each item with invoice-level data
            for item in invoice_info['items']:
                # item['invoice_total'] = invoice_info['invoice_info']['invoice_total']
                item['invoice_gross_profit'] = invoice_info['invoice_info']['invoice_gross_profit']
                item['invoice_gross_profit_percent'] = invoice_info['invoice_info']['invoice_gross_profit_percent']
                item['sales_rep'] = invoice_info['invoice_info']['sales_rep']
    
    # Convert to flat list for output
    result = []
    for invoice_info in invoice_data.values():
        result.extend(invoice_info['items'])
    
    # Sort by invoice date desc, then invoice id, then item code
    result.sort(key=lambda x: (x['invoice_date'], x['invoice_id'], x['item_code']), reverse=True)
    
    return result


class InvoiceGrossProfitGenerator:
    """Uses EXACT same logic as ERPNext's GrossProfitGenerator"""
    
    def __init__(self, filters=None):
        self.sle = {}
        self.data = []
        self.average_buying_rate = {}
        self.filters = frappe._dict(filters)
        
        # Load data using ERPNext's exact methods
        self.load_invoice_items()
        self.get_delivery_notes()
        self.load_product_bundle()
        
        # CRITICAL: This must happen for Invoice grouping
        if self.filters.group_by == "Invoice":
            self.group_items_by_invoice()
        
        self.load_non_stock_items()
        self.get_returned_invoice_items()
        self.process()

    def process(self):
        """EXACT same processing logic as ERPNext's gross profit report"""
        self.grouped = {}
        self.grouped_data = []

        self.currency_precision = cint(frappe.db.get_default("currency_precision")) or 3
        self.float_precision = cint(frappe.db.get_default("float_precision")) or 2

        grouped_by_invoice = True if self.filters.get("group_by") == "Invoice" else False

        if grouped_by_invoice:
            buying_amount = 0
            base_amount = 0

        for row in reversed(self.si_list):
            if self.filters.get("group_by") == "Monthly":
                row.monthly = formatdate(row.posting_date, "MMM YYYY")

            if self.skip_row(row):
                continue

            row.base_amount = flt(row.base_net_amount, self.currency_precision)

            product_bundles = []
            if row.update_stock:
                product_bundles = self.product_bundles.get(row.parenttype, {}).get(row.parent, frappe._dict())
            elif row.dn_detail:
                product_bundles = self.product_bundles.get("Delivery Note", {}).get(
                    row.delivery_note, frappe._dict()
                )
                row.item_row = row.dn_detail
                # Update warehouse and base_amount from 'Packed Item' List
                if product_bundles and not row.parent:
                    # For Packed Items, row.parent_invoice will be the Bundle name
                    product_bundle = product_bundles.get(row.parent_invoice)
                    if product_bundle:
                        for packed_item in product_bundle:
                            if (
                                packed_item.get("item_code") == row.item_code
                                and packed_item.get("parent_detail_docname") == row.item_row
                            ):
                                row.warehouse = packed_item.warehouse
                                row.base_amount = packed_item.base_amount

            # get buying amount
            if row.item_code in product_bundles:
                row.buying_amount = flt(
                    self.get_buying_amount_from_product_bundle(row, product_bundles[row.item_code]),
                    self.currency_precision,
                )
            else:
                row.buying_amount = flt(self.get_buying_amount(row, row.item_code), self.currency_precision)

            # CRITICAL: This is the ERPNext invoice grouping logic
            if grouped_by_invoice and row.indent == 0.0:
                row.buying_amount = buying_amount
                row.base_amount = base_amount
                buying_amount = 0
                base_amount = 0

            # get buying rate
            if flt(row.qty):
                row.buying_rate = flt(row.buying_amount / flt(row.qty), self.float_precision)
                row.base_rate = flt(row.base_amount / flt(row.qty), self.float_precision)
            else:
                if self.is_not_invoice_row(row):
                    row.buying_rate, row.base_rate = 0.0, 0.0

            if self.is_not_invoice_row(row):
                self.update_return_invoices(row)

            # CRITICAL: Accumulate for invoice headers
            if grouped_by_invoice and row.indent == 1.0:
                buying_amount += row.buying_amount
                base_amount += row.base_amount

            # calculate gross profit
            row.gross_profit = flt(row.base_amount - row.buying_amount, self.currency_precision)
            if row.base_amount:
                row.gross_profit_percent = flt(
                    (row.gross_profit / row.base_amount) * 100.0,
                    self.currency_precision,
                )
            else:
                row.gross_profit_percent = 0.0

            # add to grouped
            self.grouped.setdefault(row.get(scrub(self.filters.group_by)), []).append(row)

        if self.grouped:
            self.get_average_rate_based_on_group_by()

    def update_return_invoices(self, row):
        """EXACT same logic as ERPNext"""
        if row.parent in self.returned_invoices and row.item_code in self.returned_invoices[row.parent]:
            returned_item_rows = self.returned_invoices[row.parent][row.item_code]
            for returned_item_row in returned_item_rows:
                # returned_items 'qty' should be stateful
                if returned_item_row.qty != 0:
                    if row.qty >= abs(returned_item_row.qty):
                        row.qty += returned_item_row.qty
                        row.base_amount += flt(returned_item_row.base_amount, self.currency_precision)
                        returned_item_row.qty = 0
                        returned_item_row.base_amount = 0
                    else:
                        row.qty = 0
                        row.base_amount = 0
                        returned_item_row.qty += row.qty
                        returned_item_row.base_amount += row.base_amount

            row.buying_amount = flt(flt(row.qty) * flt(row.buying_rate), self.currency_precision)

    def get_average_rate_based_on_group_by(self):
        """EXACT same logic as ERPNext"""
        for key in list(self.grouped):
            if self.filters.get("group_by") != "Invoice":
                for i, row in enumerate(self.grouped[key]):
                    if i == 0:
                        new_row = row
                    else:
                        new_row.qty += flt(row.qty)
                        new_row.buying_amount += flt(row.buying_amount, self.currency_precision)
                        new_row.base_amount += flt(row.base_amount, self.currency_precision)
                new_row = self.set_average_rate(new_row)
                self.grouped_data.append(new_row)

    def set_average_rate(self, new_row):
        """EXACT same logic as ERPNext"""
        self.set_average_gross_profit(new_row)
        new_row.buying_rate = (
            flt(new_row.buying_amount / new_row.qty, self.float_precision) if new_row.qty else 0
        )
        new_row.base_rate = flt(new_row.base_amount / new_row.qty, self.float_precision) if new_row.qty else 0
        return new_row

    def set_average_gross_profit(self, new_row):
        """EXACT same logic as ERPNext"""
        new_row.gross_profit = flt(new_row.base_amount - new_row.buying_amount, self.currency_precision)
        new_row.gross_profit_percent = (
            flt(((new_row.gross_profit / new_row.base_amount) * 100.0), self.currency_precision)
            if new_row.base_amount
            else 0
        )

    def is_not_invoice_row(self, row):
        """EXACT same logic as ERPNext"""
        return (self.filters.get("group_by") == "Invoice" and row.indent != 0.0) or self.filters.get(
            "group_by"
        ) != "Invoice"

    def skip_row(self, row):
        """EXACT same logic as ERPNext"""
        if self.filters.get("group_by") != "Invoice":
            if not row.get(scrub(self.filters.get("group_by", ""))):
                return True
        return False

    def group_items_by_invoice(self):
        """EXACT same logic as ERPNext - CRITICAL for invoice grouping"""
        grouped = OrderedDict()
        product_bundles = self.product_bundles.get("Sales Invoice", {})

        for row in self.si_list:
            # initialize list with a header row for each new parent
            grouped.setdefault(row.parent, [self.get_invoice_row(row)]).append(
                row.update(
                    {"indent": 1.0, "parent_invoice": row.parent, "invoice_or_item": row.item_code}
                )  # descendant rows will have indent: 1.0 or greater
            )

            # if item is a bundle, add it's components as seperate rows
            if bundled_items := product_bundles.get(row.parent, {}).get(row.item_code):
                for x in bundled_items:
                    bundle_item = self.get_bundle_item_row(row, x)
                    grouped.get(row.parent).append(bundle_item)

        self.si_list.clear()

        for items in grouped.values():
            self.si_list.extend(items)

    def get_invoice_row(self, row):
        """EXACT same logic as ERPNext"""
        return frappe._dict(
            {
                "parent_invoice": "",
                "indent": 0.0,
                "invoice_or_item": row.parent,
                "parent": None,
                "posting_date": row.posting_date,
                "posting_time": row.posting_time,
                "project": row.project,
                "update_stock": row.update_stock,
                "customer": row.customer,
                "customer_group": row.customer_group,
                "customer_name": row.customer_name,
                "item_code": None,
                "item_name": None,
                "description": None,
                "warehouse": None,
                "item_group": None,
                "brand": None,
                "dn_detail": None,
                "delivery_note": None,
                "qty": None,
                "item_row": None,
                "is_return": row.is_return,
                "cost_center": row.cost_center,
                "base_net_amount": row.invoice_base_net_total,
            }
        )

    def get_bundle_item_row(self, row, item):
        """EXACT same logic as ERPNext"""
        return frappe._dict(
            {
                "parent_invoice": row.item_code,
                "parenttype": row.parenttype,
                "indent": row.indent + 1,
                "parent": None,
                "invoice_or_item": item.item_code,
                "posting_date": row.posting_date,
                "posting_time": row.posting_time,
                "project": row.project,
                "customer": row.customer,
                "customer_group": row.customer_group,
                "customer_name": row.customer_name,
                "item_code": item.item_code,
                "item_name": item.item_name,
                "description": item.description,
                "warehouse": item.warehouse or row.warehouse,
                "update_stock": row.update_stock,
                "item_group": "",
                "brand": "",
                "dn_detail": row.dn_detail,
                "delivery_note": row.delivery_note,
                "qty": item.total_qty * -1,
                "item_row": row.item_row,
                "is_return": row.is_return,
                "cost_center": row.cost_center,
                "invoice": row.parent,
                "serial_and_batch_bundle": row.serial_and_batch_bundle,
            }
        )

    # Include ALL the remaining methods exactly as they are in ERPNext:
    def get_buying_amount_from_product_bundle(self, row, product_bundle):
        buying_amount = 0.0
        for packed_item in product_bundle:
            if packed_item.get("parent_detail_docname") == row.item_row:
                packed_item_row = row.copy()
                packed_item_row.warehouse = packed_item.warehouse
                packed_item_row.qty = packed_item.total_qty * -1
                packed_item_row.serial_and_batch_bundle = packed_item.serial_and_batch_bundle
                buying_amount += self.get_buying_amount(packed_item_row, packed_item.item_code)
        return flt(buying_amount, self.currency_precision)

    def calculate_buying_amount_from_sle(self, row, my_sle, parenttype, parent, item_row, item_code):
        for i, sle in enumerate(my_sle):
            if (
                sle.voucher_type == parenttype
                and parent == sle.voucher_no
                and sle.voucher_detail_no == item_row
            ):
                previous_stock_value = len(my_sle) > i + 1 and flt(my_sle[i + 1].stock_value) or 0.0

                if previous_stock_value:
                    return abs(previous_stock_value - flt(sle.stock_value)) * flt(row.qty) / abs(flt(sle.qty))
                else:
                    return flt(row.qty) * self.get_average_buying_rate(row, item_code)
        return 0.0

    def get_buying_amount(self, row, item_code):
        if item_code in self.non_stock_items and (row.project or row.cost_center):
            item_rate = self.get_last_purchase_rate(item_code, row)
            return flt(row.qty) * item_rate
        else:
            my_sle = self.get_stock_ledger_entries(item_code, row.warehouse)
            if (row.update_stock or row.dn_detail) and my_sle:
                parenttype = row.parenttype
                parent = getattr(row, 'invoice', None) or row.parent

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
                    return flt(row.qty) * incoming_amount
            else:
                return flt(row.qty) * self.get_average_buying_rate(row, item_code)
        return flt(row.qty) * self.get_average_buying_rate(row, item_code)

    def get_buying_amount_from_so_dn(self, sales_order, so_detail, item_code):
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
        purchase_invoice = frappe.qb.DocType("Purchase Invoice")
        purchase_invoice_item = frappe.qb.DocType("Purchase Invoice Item")
        query = (
            frappe.qb.from_(purchase_invoice_item)
            .inner_join(purchase_invoice)
            .on(purchase_invoice.name == purchase_invoice_item.parent)
            .select(purchase_invoice_item.base_rate / purchase_invoice_item.conversion_factor)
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
        """Load invoice items with your filters applied"""
        conditions = ""
        if self.filters.get("company"):
            conditions += " and `tabSales Invoice`.company = %(company)s"
        if self.filters.get("from_date"):
            conditions += " and posting_date >= %(from_date)s"
        if self.filters.get("to_date"):
            conditions += " and posting_date <= %(to_date)s"
        if self.filters.get("customer"):
            conditions += " and `tabSales Invoice`.customer = %(customer)s"
        if self.filters.get("invoice_id"):
            conditions += " and `tabSales Invoice`.name = %(invoice_id)s"

        conditions += " and (is_return = 0 or (is_return=1 and return_against is null))"

        # Sales person filter
        sales_person_join = ""
        if self.filters.get("sales_rep"):
            sales_person_join = " LEFT JOIN `tabSales Team` st ON `tabSales Invoice`.name = st.parent AND st.parenttype = 'Sales Invoice'"
            conditions += " and st.sales_person = %(sales_rep)s"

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
                `tabSales Invoice Item`.delivery_note, `tabSales Invoice Item`.stock_qty as qty,
                `tabSales Invoice Item`.base_net_rate, `tabSales Invoice Item`.base_net_amount,
                `tabSales Invoice Item`.name as "item_row", `tabSales Invoice`.is_return,
                `tabSales Invoice Item`.cost_center, `tabSales Invoice Item`.serial_and_batch_bundle,
                `tabSales Invoice Item`.stock_uom
            from
                `tabSales Invoice` inner join `tabSales Invoice Item`
                    on `tabSales Invoice Item`.parent = `tabSales Invoice`.name
                join `tabItem` item on item.name = `tabSales Invoice Item`.item_code
                {sales_person_join}
            where
                `tabSales Invoice`.docstatus=1 and `tabSales Invoice`.is_opening!='Yes' {conditions} {match_cond}
            order by
                `tabSales Invoice`.posting_date desc, `tabSales Invoice`.posting_time desc""".format(
                conditions=conditions,
                sales_person_join=sales_person_join,
                match_cond=get_match_cond("Sales Invoice"),
            ),
            self.filters,
            as_dict=1,
        )

    def get_delivery_notes(self):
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
        self.non_stock_items = frappe.db.sql_list(
            """select name from tabItem where is_stock_item=0"""
        )

    def get_returned_invoice_items(self):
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


def get_columns():
    return [
        {"label": _("Invoice ID"), "fieldname": "invoice_id", "fieldtype": "Link", "options": "Sales Invoice", "width": 120},
        {"label": _("Invoice Date"), "fieldname": "invoice_date", "fieldtype": "Date", "width": 100},
        {"label": _("Customer ID"), "fieldname": "customer_id", "fieldtype": "Link", "options": "Customer", "width": 120},
        {"label": _("Customer Name"), "fieldname": "customer_display_name", "fieldtype": "Data", "width": 180},
        {"label": _("Sales Person"), "fieldname": "sales_rep", "fieldtype": "Link", "options": "Sales Person", "width": 120},
        # {"label": _("Invoice Total"), "fieldname": "invoice_total", "fieldtype": "Currency", "width": 120},
        {"label": _("Invoice Gross Profit"), "fieldname": "invoice_gross_profit", "fieldtype": "Currency", "width": 140},
        {"label": _("Invoice GP %"), "fieldname": "invoice_gross_profit_percent", "fieldtype": "Percent", "width": 100},
        {"label": _("Item Code"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 120},
        {"label": _("Item Name"), "fieldname": "item_name", "fieldtype": "Data", "width": 150},
        {"label": _("Qty"), "fieldname": "qty", "fieldtype": "Float", "width": 80},
        {"label": _("UOM"), "fieldname": "uom", "fieldtype": "Data", "width": 80},
        {"label": _("Rate"), "fieldname": "rate", "fieldtype": "Currency", "width": 100},
        {"label": _("Selling Amount"), "fieldname": "selling_amount", "fieldtype": "Currency", "width": 120},
        {"label": _("Buying Amount"), "fieldname": "buying_amount", "fieldtype": "Currency", "width": 120},
        {"label": _("Valuation Rate"), "fieldname": "valuation_rate", "fieldtype": "Currency", "width": 120},
        {"label": _("Item Gross Profit"), "fieldname": "item_gross_profit", "fieldtype": "Currency", "width": 140},
        {"label": _("Item GP %"), "fieldname": "item_gross_profit_percent", "fieldtype": "Percent", "width": 100},
    ]