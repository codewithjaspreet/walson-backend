# Copyright (c) 2025, Prosessed and contributors
# For license information, please see license.txt

import frappe
from frappe import _

def execute(filters=None):
    if not filters:
        filters = {}

    from_date = filters.get("from_date")
    to_date = filters.get("to_date")

    conditions = ["si.docstatus = 1", "(so.docstatus = 1 OR so.docstatus IS NULL)", "c.disabled = 0"]
    params = {}

    if from_date:
        conditions.append("si.posting_date >= %(from_date)s")
        params["from_date"] = from_date
    if to_date:
        conditions.append("si.posting_date <= %(to_date)s")
        params["to_date"] = to_date

    where_clause = " AND ".join(conditions)

    query = f"""
        SELECT
            COALESCE(sii.item_group, 'Unknown') AS item_group,
            ROUND(SUM(CASE
                WHEN si.is_return = 0 THEN sii.base_net_amount
                ELSE 0
            END), 2) AS overall_sales_total,
            ROUND(SUM(CASE
                WHEN si.is_return = 0 THEN (CASE
                    WHEN sii.incoming_rate > 0 THEN sii.stock_qty * sii.incoming_rate
                    ELSE COALESCE(
                        (SELECT AVG(incoming_rate) 
                         FROM `tabStock Ledger Entry` 
                         WHERE item_code = sii.item_code 
                           AND warehouse = sii.warehouse 
                           AND is_cancelled = 0), 0)
                END)
                ELSE 0
            END), 2) AS overall_buying_total,
            ROUND(SUM(CASE
                WHEN si.is_return = 0 THEN (sii.base_net_amount - CASE
                    WHEN sii.incoming_rate > 0 THEN sii.stock_qty * sii.incoming_rate
                    ELSE COALESCE(
                        (SELECT AVG(incoming_rate) 
                         FROM `tabStock Ledger Entry` 
                         WHERE item_code = sii.item_code 
                           AND warehouse = sii.warehouse 
                           AND is_cancelled = 0), 0)
                END)
                ELSE 0
            END), 2) AS gross_profit,
            ROUND(CASE 
                WHEN SUM(CASE
                    WHEN si.is_return = 0 THEN sii.base_net_amount
                    ELSE 0
                END) > 0 THEN 
                    (SUM(CASE
                        WHEN si.is_return = 0 THEN (sii.base_net_amount - CASE
                            WHEN sii.incoming_rate > 0 THEN sii.stock_qty * sii.incoming_rate
                            ELSE COALESCE(
                                (SELECT AVG(incoming_rate) 
                                 FROM `tabStock Ledger Entry` 
                                 WHERE item_code = sii.item_code 
                                   AND warehouse = sii.warehouse 
                                   AND is_cancelled = 0), 0)
                        END)
                        ELSE 0
                    END) / SUM(CASE
                        WHEN si.is_return = 0 THEN sii.base_net_amount
                        ELSE 0
                    END)) * 100
                ELSE 0
            END, 2) AS gross_profit_percentage
        FROM `tabSales Invoice` si
        INNER JOIN `tabSales Invoice Item` sii ON si.name = sii.parent
        LEFT JOIN `tabSales Order` so ON sii.sales_order = so.name
        LEFT JOIN `tabCustomer` c ON si.customer = c.name
        WHERE {where_clause}
        GROUP BY sii.item_group
        ORDER BY overall_sales_total DESC
        LIMIT 1000
    """

    data = frappe.db.sql(query, params, as_dict=True)

    columns = [
        {"label": _("Item Group"), "fieldname": "item_group", "fieldtype": "Data", "width": 200},
        {"label": _("Overall Sales Total"), "fieldname": "overall_sales_total", "fieldtype": "Currency", "width": 180},
        {"label": _("Overall Buying Total"), "fieldname": "overall_buying_total", "fieldtype": "Currency", "width": 180},
        {"label": _("Gross Profit"), "fieldname": "gross_profit", "fieldtype": "Currency", "width": 180},
        {"label": _("Gross Profit %"), "fieldname": "gross_profit_percentage", "fieldtype": "Percent", "width": 120},
    ]

    return columns, data
