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
    """
    Fetch data based on filters for item details including stock, price, and tax template.
    
    Args:
        filters (dict): A dictionary containing filter values like item_group, item_name, brand, stock_available.
    
    Returns:
        list[dict]: A list of dictionaries containing query results.
    """
    # Extract filter values
    item_group = filters.get("item_group")
    item_name = filters.get("item_name")
    brand = filters.get("brand")
    stock_available = filters.get("stock_available")

    # Initialize query filters
    query_filters = {"disabled": 0}
    if item_group:
        query_filters["item_group"] = item_group
    if item_name:
        query_filters["item_name"] = ["like", f"%{item_name}%"]
    if brand:
        query_filters["brand"] = brand

    # Determine stock condition
    stock_condition = ""
    if stock_available == "Yes":
        stock_condition = "HAVING stock_qty > 0"
    elif stock_available == "No":
        stock_condition = "HAVING stock_qty = 0"

    # Construct WHERE clause dynamically
    where_conditions = []
    values = {}
    for key, value in query_filters.items():
        if isinstance(value, list) and value[0].lower() == "like":
            where_conditions.append(f"{key} LIKE %(key_{key})s")
            values[f"key_{key}"] = value[1]
        else:
            where_conditions.append(f"{key} = %(key_{key})s")
            values[f"key_{key}"] = value

    # Combine WHERE clause
    where_clause = f"WHERE {' AND '.join(where_conditions)}" if where_conditions else ""

    # SQL query with dynamic WHERE clause and optional stock condition
    query = f"""
        SELECT 
            i.item_group,
            i.name AS item_code,
            i.item_name,
            i.stock_uom,
            i.sales_uom,
            i.brand,
            CASE 
                WHEN ip.buying = 1 THEN ip.price_list_rate
                ELSE NULL
            END AS buying_price,
            CASE 
                WHEN ip.selling = 1 THEN ip.price_list_rate
                ELSE NULL
            END AS selling_price,
            COALESCE(SUM(b.actual_qty), 0) AS stock_qty,
            it.item_tax_template AS tax_template
        FROM 
            `tabItem` i
        LEFT JOIN 
            `tabItem Price` ip
        ON 
            i.name = ip.item_code
        LEFT JOIN 
            `tabBin` b
        ON 
            i.name = b.item_code
        LEFT JOIN 
            `tabItem Tax` it
        ON 
            i.name = it.parent
        {where_clause}
        GROUP BY 
            i.item_group, 
            i.name, 
            i.item_name, 
            i.stock_uom, 
            i.sales_uom, 
            i.brand, 
            ip.buying, 
            ip.selling, 
            ip.price_list_rate
        {stock_condition};
    """

    # Execute the query
    try:
        result = frappe.db.sql(query, values, as_dict=True)
    except Exception as e:
        frappe.log_error(f"Query Execution Error: {e}", "Get Data Query")
        result = []

    # Return the query results
    return result

    

       
   

    



   


    


    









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

	

	

		



