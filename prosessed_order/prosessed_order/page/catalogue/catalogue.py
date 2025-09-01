import frappe
import json
import logging

logger = logging.getLogger(__name__)

@frappe.whitelist()
def get_item_groups():
    """Return all Item Groups ordered by name."""
    try:
        item_groups = frappe.db.sql("""
            SELECT name, parent_item_group 
            FROM `tabItem Group`
            ORDER BY name ASC
        """, as_dict=True)
        return item_groups
    except Exception as e:
        frappe.log_error(f"Catalogue: get_item_groups failed: {str(e)}")
        return []

@frappe.whitelist()
def get_brands():
    """Return all Brands."""
    try:
        brands = frappe.get_all("Brand", fields=["name"], order_by="name")
        return brands
    except Exception as e:
        frappe.log_error(f"Catalogue: get_brands failed: {str(e)}")
        return []

@frappe.whitelist()
def get_price_list():
    """Return all Price Lists."""
    try:
        price_lists = frappe.get_all("Price List", fields=["name"], order_by="name")
        return price_lists
    except Exception as e:
        frappe.log_error(f"Catalogue: get_price_list failed: {str(e)}")
        return []

@frappe.whitelist()
def get_customers():
    """Return all Customers."""
    try:
        customers = frappe.get_all("Customer", fields=["name", "customer_name"], order_by="customer_name")
        return customers
    except Exception as e:
        frappe.log_error(f"Catalogue: get_customers failed: {str(e)}")
        return []

@frappe.whitelist()
def get_items(filters=None):
    """Return items grouped by item group (simple version for catalogue)."""
    try:
        if not filters:
            filters = {}
        elif isinstance(filters, str):
            filters = json.loads(filters)

        price_list = filters.get("price_list") or "Standard Selling"

        # Build conditions
        conditions = ["i.disabled = 0"]
        params = [price_list]

        if item_group_filter := filters.get("item_group"):
            lft, rgt = frappe.get_cached_value("Item Group", item_group_filter, ["lft", "rgt"])
            conditions.append("ig.lft >= %s AND ig.rgt <= %s")
            params.extend([lft, rgt])

        if filters.get("brand"):
            conditions.append("i.brand = %s")
            params.append(filters["brand"])

        if filters.get("search"):
            search = filters["search"].replace("%", "\\%")
            conditions.append("(i.item_name LIKE %s OR i.name LIKE %s)")
            params.extend([f"%{search}%", f"%{search}%"])

        condition_str = " AND ".join(conditions)

        # Limit only for screen view (not when page_length=0)
        limit = ""
        if filters.get("page_length") and int(filters.get("page_length")) > 0:
            limit = f"LIMIT {int(filters.get('page_length'))}"

        query = f"""
            SELECT
                i.name as item_code,
                i.item_name,
                i.item_group,
                i.brand,
                i.image,
                COALESCE(ip.price_list_rate, 0) as price,
                COALESCE(bin_summary.total_qty, 0) as stock_qty
            FROM `tabItem` i
            LEFT JOIN `tabItem Group` ig ON i.item_group = ig.name
            LEFT JOIN `tabItem Price` ip ON i.name = ip.item_code AND ip.price_list = %s
            LEFT JOIN (
                SELECT item_code, SUM(actual_qty) as total_qty 
                FROM `tabBin` 
                GROUP BY item_code
            ) bin_summary ON i.name = bin_summary.item_code
            WHERE {condition_str}
            ORDER BY i.item_group, i.item_name
            {limit}
        """

        items = frappe.db.sql(query, tuple(params), as_dict=True)

        # Group into tree
        grouped_items = {}
        for item in items:
            group = item.get("item_group", "Others")
            if group not in grouped_items:
                grouped_items[group] = {
                    "name": group,
                    "items": [],
                    "children": [],
                }
            grouped_items[group]["items"].append(item)

        return {"group_tree": list(grouped_items.values())}

    except Exception as e:
        frappe.log_error(f"Catalogue: get_items failed: {str(e)}")
        return {"group_tree": []}