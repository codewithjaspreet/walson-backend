import frappe
from frappe import _

def execute(filters=None):



	columns = get_columns()
	data = get_data(filters)

	return columns, data

# def get_columns():
# 	return [
# 		{"label": _("Item Group"), "fieldname": "item_group", "fieldtype": "Data", "width": 120},
# 		{"label": _("Item Code"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 120},
# 		{"label": _("Item Name"), "fieldname": "item_name", "fieldtype": "Data", "width": 120},
# 		{"label": _("UOM"), "fieldname": "stock_uom", "fieldtype": "Link", "options": "UOM", "width": 90},
# 		{"label": _("Buying Price"), "fieldname": "buying_price", "fieldtype": "Currency", "width": 100,"editable":True},
# 		{"label": _("Selling Price"), "fieldname": "selling_price", "fieldtype": "Currency", "width": 100,"editable":True},
# 		{"label": _("Stock"), "fieldname": "stock_qty", "fieldtype": "Float", "width": 90},
# 		{"label": _("Sales UOM"), "fieldname": "sales_uom", "fieldtype": "Link", "options": "UOM", "width": 90},
# 		{"label": _("Tax Template"), "fieldname": "tax_template", "fieldtype": "Link", "options": "Item Tax Template", "width": 120},
# 		{"label": _("Conversion Factor"), "fieldname": "conversion_factor", "fieldtype": "Float", "width": 100},
# 		{"label": _("Valuation Rate"), "fieldname": "valuation_rate", "fieldtype": "Float", "width": 100},
# 	]

def get_columns():
    return [
        {"label": _("Item Group"), "fieldname": "item_group", "fieldtype": "Data", "width": 120},
        {"label": _("Item Code"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 120},
        {"label": _("Item Name"), "fieldname": "item_name", "fieldtype": "Data", "width": 300},
        {"label": _("UOM"), "fieldname": "stock_uom", "fieldtype": "Link", "options": "UOM", "width": 90},
        {"label": _("Valuation Rate"), "fieldname": "valuation_rate", "fieldtype": "Float", "width": 100},
        {"label": _("Buying Price"), "fieldname": "buying_price", "fieldtype": "Currency", "width": 100, "editable": True},
        {"label": _("Selling Price"), "fieldname": "selling_price", "fieldtype": "Currency", "width": 100, "editable": True},
        {"label": _("Stock"), "fieldname": "stock_qty", "fieldtype": "Float", "width": 90},
        {"label": _("Stock (Sales UOM)"), "fieldname": "stock_qty_in_sales_uom", "fieldtype": "Float", "width": 120},  # ✅ new field
        {"label": _("Sales UOM"), "fieldname": "sales_uom", "fieldtype": "Link", "options": "UOM", "width": 90},
        {"label": _("Tax Template"), "fieldname": "tax_template", "fieldtype": "Link", "options": "Item Tax Template", "width": 120},
        {"label": _("Conversion Factor"), "fieldname": "conversion_factor", "fieldtype": "Float", "width": 100},
    ]





# def get_data(filters):
#     # Extract filter values
#     item_group = filters.get("item_group")
#     item_name = filters.get("item_name")
#     brand = filters.get("brand")
#     stock_available = filters.get("stock_available")

#     # Initialize the where clause and values
#     conditions = []
#     values = {}

#     if item_group:
#         conditions.append("i.item_group = %(item_group)s")
#         values["item_group"] = item_group
#     if item_name:
#         conditions.append("i.item_name LIKE %(item_name)s")
#         values["item_name"] = f"%{item_name}%"
#     if brand:
#         conditions.append("i.brand = %(brand)s")
#         values["brand"] = brand
#     if stock_available:
#         conditions.append("b.actual_qty > 0")

#     # Combine conditions into the where clause
#     where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

#     # Construct SQL query
#     query = f"""
#         SELECT
#             i.item_group,
#             i.name AS item_code,
#             i.item_name AS item_name,
#             i.stock_uom,
#             i.sales_uom,
#             i.brand,
#             CASE
#                 WHEN ip.buying = 1 THEN ip.price_list_rate
#                 ELSE NULL
#             END AS buying_price,
#             CASE
#                 WHEN ip.selling = 1 THEN ip.price_list_rate
#                 ELSE NULL
#             END AS selling_price,
#             COALESCE(SUM(b.actual_qty), 0) AS stock_qty,
#             COALESCE(AVG(b.actual_qty), 0) AS valuation_rate,
#             it.item_tax_template AS tax_template,
#             iu.conversion_factor,
#             iu.uom
#         FROM
#             `tabItem` i
#         LEFT JOIN
#             `tabItem Price` ip
#             ON i.name = ip.item_code
#         LEFT JOIN
#             `tabBin` b
#             ON i.name = b.item_code
#         LEFT JOIN
#             `tabItem Tax` it
#             ON i.name = it.parent
#         LEFT JOIN
#             `tabUOM Conversion Detail` iu
#             ON i.name = iu.parent
#         {where_clause}
#         GROUP BY
#             i.item_group,
#             i.name,
#             i.item_name,
#             i.stock_uom,
#             i.sales_uom,
#             i.brand,
#             ip.buying,
#             ip.selling,
#             ip.price_list_rate,
#             iu.conversion_factor,
#             iu.uom,
#             it.item_tax_template;
#     """


#     # Execute SQL query
#     data = frappe.db.sql(query, values, as_dict=True)

#     # Process results to merge duplicate entries
#     result = {}
#     for item in data:
#         item_code = item['item_code']
#         if item_code not in result:
#             result[item_code] = item
#         else:
#             # Merge values from the duplicate record
#             for key in ['buying_price', 'selling_price']:
#                 if result[item_code][key] is None:
#                     result[item_code][key] = item[key]

#     # Convert back to list
#     filtered_data = list(result.values())

#     # Return the processed query results
#     return filtered_data






# def get_data(filters):
#     item_group = filters.get("item_group")
#     item_name = filters.get("item_name")
#     brand = filters.get("brand")
#     stock_available = filters.get("stock_available")

#     conditions = ["i.disabled = 0"]  # ✅ Only enabled items
#     values = {}

#     if item_group:
#         conditions.append("i.item_group = %(item_group)s")
#         values["item_group"] = item_group
#     if item_name:
#         conditions.append("i.item_name LIKE %(item_name)s")
#         values["item_name"] = f"%{item_name}%"
#     if brand:
#         conditions.append("i.brand = %(brand)s")
#         values["brand"] = brand
#     if stock_available:
#         conditions.append("b.actual_qty > 0")

#     where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

#     query = f"""
#         SELECT
#             i.item_group,
#             i.name AS item_code,
#             i.item_name AS item_name,
#             i.stock_uom,
#             i.sales_uom,
#             i.brand,
#             CASE
#                 WHEN ip.buying = 1 THEN ip.price_list_rate
#                 ELSE NULL
#             END AS buying_price,
#             CASE
#                 WHEN ip.selling = 1 THEN ip.price_list_rate
#                 ELSE NULL
#             END AS selling_price,
#             COALESCE(SUM(b.actual_qty), 0) AS stock_qty,
#             COALESCE(SUM(b.actual_qty) / NULLIF(iu.conversion_factor, 0), 0) AS stock_qty_in_sales_uom, -- ✅ Converted stock
#             COALESCE(AVG(b.valuation_rate), 0) AS valuation_rate,
#             it.item_tax_template AS tax_template,
#             iu.conversion_factor
#         FROM
#             `tabItem` i
#         LEFT JOIN
#             `tabItem Price` ip ON i.name = ip.item_code
#         LEFT JOIN
#             `tabBin` b ON i.name = b.item_code
#         LEFT JOIN
#             `tabItem Tax` it ON i.name = it.parent
#         LEFT JOIN
#             `tabUOM Conversion Detail` iu
#                 ON i.name = iu.parent AND iu.uom = i.sales_uom -- ✅ Only match sales_uom
#         {where_clause}
#         GROUP BY
#             i.item_group,
#             i.name,
#             i.item_name,
#             i.stock_uom,
#             i.sales_uom,
#             i.brand,
#             ip.buying,
#             ip.selling,
#             ip.price_list_rate,
#             iu.conversion_factor,
#             it.item_tax_template
#     """

#     return frappe.db.sql(query, values, as_dict=True)


#this is newly added


def get_data(filters):
    item_group = filters.get("item_group")
    item_name = filters.get("item_name")
    brand = filters.get("brand")
    stock_available = filters.get("stock_available")

    conditions = ["i.disabled = 0"]
    values = {}

    if item_group:
        conditions.append("i.item_group = %(item_group)s")
        values["item_group"] = item_group
    if item_name:
        conditions.append("i.item_name LIKE %(item_name)s")
        values["item_name"] = f"%{item_name}%"
    if brand:
        conditions.append("i.brand = %(brand)s")
        values["brand"] = brand
    if stock_available:
        conditions.append("b.actual_qty > 0")

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    # query = f"""
    #     SELECT
    #         i.item_group,
    #         i.name AS item_code,
    #         i.item_name,
    #         i.stock_uom,
    #         i.sales_uom,
    #         i.brand,

    #         -- ✅ Get latest buying price
    #         MAX(CASE WHEN ip.buying = 1 THEN ip.price_list_rate ELSE NULL END) AS buying_price,

    #         -- ✅ Get latest selling price
    #         MAX(CASE WHEN ip.selling = 1 THEN ip.price_list_rate ELSE NULL END) AS selling_price,

    #         COALESCE(SUM(b.actual_qty), 0) AS stock_qty,

    #         COALESCE(SUM(b.actual_qty) / NULLIF(iu.conversion_factor, 0), 0) AS stock_qty_in_sales_uom,

    #         COALESCE(AVG(b.valuation_rate), 0) AS valuation_rate,
    #         it.item_tax_template AS tax_template,
    #         iu.conversion_factor

    #     FROM `tabItem` i
    #     LEFT JOIN `tabItem Price` ip ON i.name = ip.item_code
    #     LEFT JOIN `tabBin` b ON i.name = b.item_code
    #     LEFT JOIN `tabItem Tax` it ON i.name = it.parent
    #     LEFT JOIN `tabUOM Conversion Detail` iu ON i.name = iu.parent AND iu.uom = i.sales_uom

    #     {where_clause}

    #     GROUP BY
    #         i.item_group,
    #         i.name,
    #         i.item_name,
    #         i.stock_uom,
    #         i.sales_uom,
    #         i.brand,
    #         it.item_tax_template,
    #         iu.conversion_factor
    # """
    query = f"""
    SELECT
        i.item_group,
        i.name AS item_code,
        i.item_name,
        i.stock_uom,
        i.sales_uom,
        i.brand,

        -- ✅ Get latest buying price
        (SELECT price_list_rate FROM `tabItem Price`
         WHERE item_code = i.name AND buying = 1
         ORDER BY modified DESC LIMIT 1) AS buying_price,

        -- ✅ Get latest selling price
        (SELECT price_list_rate FROM `tabItem Price`
         WHERE item_code = i.name AND selling = 1
         ORDER BY modified DESC LIMIT 1) AS selling_price,

        -- ✅ Stock quantities from Bin
        COALESCE(SUM(b.actual_qty), 0) AS stock_qty,
        COALESCE(SUM(b.actual_qty) / NULLIF(iu.conversion_factor, 0), 0) AS stock_qty_in_sales_uom,

        -- ✅ Valuation
        COALESCE(AVG(b.valuation_rate), 0) AS valuation_rate,

        it.item_tax_template AS tax_template,
        iu.conversion_factor

    FROM `tabItem` i
    LEFT JOIN `tabBin` b ON i.name = b.item_code
    LEFT JOIN `tabItem Tax` it ON i.name = it.parent
    LEFT JOIN `tabUOM Conversion Detail` iu ON i.name = iu.parent AND iu.uom = i.sales_uom

    {where_clause}

    GROUP BY
        i.item_group,
        i.name,
        i.item_name,
        i.stock_uom,
        i.sales_uom,
        i.brand,
        it.item_tax_template,
        iu.conversion_factor
    """


    return frappe.db.sql(query, values, as_dict=True)


















@frappe.whitelist()
def update_item_price(name, value, price_list="Standard Buying"):
    try:
        # Check if the item price exists for the given item_code and buying flag
        item_price = frappe.get_all(
            "Item Price",
            filters={"item_code": name, "buying": 1, "price_list": price_list},
            fields=["name"]
        )

        if item_price:
            # Fetch the document for the existing Item Price
            item_price_doc = frappe.get_doc("Item Price", item_price[0]["name"])

            # Update the price_list_rate field
            item_price_doc.price_list_rate = value

            # Save the changes
            item_price_doc.save()
            message = "Item Price updated successfully for Buying."
        else:
            # Create a new Item Price record if none exists
            item_price_doc = frappe.get_doc({
                "doctype": "Item Price",
                "item_code": name,
                "price_list_rate": value,
                "price_list": price_list,
                "buying": 1,
                "selling": 0
            })

            # Insert the new record
            item_price_doc.insert()
            message = "Item Price created successfully for Buying."

        # Commit the changes to the database
        frappe.db.commit()

        return {"status": "success", "message": message}
    except Exception as e:
        # Log and return an error message if something goes wrong
        frappe.log_error(f"Error updating or creating Item Price: {str(e)}", "Update or Create Item Price Error")
        frappe.throw(f"Error updating or creating Item Price: {str(e)}")



@frappe.whitelist()
def update_item_price_selling(name, value, price_list="Standard Selling"):
    try:
        # Check if the item price exists for the given item_code and selling flag
        item_price = frappe.get_all(
            "Item Price",
            filters={"item_code": name, "selling": 1, "price_list": price_list},
            fields=["name"]
        )

        if item_price:
            # Fetch and update the existing Item Price document
            item_price_doc = frappe.get_doc("Item Price", item_price[0]["name"])
            item_price_doc.price_list_rate = value
            item_price_doc.save()
            message = "Item Price updated successfully for Selling."
        else:
            # Create and insert a new Item Price record
            frappe.get_doc({
                "doctype": "Item Price",
                "item_code": name,
                "price_list_rate": value,
                "price_list": price_list,
                "buying": 0,
                "selling": 1
            }).insert()
            message = "Item Price created successfully for Selling."

        # Commit the changes to the database
        frappe.db.commit()

        return {"status": "success", "message": message}
    except Exception as e:
        # Log and return an error message if something goes wrong
        frappe.log_error(f"Error updating or creating Item Price: {str(e)}", "Update or Create Item Price Error")
        frappe.throw(f"Error updating or creating Item Price: {str(e)}")





