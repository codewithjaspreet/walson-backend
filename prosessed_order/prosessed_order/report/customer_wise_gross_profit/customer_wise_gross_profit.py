# -*- coding: utf-8 -*-
import frappe
from frappe import _

def execute(filters=None):
    if not filters:
        filters = {}

    from_date = filters.get("from_date")
    to_date = filters.get("to_date")
    customer = filters.get("customer")

    # base mandatory conditions
    conditions = ["c.disabled = 0", "si.docstatus = 1"]

    if from_date:
        conditions.append(f"si.posting_date >= '{from_date}'")
    if to_date:
        conditions.append(f"si.posting_date <= '{to_date}'")
    if customer:
        conditions.append(f"c.name = '{customer}'")

    where_clause = " AND ".join(conditions)

    query = f"""
    WITH CustomerSalesSummary AS (
        SELECT 
            c.name AS customer_id,
            c.customer_name AS customer_display_name,
            COALESCE(addr.address_line1, '') AS address_line1,
            COALESCE(st.sales_person, 'Unassigned') AS sales_rep,

            ROUND(SUM(DISTINCT CASE
                WHEN si.is_return = 0 THEN si.grand_total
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
            END), 2) AS gross_profit

        FROM `tabCustomer` c
        LEFT JOIN `tabSales Team` st ON c.name = st.parent 
            AND st.parenttype = 'Customer'
        LEFT JOIN `tabAddress` addr ON c.name = addr.name 
            AND addr.is_primary_address = 1
        LEFT JOIN `tabSales Invoice` si ON c.name = si.customer
        LEFT JOIN `tabSales Invoice Item` sii ON si.name = sii.parent
        WHERE {where_clause}
        GROUP BY 
            c.name, 
            c.customer_name, 
            addr.address_line1,
            st.sales_person
    )

    SELECT 
        css.customer_id,
        css.customer_display_name,
        css.address_line1 AS address,
        css.sales_rep AS sales_rep,
        css.overall_sales_total,
        css.overall_buying_total,
        css.gross_profit,
        CASE 
            WHEN css.overall_sales_total > 0 
            THEN ROUND((css.gross_profit / css.overall_sales_total) * 100, 2)
            ELSE 0
        END AS gross_profit_percent
    FROM CustomerSalesSummary css
    WHERE css.overall_sales_total > 0
    ORDER BY css.overall_sales_total DESC, css.customer_display_name ASC
    LIMIT 1000
    """

    data = frappe.db.sql(query, as_dict=True)
    return get_columns(), data


def get_columns():
    return [
        {"label": _("Customer ID"), "fieldname": "customer_id", "fieldtype": "Link", "options": "Customer", "width": 120},
        {"label": _("Customer Name"), "fieldname": "customer_display_name", "fieldtype": "Data", "width": 180},
        {"label": _("Address"), "fieldname": "address", "fieldtype": "Data", "width": 200},
        {"label": _("Sales Person"), "fieldname": "sales_rep", "fieldtype": "Link", "options": "Sales Person", "width": 150},
        {"label": _("Overall Sales Total"), "fieldname": "overall_sales_total", "fieldtype": "Currency", "width": 150},
        {"label": _("Overall Buying Total"), "fieldname": "overall_buying_total", "fieldtype": "Currency", "width": 150},
        {"label": _("Gross Profit"), "fieldname": "gross_profit", "fieldtype": "Currency", "width": 150},
        {"label": _("Gross Profit %"), "fieldname": "gross_profit_percent", "fieldtype": "Percent", "width": 120},
    ]
