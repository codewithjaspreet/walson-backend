import frappe

# def before_save_quotation(doc, method):
#     # Step 1: Sort items by item_group and then item_name alphabetically
#     sorted_items = sorted(
#         doc.items,
#         key=lambda x: ((x.item_group or "").lower(), (x.item_name or "").lower())
#     )

#     # Step 2: Reset idx based on sorted order
#     for idx, item in enumerate(sorted_items, start=1):
#         item.idx = idx
#     doc.items = sorted_items

#     # Step 3: Find first item with a warehouse
#     main_warehouse = None
#     for item in doc.items:
#         if item.warehouse:
#             main_warehouse = item.warehouse
#             break

#     # Step 4: Set all items' warehouse to main_warehouse if missing
#     if main_warehouse:
#         for item in doc.items:
#             if not item.warehouse:
#                 item.warehouse = main_warehouse


# CHECK PRIORTIY ALSO FOR PRIORITY OF ITEM GROUP IF NOT PROVIDED IN ITEM GROUP THEN USE PARENT ITEM GROUP

# def before_save_quotation(doc, method):
#     def get_parent_group(item_group):
#         # Fetch the parent of the given item group
#         parent = frappe.db.get_value("Item Group", item_group, "parent_item_group") or ""
#         return parent.lower(), item_group.lower()

#     # Step 1: Sort items by parent item group, then item group, then item name
#     sorted_items = sorted(
#         doc.items,
#         key=lambda x: (
#             *get_parent_group(x.item_group or ""),
#             (x.item_name or "").lower()
#         )
#     )

#     # Step 2: Reset idx based on sorted order
#     for idx, item in enumerate(sorted_items, start=1):
#         item.idx = idx
#     doc.items = sorted_items

#     # Step 3: Find first item with a warehouse
#     main_warehouse = next((item.warehouse for item in doc.items if item.warehouse), None)

#     # Step 4: Set all items' warehouse to main_warehouse if missing
#     if main_warehouse:
#         for item in doc.items:
#             if not item.warehouse:
#                 item.warehouse = main_warehouse


def before_save_quotation(doc, method):
    def get_sorting_key(item):
        item_group = item.item_group or ""
        item_name = (item.item_name or "").lower()

        # Get item group doc and parent group
        item_group_doc = frappe.get_doc("Item Group", item_group)
        parent_group = item_group_doc.parent_item_group or ""

        # Try to fetch priority from item group or parent
        priority = item_group_doc.custom_priority_rank
        if priority is None and parent_group:
            priority = frappe.db.get_value("Item Group", parent_group, "custom_priority_rank")

        # Default priority to high value (so it appears later)
        priority = priority if priority is not None else 9999

        return (
            priority,
            parent_group.lower(),
            item_group.lower(),
            item_name
        )

    # Step 1: Sort using custom priority logic
    sorted_items = sorted(doc.items, key=get_sorting_key)

    # Step 2: Re-index items
    for idx, item in enumerate(sorted_items, start=1):
        item.idx = idx
    doc.items = sorted_items

    # Step 3: Assign default warehouse if missing
    main_warehouse = next((item.warehouse for item in doc.items if item.warehouse), None)
    if main_warehouse:
        for item in doc.items:
            if not item.warehouse:
                item.warehouse = main_warehouse

import json
from frappe.utils import now_datetime, format_datetime
from frappe.utils.xlsxutils import make_xlsx
from frappe.utils.response import build_response
from collections import defaultdict

@frappe.whitelist()
def get_picking_list(sales_order_ids):
    if isinstance(sales_order_ids, str):
        sales_order_ids = json.loads(sales_order_ids)

    data_map = defaultdict(lambda: {
        "item_code": "",
        "item_name": "",
        "item_group": "",
        "qty_units": 0,
        "qty_carton": 0,
        "sales_orders": set()
    })

    so_items = frappe.db.get_all(
        "Sales Order Item",
        filters={"parent": ["in", sales_order_ids]},
        fields=[
            "parent", "item_code", "item_name", "item_group",
            "qty", "stock_uom", "uom", "conversion_factor",
            "stock_qty"
        ]
    )

    for item in so_items:
        key = (item["item_code"], item["item_group"])
        entry = data_map[key]
        entry["item_code"] = item["item_code"]
        entry["item_name"] = item["item_name"]
        entry["item_group"] = item["item_group"]
        entry["sales_orders"].add(item["parent"])

        # Qty in units = qty_as_per_stock_uom
        qty_units = item.get("stock_qty") or (item["qty"] * (item["conversion_factor"] or 1))
        entry["qty_units"] += qty_units

        # Qty in cartons
        if item["uom"] == "Carton":
            entry["qty_carton"] += item["qty"]
        else:
            carton_cf = get_conversion_factor(item["item_code"], "Carton")
            if carton_cf:
                entry["qty_carton"] += qty_units / carton_cf

    # Sort the result by Item Group, then Item Name
    sorted_items = sorted(data_map.values(), key=lambda x: (x["item_group"], x["item_name"]))

    # Prepare Excel rows
    rows = [["Item Code", "Item Name", "Item Group", "Total Qty Units", "Total Qty Carton", "Sales Order IDs"]]
    for row in sorted_items:
        rows.append([
            row["item_code"],
            row["item_name"],
            row["item_group"],
            round(row["qty_units"], 2),
            round(row["qty_carton"], 2),
            ", ".join(sorted(row["sales_orders"]))
        ])

    # Generate XLSX
    file_name = f"Picking-List-{now_datetime().strftime('%Y-%m-%d-%H%M')}.xlsx"
    xlsx_file = make_xlsx(rows, "Picking List")

    frappe.response.filename = file_name
    frappe.response.filecontent = xlsx_file.getvalue()
    frappe.response.type = "binary"

def get_conversion_factor(item_code, uom):
    return frappe.db.get_value("UOM Conversion Detail", {
        "parent": item_code,
        "uom": uom
    }, "conversion_factor")
