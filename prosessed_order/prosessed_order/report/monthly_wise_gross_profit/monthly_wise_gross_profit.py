# Copyright (c) 2025, Prosessed and contributors
# For license information, please see license.txt
import frappe
from frappe import _

def execute(filters=None):
    if not filters:
        filters = {}

    month = filters.get("month")
    year = filters.get("year")

    conditions = ["si.docstatus = 1", "c.disabled = 0", "si.is_return = 0"]
    params = {}

    if year:
        conditions.append("YEAR(si.posting_date) = %(year)s")
        params["year"] = year
    if month:
        conditions.append("MONTH(si.posting_date) = %(month)s")
        params["month"] = month

    where_clause = " AND ".join(conditions)

    # check which field exists in Delivery Note Item (sales_order or against_sales_order)
    dn_meta = frappe.db.sql("DESC `tabDelivery Note Item`", as_dict=True)
    dn_fields = [d["Field"] for d in dn_meta]
    if "sales_order" in dn_fields:
        so_field = "dni.sales_order"
    else:
        so_field = "dni.against_sales_order"

    query = f"""
        WITH MonthlySalesData AS (
            SELECT 
                YEAR(si.posting_date) AS year_value,
                MONTH(si.posting_date) AS month_value,
                CONCAT(MONTHNAME(si.posting_date), ' ', YEAR(si.posting_date)) AS month_name,

                COUNT(DISTINCT CASE WHEN si.is_return = 0 THEN si.name END) AS no_of_invoices,

                -- match Gross Profit report logic: use base_net_amount
                ROUND(SUM(CASE
                    WHEN si.is_return = 0 THEN sii.base_net_amount ELSE 0 END), 2) AS overall_sales_total,

                -- buying amount calculation
                ROUND(SUM(CASE
                    WHEN si.is_return = 0 THEN (CASE
                        WHEN sii.incoming_rate > 0 THEN sii.stock_qty * sii.incoming_rate
                        ELSE COALESCE((
                            SELECT AVG(sle.valuation_rate)
                            FROM `tabStock Ledger Entry` sle
                            WHERE sle.item_code = sii.item_code 
                              AND sle.warehouse = sii.warehouse 
                              AND sle.is_cancelled = 0
                        ), 0)
                    END)
                    ELSE 0
                END), 2) AS overall_buying_total,

                -- gross profit
                ROUND(SUM(CASE
                    WHEN si.is_return = 0 THEN (sii.base_net_amount - CASE
                        WHEN sii.incoming_rate > 0 THEN sii.stock_qty * sii.incoming_rate
                        ELSE COALESCE((
                            SELECT AVG(sle.valuation_rate)
                            FROM `tabStock Ledger Entry` sle
                            WHERE sle.item_code = sii.item_code 
                              AND sle.warehouse = sii.warehouse 
                              AND sle.is_cancelled = 0
                        ), 0)
                    END)
                    ELSE 0
                END), 2) AS gross_profit

            FROM `tabSales Invoice` si
            INNER JOIN `tabSales Invoice Item` sii ON si.name = sii.parent
            LEFT JOIN `tabCustomer` c ON si.customer = c.name
            WHERE {where_clause}
            GROUP BY YEAR(si.posting_date), MONTH(si.posting_date)
        )
        SELECT 
            msd.month_name AS Months,
            msd.no_of_invoices AS No_of_Invoices,
            msd.overall_sales_total AS Overall_Sales_Total,
            msd.overall_buying_total AS Overall_Buying_Total,
            msd.gross_profit AS Gross_Profit,
            CASE 
                WHEN msd.overall_sales_total > 0 
                THEN ROUND((msd.gross_profit / msd.overall_sales_total) * 100, 2)
                ELSE 0
            END AS Gross_Profit_Percent
        FROM MonthlySalesData msd
        WHERE msd.overall_sales_total > 0
        ORDER BY msd.year_value ASC, msd.month_value ASC
    """

    data = frappe.db.sql(query, params, as_dict=True)

    columns = [
        {"label": _("Months"), "fieldname": "Months", "fieldtype": "Data", "width": 180},
        {"label": _("No of Invoices"), "fieldname": "No_of_Invoices", "fieldtype": "Int", "width": 120},
        {"label": _("Overall Sales Total"), "fieldname": "Overall_Sales_Total", "fieldtype": "Currency", "width": 150},
        {"label": _("Overall Buying Total"), "fieldname": "Overall_Buying_Total", "fieldtype": "Currency", "width": 150},
        {"label": _("Gross Profit"), "fieldname": "Gross_Profit", "fieldtype": "Currency", "width": 150},
        {"label": _("Gross Profit %"), "fieldname": "Gross_Profit_Percent", "fieldtype": "Percent", "width": 120},
    ]

    return columns, data
