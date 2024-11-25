import frappe
from frappe import _

def execute(filters=None):
	columns = get_columns()
	data = get_data(filters)

	return columns, data

def get_columns():
	return [
		{"label": _("Item Group"), "fieldname": "item_group", "fieldtype": "Data", "width": 120},
		{"label": _("Item Code"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 120},
		{"label": _("Item Name"), "fieldname": "item_name", "fieldtype": "Data", "width": 120},
		{"label": _("UOM"), "fieldname": "stock_uom", "fieldtype": "Link", "options": "UOM", "width": 90},
		{"label": _("Buying Price"), "fieldname": "buying_price", "fieldtype": "Currency", "width": 100,"editable":True},
		{"label": _("Selling Price"), "fieldname": "selling_price", "fieldtype": "Currency", "width": 100,"editable":True},
		{"label": _("Stock"), "fieldname": "stock_qty", "fieldtype": "Float", "width": 90},
		{"label": _("Sales UOM"), "fieldname": "sales_uom", "fieldtype": "Link", "options": "UOM", "width": 90},
		{"label": _("Tax Template"), "fieldname": "tax_template", "fieldtype": "Link", "options": "Item Tax Template", "width": 120},
		{"label": _("Conversion Factor"), "fieldname": "conversion_factor", "fieldtype": "Float", "width": 100},
		{"label": _("Valuation Rate"), "fieldname": "valuation_rate", "fieldtype": "Float", "width": 100},
	]

def get_data(filters):
    # Retrieve filters from the report
    item_group = filters.get("item_group")
    item_name = filters.get("item_name")
    brand = filters.get("brand")
    
    # Prepare filters for the frappe.get_all query
    query_filters = {"disabled": 0}
    if item_group:
        query_filters["item_group"] = item_group
    if item_name:
        query_filters["item_name"] = ["like", f"%{item_name}%"]
    if brand:
        query_filters["brand"] = brand

    # Query the Item doctype with the applied filters
    items = frappe.get_all(
        "Item",
        filters=query_filters,
        fields=["item_group", "name as item_code", "item_name", "stock_uom", "sales_uom", "brand"]
    )

    data = []
    for item in items:
        # Get current buying and selling prices from Item Price
        buying_price = get_item_price(item["item_code"], "Standard Buying")
        selling_price = get_item_price(item["item_code"], "Standard Selling")

        # Get current stock quantity
        stock_qty = get_stock_qty(item["item_code"])

        # Calculate the average valuation rate from the Bin doctype for the item
        avg_valuation_rate = frappe.db.sql("""
            SELECT AVG(valuation_rate) 
            FROM `tabBin`
            WHERE item_code = %s
        """, (item["item_code"],))[0][0] or 0  # Default to 0 if no valuation rate is found

        data.append({
            "item_group": item["item_group"],
            "item_code": item["item_code"],
            "item_name": item["item_name"],
            "stock_uom": item["stock_uom"],
            "buying_price": buying_price,
            "selling_price": selling_price,
            "stock_qty": stock_qty,
            "sales_uom": item["sales_uom"],
            "brand": item.get("brand"),
            "valuation_rate": avg_valuation_rate
        })

    return data




def get_item_price(item_code, price_list):
	price = frappe.db.get_value("Item Price", {
		"item_code": item_code,
		"price_list": price_list,
		"selling": 1 if price_list == "Standard Selling" else 0,
		"buying": 1 if price_list == "Standard Buying" else 0
	}, "price_list_rate")
	return price or 0

def get_stock_qty(item_code):
	stock_qty = frappe.db.sql("""
		SELECT SUM(actual_qty) AS stock_qty
		FROM `tabBin`
		WHERE item_code=%s
	""", item_code)
	return stock_qty[0][0] if stock_qty else 0


@frappe.whitelist()
def update_item_price(name, value):
    try:
        # Fetch the document for the specific Item Price by item_code
        item_price = frappe.get_doc("Item Price", {"item_code": name,"buying":1})

        # Update the price_list_rate field
        item_price.price_list_rate = value

        # Save the changes
        item_price.save()

        # Commit the changes to the database
        frappe.db.commit()

        return {"status": "success", "message": "Item Price updated successfully For Buying."}
    except Exception as e:
        # Return an error message if something goes wrong
        frappe.log_error(f"Error updating Item Price: {str(e)}", "Update Item Price Error")
        return {"status": "error", "message": f"Error updating Item Price: {str(e)}"}

	


@frappe.whitelist()
def update_item_price_selling(name, value):
    try:
        # Fetch the document for the specific Item Price by item_code
        item_price = frappe.get_doc("Item Price", {"item_code": name,"selling":1})
        # Update the price_list_rate field
        item_price.price_list_rate = value
        # Save the changes
        item_price.save()
        # Commit the changes to the database
        frappe.db.commit()
        return {"status": "success", "message": "Item Price updated successfully For Selling."}
    except Exception as e:
        # Return an error message if something goes wrong
        frappe.log_error(f"Error updating Item Price: {str(e)}", "Update Item Price Error")
        return {"status": "error", "message": f"Error updating Item Price: {str(e)}"}

	

	

		



