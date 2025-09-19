# -*- coding: utf-8 -*-
import frappe
from frappe import _

def execute(filters=None):
    if not filters:
        filters = {}

    from_date = filters.get("from_date")
    to_date = filters.get("to_date")
    customer = filters.get("customer")
    sales_rep = filters.get("sales_rep")
    invoice_id = filters.get("invoice_id")

    # base mandatory conditions
    conditions = ["si.docstatus = 1", "si.is_return = 0", "c.disabled = 0"]

    if from_date:
        conditions.append(f"si.posting_date >= '{from_date}'")
    if to_date:
        conditions.append(f"si.posting_date <= '{to_date}'")
    if customer:
        conditions.append(f"si.customer = '{customer}'")
    if sales_rep:
        conditions.append(f"st.sales_person = '{sales_rep}'")
    if invoice_id:
        conditions.append(f"si.name = '{invoice_id}'")

    where_clause = " AND ".join(conditions)

    query = f"""
    WITH InvoiceSummary AS (
        SELECT 
            si.name AS invoice_id,
            si.posting_date AS invoice_date,
            si.customer AS customer_id,
            c.customer_name AS customer_display_name,
            COALESCE(st.sales_person, 'Unassigned') AS sales_rep,
            si.grand_total AS invoice_total,
            SUM(sii.base_net_amount) AS net_sales,
            ROUND(SUM(
                CASE
                    WHEN si.is_return = 0 THEN (sii.base_net_amount - 
                        CASE
                            WHEN sii.incoming_rate > 0 THEN sii.stock_qty * sii.incoming_rate
                            ELSE COALESCE(
                                (SELECT AVG(incoming_rate) 
                                 FROM `tabStock Ledger Entry` 
                                 WHERE item_code = sii.item_code 
                                   AND warehouse = sii.warehouse 
                                   AND is_cancelled = 0), 0)
                        END
                    )
                    ELSE 0
                END
            ), 2) AS invoice_gross_profit,
            -- weighted gross profit percent (to match ERPNext GP report)
            ROUND(
                SUM(
                    CASE 
                        WHEN sii.base_net_amount > 0 THEN 
                            ((sii.base_net_amount - 
                                CASE
                                    WHEN sii.incoming_rate > 0 THEN sii.stock_qty * sii.incoming_rate
                                    ELSE COALESCE(
                                        (SELECT AVG(incoming_rate) 
                                         FROM `tabStock Ledger Entry` 
                                         WHERE item_code = sii.item_code 
                                           AND warehouse = sii.warehouse 
                                           AND is_cancelled = 0), 0)
                                END
                            ) / sii.base_net_amount) * 100 * sii.base_net_amount
                        ELSE 0
                    END
                ) / NULLIF(SUM(sii.base_net_amount),0), 2
            ) AS invoice_gross_profit_percent
        FROM `tabSales Invoice` si
        INNER JOIN `tabSales Invoice Item` sii ON si.name = sii.parent
        LEFT JOIN `tabSales Team` st ON si.name = st.parent AND st.parenttype = 'Sales Invoice'
        LEFT JOIN `tabCustomer` c ON si.customer = c.name
        WHERE {where_clause}
        GROUP BY si.name, si.posting_date, si.customer, c.customer_name, st.sales_person, si.grand_total
    )
    SELECT 
        ins.invoice_id,
        ins.invoice_date,
        ins.customer_id,
        ins.customer_display_name,
        ins.sales_rep,
        ins.invoice_total,
        ins.invoice_gross_profit,
        ins.invoice_gross_profit_percent,

        sii.item_code,
        sii.item_name,
        sii.stock_qty AS qty,
        sii.stock_uom AS uom,
        sii.rate,
        CASE
            WHEN sii.incoming_rate > 0 THEN sii.incoming_rate
            ELSE COALESCE(
                (SELECT AVG(incoming_rate) 
                 FROM `tabStock Ledger Entry` 
                 WHERE item_code = sii.item_code 
                   AND warehouse = sii.warehouse 
                   AND is_cancelled = 0), 0)
        END AS valuation_rate,
        CASE
            WHEN si.is_return = 0 THEN ROUND((sii.base_net_amount - 
                CASE
                    WHEN sii.incoming_rate > 0 THEN sii.stock_qty * sii.incoming_rate
                    ELSE COALESCE(
                        (SELECT AVG(incoming_rate) 
                         FROM `tabStock Ledger Entry` 
                         WHERE item_code = sii.item_code 
                           AND warehouse = sii.warehouse 
                           AND is_cancelled = 0), 0)
                END
            ), 2)
            ELSE 0
        END AS item_gross_profit,
        CASE
            WHEN sii.base_net_amount > 0 THEN ROUND(((sii.base_net_amount - 
                CASE
                    WHEN sii.incoming_rate > 0 THEN sii.stock_qty * sii.incoming_rate
                    ELSE COALESCE(
                        (SELECT AVG(incoming_rate) 
                         FROM `tabStock Ledger Entry` 
                         WHERE item_code = sii.item_code 
                           AND warehouse = sii.warehouse 
                           AND is_cancelled = 0), 0)
                END
            ) / sii.base_net_amount) * 100, 2)
            ELSE 0
        END AS item_gross_profit_percent
    FROM `tabSales Invoice` si
    INNER JOIN `tabSales Invoice Item` sii ON si.name = sii.parent
    INNER JOIN InvoiceSummary ins ON si.name = ins.invoice_id
    LEFT JOIN `tabSales Team` st ON si.name = st.parent AND st.parenttype = 'Sales Invoice'
    LEFT JOIN `tabCustomer` c ON si.customer = c.name
    LEFT JOIN `tabItem` i ON sii.item_code = i.name
    WHERE {where_clause}
    ORDER BY si.posting_date DESC, si.name, sii.item_code
    LIMIT 10000
    """

    data = frappe.db.sql(query, as_dict=True)
    return get_columns(), data


def get_columns():
    return [
        {"label": _("Invoice ID"), "fieldname": "invoice_id", "fieldtype": "Link", "options": "Sales Invoice", "width": 120},
        {"label": _("Invoice Date"), "fieldname": "invoice_date", "fieldtype": "Date", "width": 100},
        {"label": _("Customer ID"), "fieldname": "customer_id", "fieldtype": "Link", "options": "Customer", "width": 120},
        {"label": _("Customer Name"), "fieldname": "customer_display_name", "fieldtype": "Data", "width": 180},
        {"label": _("Sales Person"), "fieldname": "sales_rep", "fieldtype": "Link", "options": "Sales Person", "width": 120},
        {"label": _("Invoice Total"), "fieldname": "invoice_total", "fieldtype": "Currency", "width": 120},
        {"label": _("Invoice Gross Profit"), "fieldname": "invoice_gross_profit", "fieldtype": "Currency", "width": 140},
        {"label": _("Invoice GP %"), "fieldname": "invoice_gross_profit_percent", "fieldtype": "Percent", "width": 100},
        {"label": _("Item Code"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 120},
        {"label": _("Item Name"), "fieldname": "item_name", "fieldtype": "Data", "width": 150},
        {"label": _("Qty"), "fieldname": "qty", "fieldtype": "Float", "width": 80},
        {"label": _("UOM"), "fieldname": "uom", "fieldtype": "Data", "width": 80},
        {"label": _("Rate"), "fieldname": "rate", "fieldtype": "Currency", "width": 100},
        {"label": _("Valuation Rate"), "fieldname": "valuation_rate", "fieldtype": "Currency", "width": 120},
        {"label": _("Item Gross Profit"), "fieldname": "item_gross_profit", "fieldtype": "Currency", "width": 140},
        {"label": _("Item GP %"), "fieldname": "item_gross_profit_percent", "fieldtype": "Percent", "width": 100},
    ]
