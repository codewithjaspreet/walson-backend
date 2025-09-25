# -*- coding: utf-8 -*-
import frappe
from frappe import _

def execute(filters=None):
    if not filters:
        filters = {}

    from_date = filters.get("from_date")
    to_date = filters.get("to_date")

    conditions = ["si.docstatus = 1", "c.disabled = 0"]

    if from_date:
        conditions.append("si.posting_date >= %(from_date)s")
    if to_date:
        conditions.append("si.posting_date <= %(to_date)s")

    where_clause = " AND ".join(conditions)

    query = f"""
    WITH SalesPersonCustomers AS (
        SELECT COALESCE(st.sales_person, 'Unassigned') as sales_person,
               COUNT(DISTINCT st.parent) as customer_count
        FROM `tabCustomer` c
        LEFT JOIN `tabSales Team` st ON c.name = st.parent
            AND st.parenttype = 'Customer'
        WHERE c.disabled = 0
        GROUP BY COALESCE(st.sales_person, 'Unassigned')
    )
    SELECT
        COALESCE(st.sales_person, 'Unassigned') AS sales_person,
        COALESCE(spc.customer_count, 0) AS customer_count,
        COUNT(DISTINCT CASE WHEN si.is_return = 0 THEN si.name END) AS invoice_count,
        ROUND(SUM(DISTINCT si.grand_total), 2) AS total_invoice_value,
        ROUND(SUM(CASE
            WHEN si.is_return = 0 AND (sii.base_net_amount - CASE
                WHEN sii.incoming_rate > 0 THEN sii.stock_qty * sii.incoming_rate
                ELSE COALESCE((SELECT AVG(incoming_rate) FROM `tabStock Ledger Entry` 
                               WHERE item_code = sii.item_code 
                                 AND warehouse = sii.warehouse 
                                 AND is_cancelled = 0), 0)
            END) > -500000 
            THEN (CASE
                WHEN sii.incoming_rate > 0 THEN sii.stock_qty * sii.incoming_rate
                ELSE COALESCE((SELECT AVG(incoming_rate) FROM `tabStock Ledger Entry` 
                               WHERE item_code = sii.item_code 
                                 AND warehouse = sii.warehouse 
                                 AND is_cancelled = 0), 0)
            END)
            ELSE 0
        END), 2) AS buying_amount,
        ROUND(SUM(CASE
            WHEN si.is_return = 0 AND (sii.base_net_amount - CASE
                WHEN sii.incoming_rate > 0 THEN sii.stock_qty * sii.incoming_rate
                ELSE COALESCE((SELECT AVG(incoming_rate) FROM `tabStock Ledger Entry` 
                               WHERE item_code = sii.item_code 
                                 AND warehouse = sii.warehouse 
                                 AND is_cancelled = 0), 0)
            END) > -500000 
            THEN (sii.base_net_amount - CASE
                WHEN sii.incoming_rate > 0 THEN sii.stock_qty * sii.incoming_rate
                ELSE COALESCE((SELECT AVG(incoming_rate) FROM `tabStock Ledger Entry` 
                               WHERE item_code = sii.item_code 
                                 AND warehouse = sii.warehouse 
                                 AND is_cancelled = 0), 0)
            END)
            ELSE 0
        END), 2) AS gross_profit_value
    FROM `tabSales Invoice` si
    INNER JOIN `tabSales Invoice Item` sii ON si.name = sii.parent
    LEFT JOIN `tabSales Team` st ON si.name = st.parent
        AND st.parenttype = 'Sales Invoice'
    LEFT JOIN SalesPersonCustomers spc 
        ON COALESCE(st.sales_person, 'Unassigned') = spc.sales_person
    LEFT JOIN `tabSales Order` so ON sii.sales_order = so.name
    LEFT JOIN `tabCustomer` c ON si.customer = c.name
    WHERE {where_clause}
      AND (so.docstatus = 1 OR so.docstatus IS NULL)
    GROUP BY COALESCE(st.sales_person, 'Unassigned'), spc.customer_count
    ORDER BY CASE
                 WHEN st.sales_person IS NULL THEN 1
                 ELSE 0
             END,
             st.sales_person ASC
    LIMIT 1000
    """

    data = frappe.db.sql(query, filters, as_dict=True)

    columns = [
        {"label": _("Sales Person"), "fieldname": "sales_person", "fieldtype": "Data", "width": 200},
        {"label": _("Customer Count"), "fieldname": "customer_count", "fieldtype": "Int", "width": 150},
        {"label": _("Invoice Count"), "fieldname": "invoice_count", "fieldtype": "Int", "width": 150},
        {"label": _("Total Invoice Value"), "fieldname": "total_invoice_value", "fieldtype": "Currency", "width": 180},
        {"label": _("Buying Amount"), "fieldname": "buying_amount", "fieldtype": "Currency", "width": 180},
        {"label": _("Gross Profit Value"), "fieldname": "gross_profit_value", "fieldtype": "Currency", "width": 180},
    ]

    return columns, data
