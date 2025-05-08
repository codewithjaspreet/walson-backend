import frappe

def before_save_quotation(doc, method):
    # Step 1: Find the warehouse of the first non-free item
    main_warehouse = None
    for item in doc.items:
        if not item.is_free_item and item.warehouse:
            main_warehouse = item.warehouse
            break

    # Step 2: Fill warehouse for free items if missing
    if main_warehouse:
        for item in doc.items:
            if item.is_free_item and not item.warehouse:
                item.warehouse = main_warehouse

    # Step 3: Sort items by item_group and then item_name alphabetically
    sorted_items = sorted(
        doc.items,
        key=lambda x: ((x.item_group or "").lower(), (x.item_name or "").lower())
    )

    # Step 4: Update sorted items and reset idx
    for idx, item in enumerate(sorted_items, start=1):
        item.idx = idx  # Important: Reset the idx correctly
    doc.items = sorted_items


from frappe.utils import now_datetime, format_datetime
from frappe.utils.pdf import get_pdf
from collections import defaultdict

@frappe.whitelist()
def get_picking_list(sales_order_ids):
    if isinstance(sales_order_ids, str):
        import json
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

        # Total Qty Units → use qty_as_per_stock_uom
        qty_units = item.get("stock_qty") or (item["qty"] * (item["conversion_factor"] or 1))
        entry["qty_units"] += qty_units

        # Total Qty Carton → if uom is Carton, use qty; else convert using CF
        if item["uom"] == "Carton":
            entry["qty_carton"] += item["qty"]
        else:
            carton_cf = get_conversion_factor(item["item_code"], "Carton")
            if carton_cf:
                entry["qty_carton"] += qty_units / carton_cf

    # Generate HTML
    html = f"""
    <h2>Picking List</h2>
    <p><b>Generated On:</b> {format_datetime(now_datetime(), "dd-MM-yyyy hh:mm a")}</p>
    <p><b>Total Sales Orders Selected:</b> {len(sales_order_ids)}</p>
    <table style="width: 100%; border-collapse: collapse;" border="1" cellpadding="5">
        <thead>
            <tr>
                <th>Item Code</th>
                <th>Item Name</th>
                <th>Item Group</th>
                <th>Total Qty Units</th>
                <th>Total Qty Carton</th>
                <th>Sales Order IDs</th>
            </tr>
        </thead>
        <tbody>
    """

    for row in data_map.values():
        html += f"""
        <tr>
            <td>{row["item_code"]}</td>
            <td>{row["item_name"]}</td>
            <td>{row["item_group"]}</td>
            <td>{round(row["qty_units"], 2)}</td>
            <td>{round(row["qty_carton"], 2)}</td>
            <td>{", ".join(sorted(row["sales_orders"]))}</td>
        </tr>
        """

    html += "</tbody></table>"

    # Return PDF properly via frappe.response
    pdf = get_pdf(html)
    frappe.response.filename = "Picking-List.pdf"
    frappe.response.filecontent = pdf
    frappe.response.type = "pdf"

def get_conversion_factor(item_code, uom):
    return frappe.db.get_value("UOM Conversion Detail", {
        "parent": item_code,
        "uom": uom
    }, "conversion_factor")
