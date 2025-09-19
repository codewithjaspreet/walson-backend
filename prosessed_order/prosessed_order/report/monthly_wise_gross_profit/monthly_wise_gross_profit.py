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

    # Get all invoices in the period
    invoices = frappe.db.sql(f"""
        SELECT si.name, si.posting_date
        FROM `tabSales Invoice` si
        LEFT JOIN `tabCustomer` c ON si.customer = c.name
        WHERE {where_clause}
    """, params, as_dict=True)

    # --- Helpers ---
    def get_stock_ledger_entries(item_code, warehouse):
        return frappe.db.sql("""
            SELECT actual_qty, stock_value
            FROM `tabStock Ledger Entry`
            WHERE item_code=%s AND warehouse=%s AND is_cancelled=0
            ORDER BY posting_date ASC, posting_time ASC
        """, (item_code, warehouse), as_dict=True)

    def calculate_buying_amount_from_sle(row, sle_entries):
        if not sle_entries:
            return 0.0
        total_buying = 0.0
        for i, sle in enumerate(sle_entries):
            prev_stock_value = sle_entries[i + 1]['stock_value'] if i + 1 < len(sle_entries) else 0.0
            qty = row['stock_qty']
            sle_qty = sle['actual_qty'] or 1.0
            total_buying += abs(prev_stock_value - sle['stock_value']) * qty / abs(sle_qty)
        return total_buying

    def get_dn_buying_amount(row):
        if not row.get('sales_order') or not row.get('so_detail'):
            return 0.0

        dn_items = frappe.db.sql("""
            SELECT dni.qty, dni.rate
            FROM `tabDelivery Note Item` dni
            INNER JOIN `tabDelivery Note` dn ON dni.parent = dn.name
            WHERE dn.docstatus = 1
              AND dni.sales_order = %s
              AND dni.so_detail = %s
              AND dni.item_code = %s
        """, (row['sales_order'], row['so_detail'], row['item_code']), as_dict=True)

        total_qty = sum(d['qty'] for d in dn_items)
        if total_qty == 0:
            return 0.0

        total_amount = sum(d['qty'] * d['rate'] for d in dn_items)
        return row['stock_qty'] * (total_amount / total_qty)

    def get_buying_amount(row):
        # 1. SLE
        sle_entries = get_stock_ledger_entries(row['item_code'], row['warehouse'])
        if sle_entries:
            return calculate_buying_amount_from_sle(row, sle_entries)

        # 2. Delivery Note
        dn_amount = get_dn_buying_amount(row)
        if dn_amount > 0:
            return dn_amount

        # 3. Incoming Rate fallback
        if row.get('incoming_rate') and row['incoming_rate'] > 0:
            return row['stock_qty'] * row['incoming_rate']

        return 0.0

    # --- Month-wise aggregation ---
    monthly_data = {}
    for inv in invoices:
        month_name = inv['posting_date'].strftime("%B %Y")
        if month_name not in monthly_data:
            monthly_data[month_name] = {
                "no_of_invoices": 0,
                "overall_sales_total": 0.0,
                "overall_buying_total": 0.0,
            }

        items = frappe.db.sql(f"""
            SELECT item_code, stock_qty, base_net_amount, incoming_rate, warehouse,
                   parent, sales_order, so_detail
            FROM `tabSales Invoice Item`
            WHERE parent=%s
        """, inv['name'], as_dict=True)

        total_sales = sum(item['base_net_amount'] for item in items)
        total_buying = sum(get_buying_amount(item) for item in items)

        monthly_data[month_name]["no_of_invoices"] += 1
        monthly_data[month_name]["overall_sales_total"] += total_sales
        monthly_data[month_name]["overall_buying_total"] += total_buying

    # --- Prepare final data ---
    data = []
    for month_name, vals in sorted(monthly_data.items()):
        gross_profit = vals["overall_sales_total"] - vals["overall_buying_total"]
        gross_profit_percent = (gross_profit / vals["overall_sales_total"] * 100) if vals["overall_sales_total"] else 0
        data.append({
            "Months": month_name,
            "No_of_Invoices": vals["no_of_invoices"],
            "Overall_Sales_Total": vals["overall_sales_total"],
            "Overall_Buying_Total": vals["overall_buying_total"],
            "Gross_Profit": gross_profit,
            "Gross_Profit_Percent": round(gross_profit_percent, 2)
        })

    # --- Columns ---
    columns = [
        {"label": _("Months"), "fieldname": "Months", "fieldtype": "Data", "width": 180},
        {"label": _("No of Invoices"), "fieldname": "No_of_Invoices", "fieldtype": "Int", "width": 120},
        {"label": _("Overall Sales Total"), "fieldname": "Overall_Sales_Total", "fieldtype": "Currency", "width": 150},
        {"label": _("Overall Buying Total"), "fieldname": "Overall_Buying_Total", "fieldtype": "Currency", "width": 150},
        {"label": _("Gross Profit"), "fieldname": "Gross_Profit", "fieldtype": "Currency", "width": 150},
        {"label": _("Gross Profit %"), "fieldname": "Gross_Profit_Percent", "fieldtype": "Percent", "width": 120},
    ]

    return columns, data
