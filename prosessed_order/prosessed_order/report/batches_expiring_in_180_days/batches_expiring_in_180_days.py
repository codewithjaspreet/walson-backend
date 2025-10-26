# Copyright (c) 2025, Prosessed and contributors
# For license information, please see license.txt

import frappe
from frappe.utils import today, getdate, add_days

def execute(filters=None):
    filters = filters or {}
    columns = [
        {"label": "Item Group", "fieldname": "item_group", "fieldtype": "Link", "options": "Item Group", "width": 150},
        {"label": "Item Code", "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 150},
        {"label": "Item Name", "fieldname": "item_name", "fieldtype": "Data", "width": 300},
        {"label": "Stock UOM", "fieldname": "stock_uom", "fieldtype": "Link", "options": "UOM", "width": 100},
        {"label": "Overall Stock (Stock UOM)", "fieldname": "overall_stock", "fieldtype": "Float", "width": 120},
        {"label": "Stock in Sales UOM", "fieldname": "stock_in_sales_uom", "fieldtype": "Float", "width": 120},
        {"label": "Sales UOM", "fieldname": "sales_uom", "fieldtype": "Link", "options": "UOM", "width": 100},
        {"label": "Batch ID", "fieldname": "batch_id", "fieldtype": "Link", "options": "Batch", "width": 150},
        {"label": "Batch Qty", "fieldname": "batch_qty", "fieldtype": "Float", "width": 120},
        {"label": "Expiry Date", "fieldname": "expiry_date", "fieldtype": "Date", "width": 120},
        {"label": "Expires In (Days)", "fieldname": "expires_in_days", "fieldtype": "Data", "width": 130},
    ]

    data = []

    # Base filter
    batch_filters = {
        "disabled": 0,
        "expiry_date": ["between", [add_days(today(), -180), add_days(today(), 180)]],
        "batch_qty": [">", 0]
    }

    # Apply user filters
    if filters.get("item_code"):
        batch_filters["item"] = filters["item_code"]

    # Fetch batches
    batches = frappe.get_all(
        "Batch",
        filters=batch_filters,
        fields=["name", "item", "batch_qty", "expiry_date"]
    )

    if not batches:
        return columns, data

    # Fetch stock bins
    bin_data = frappe.db.sql("""
        SELECT item_code, SUM(actual_qty) as total_qty
        FROM `tabBin`
        GROUP BY item_code
    """, as_dict=True)
    bin_map = {b['item_code']: b['total_qty'] for b in bin_data}

    # Fetch UOM conversions
    uom_data = frappe.db.sql("""
        SELECT parent, uom, conversion_factor
        FROM `tabUOM Conversion Detail`
    """, as_dict=True)
    uom_map = {(u['parent'], u['uom']): u['conversion_factor'] for u in uom_data}

    for b in batches:
        item = frappe.get_doc("Item", b.item)

        # Skip items not in selected group
        if filters.get("item_group") and item.item_group != filters["item_group"]:
            continue

        overall_stock = bin_map.get(item.name, 0)

        # Stock in sales UOM
        stock_in_sales_uom = overall_stock
        if item.sales_uom:
            conversion = uom_map.get((item.name, item.sales_uom), 0)
            if conversion > 0:
                stock_in_sales_uom = overall_stock / conversion

        expires_in_days_val = (b.expiry_date - getdate(today())).days

        # Color coding
        if expires_in_days_val < 0:
            expires_in_days = f'<span style="color:red;font-weight:bold">{expires_in_days_val}</span>'
        elif expires_in_days_val <= 90:
            expires_in_days = f'<span style="color:#FF6600;font-weight:bold">{expires_in_days_val}</span>'
        elif expires_in_days_val <= 180:
            expires_in_days = f'<span style="color:#FFD700;font-weight:bold">{expires_in_days_val}</span>'
        else:
            expires_in_days = str(expires_in_days_val)

        data.append({
            "item_group": item.item_group,
            "item_code": item.name,
            "item_name": item.item_name,
            "stock_uom": item.stock_uom,
            "overall_stock": overall_stock,
            "stock_in_sales_uom": stock_in_sales_uom,
            "sales_uom": item.sales_uom,
            "batch_id": b.name,
            "batch_qty": b.batch_qty,
            "expiry_date": b.expiry_date,
            "expires_in_days": expires_in_days
        })

    data.sort(key=lambda x: x["expiry_date"])
    return columns, data
