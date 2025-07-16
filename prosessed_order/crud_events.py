import frappe

def on_submit_stock_entry(doc, method=None):
    if isinstance(doc, object):
        doc = doc.as_dict()

    if len(doc.get('items')):
        for item in doc.get('items'):
            if item.custom_expiry_date and item.serial_and_batch_bundle:
                batch_list = frappe.db.get_list(
                                "Serial and Batch Entry",
                                {"parent":item.serial_and_batch_bundle},
                                pluck="batch_no"
                                )

                for batch_no in batch_list:
                    if item.custom_vendor_batch:
                        frappe.db.set_value("Batch",
                            batch_no,
                            {
                                "expiry_date":item.custom_expiry_date,
                                "custom_vendor_batch":item.custom_vendor_batch
                            },
                            update_modified=False
                            )
                    else:
                        frappe.db.set_value("Batch",
                            batch_no, "expiry_date",
                            item.custom_expiry_date, update_modified=False
                            )


def before_save_batch(doc, method=None):
    if doc.reference_doctype and doc.reference_doctype == "Stock Entry":
        expiry_date, vendor_batch = frappe.db.get_value("Stock Entry Detail",
                        {"parent":doc.reference_name, "item_code":doc.item},
                        ["custom_expiry_date", "custom_vendor_batch"]
                        )

        if expiry_date:
            doc.expiry_date = expiry_date

        if vendor_batch:
            doc.custom_vendor_batch = vendor_batch

    if doc.reference_doctype and doc.reference_doctype == "Purchase Receipt":
        expiry_date, vendor_batch = frappe.db.get_value("Purchase Receipt Item",
                        {"parent":doc.reference_name, "item_code":doc.item},
                        ["custom_expiry_date", "custom_vendor_batch"]
                        )

        if expiry_date:
            doc.expiry_date = expiry_date


def update_sales_order_workflow_state(doc, method=None):
    sales_order = str()
    if doc.items:
        for item in doc.items:
            if item.sales_order:
                sales_order = item.sales_order
                break

    if sales_order and (doc.docstatus == 0 and method == "validate") or doc.docstatus == 1:
        frappe.db.set_value("Sales Order",
            {
                "name":sales_order
            },
            "workflow_state",
            doc.workflow_state,
            update_modified=False
        )
def fetch_valuation_rate(item_code, voucher_type, voucher_name):
    """
    Fetches the valuation rate from the Bin doctype based on the item_code.
    """
    # Query Bin doctype for the valuation rate
    valuation_rate = frappe.db.get_value(
        "Stock Ledger Entry",
        {
            "item_code": item_code,
            "voucher_type": voucher_type,
            "voucher_no": voucher_name
        },
        "valuation_rate"
    )

    return valuation_rate or 0


# def calculate_gross_profit(doc, method=None):
#     total_gross_profit = 0
#     total_valuation = 0

#     for item in doc.items:
#         valuation_rate = 0
#         gross_profit = 0

#         # Fetch valuation rate for the item using fetch_valuation_rate function
#         if doc.doctype == 'Sales Invoice':
#             valuation_rate = fetch_valuation_rate(item.item_code, doc.doctype, doc.name)
#             item.custom_valuation_rate = valuation_rate
#             item.custom_item_gross_profit = (item.stock_uom_rate * item.stock_qty) - (valuation_rate * item.stock_qty)
#             gross_profit = item.custom_item_gross_profit
#             total_valuation += valuation_rate * item.stock_qty

#         elif doc.doctype == 'Sales Order':
#             gross_profit = item.gross_profit
#             total_valuation += item.valuation_rate * item.stock_qty

#         # Accumulate item_gross_profit for the entire invoice
#         total_gross_profit += gross_profit

#     # Set total Gross Profit on the Sales Invoice using custom_gross_profit field
#     doc.custom_gross_profit = round(total_gross_profit, 2)

#     # Calculate Gross Profit % at the invoice level and set it in custom_gross_profit_percent field
#     if total_valuation > 0:
#         gross_profit_percent = (total_gross_profit / total_valuation) * 100
#         doc.custom_gross_profit_percent = round(gross_profit_percent, 2)
#     else:
#         doc.custom_gross_profit_percent = 0.00

#     if doc.doctype == 'Sales Invoice':
#         doc.custom_gross_profit_percent = f"{doc.custom_gross_profit_percent:.2f}%"
#         doc.custom_gross_profit = f"{doc.custom_gross_profit:.2f}"



# import frappe
# def fetch_custom_item_gross_profit(doc, method=None):
#     if doc.doctype == 'Sales Invoice':
#         # Store total gross profit for the invoice
#         total_gross_profit = 0.0
#         total_selling_amount = 0.0  # Add this to track total selling amount
        
#         # Loop through each item in the Sales Invoice
#         for item in doc.items:
#             # Use the selling price (rate) directly from the current item
#             selling_price = float(item.rate or 0.0)
            
#             # Fetch the buying price from Item Price for "Standard Buying"
#             buying_price_result = frappe.db.get_value("Item Price", 
#                 {"item_code": item.item_code, "price_list": "Standard Buying"}, 
#                 "price_list_rate")
            
#             buying_price = float(buying_price_result or 0.0)
            
#             # Get quantity
#             qty = float(item.qty or 0.0)
            
#             # Calculate the gross profit for the item
#             item_gross_profit = (selling_price - buying_price) * qty
#             item_selling_amount = selling_price * qty  # Add this
            
#             # Set the gross profit on the item
#             item.custom_item_gross_profit = item_gross_profit
            
#             # Add to totals
#             total_gross_profit += item_gross_profit
#             total_selling_amount += item_selling_amount  # Add this
        
#         # Set the total gross profit on the invoice
#         doc.custom_invoice_gross_profit = f"{total_gross_profit:.2f}"
        
#         # Calculate the gross profit percentage using total selling amount instead of doc.total
#         if total_selling_amount > 0:
#             gross_profit_percent = (total_gross_profit / total_selling_amount) * 100
#             doc.custom_invoice_gross_profit_percent = f"{gross_profit_percent:.2f}%"
#         else:
#             doc.custom_invoice_gross_profit_percent = "0.00%"




# def fetch_custom_item_gross_profit(doc, method=None):
#     if doc.doctype == 'Sales Invoice':
#         try:
#             # Store total gross profit for the invoice
#             total_gross_profit = 0.0
#             total_selling_amount = 0.0
            
#             # Loop through each item in the Sales Invoice
#             for item in doc.items:
#                 # insted of gettig selling price by considering the qty uom 
#                 # we can directly get the selling price with amount field 
#                 selling_price = float(item.amount or 0.0)

#                 # # Use the selling price (rate) directly from the current item
#                 # selling_price = float(item.rate or 0.0)
                
#                 # Fetch the buying price from Item Price for "Standard Buying"
#                 buying_price_result = frappe.db.get_value("Item Price", 
#                     {"item_code": item.item_code, "price_list": "Standard Buying"}, 
#                     "price_list_rate")
                
#                 buying_price = float(buying_price_result or 0.0)
                

#                 # # Get quantity - use stock_qty for UOM converted quantity, fallback to qty
#                 # qty = float(item.stock_qty or item.qty or 0.0)
                
#                 # # Log for debugging
#                 # frappe.logger().info(f"Item: {item.item_code}, Qty: {item.qty}, Stock Qty: {item.stock_qty}, UOM: {item.uom}, Conversion: {getattr(item, 'conversion_factor', 1)}")
                
#                 # Calculate the gross profit for the item
#                 item_gross_profit = selling_price - (buying_price * item.stock_qty)
#                 # item_gross_profit = (selling_price - buying_price) * qty
#                 item_selling_amount = selling_price
                
#                 # Set the gross profit on the item
#                 item.custom_item_gross_profit = item_gross_profit
                
#                 # Add to totals
#                 total_gross_profit += item_gross_profit
#                 total_selling_amount += item_selling_amount
            
#             # Set the total gross profit on the invoice
#             doc.custom_invoice_gross_profit = f"{total_gross_profit:.2f}"
            
#             # Calculate the gross profit percentage using total selling amount
#             if total_selling_amount > 0:
#                 gross_profit_percent = (total_gross_profit / total_selling_amount) * 100
#                 percentage_value = f"{gross_profit_percent:.3f}"  # Store as number, not string with %
#                 doc.custom_invoice_gross_profit_percent = percentage_value
                
#                 # Also force set it directly if document is saved
#                 if hasattr(doc, 'name') and doc.name:
#                     frappe.db.set_value("Sales Invoice", doc.name, "custom_invoice_gross_profit_percent", percentage_value, update_modified=False)
#                     frappe.db.commit()
                
#                 frappe.logger().info(f"Percentage calculated: {gross_profit_percent:.3f}% (set as: {percentage_value})")
#             else:
#                 doc.custom_invoice_gross_profit_percent = 0.000
#                 if hasattr(doc, 'name') and doc.name:
#                     frappe.db.set_value("Sales Invoice", doc.name, "custom_invoice_gross_profit_percent", 0.000, update_modified=False)
#                     frappe.db.commit()
            
#         except Exception as e:
#             frappe.logger().error(f"Error in fetch_custom_item_gross_profit: {str(e)}")
#             frappe.log_error(frappe.get_traceback(), "fetch_custom_item_gross_profit Error")





def fetch_custom_item_gross_profit(doc, method=None):
    if doc.doctype == 'Sales Invoice':
        try:
            # Store total gross profit for the invoice
            total_gross_profit = 0.0
            total_selling_amount = 0.0
            
            # Loop through each item in the Sales Invoice
            for item in doc.items:
                # Instead of getting selling price by considering the qty uom 
                # we can directly get the selling price with amount field 
                selling_price = float(item.amount or 0.0)
                
                # Fetch the buying price from Item Price for "Standard Buying"
                buying_price_result = frappe.db.get_value("Item Price", 
                    {"item_code": item.item_code, "price_list": "Standard Buying"}, 
                    "price_list_rate")
                
                buying_price = float(buying_price_result or 0.0)
                
                # Calculate the gross profit for the item
                item_gross_profit = selling_price - (buying_price * item.stock_qty)
                item_selling_amount = selling_price
                
                # Set the gross profit on the item
                item.custom_item_gross_profit = item_gross_profit
                
                # Calculate and set the gross profit percentage for the item
                if selling_price > 0:
                    item_gross_profit_percent = (item_gross_profit / selling_price) * 100
                    item.custom_item_gross_profit_percent = f"{item_gross_profit_percent:.3f}"
                else:
                    item.custom_item_gross_profit_percent = "0.000"
                
                # Add to totals
                total_gross_profit += item_gross_profit
                total_selling_amount += item_selling_amount
            
            # Set the total gross profit on the invoice
            doc.custom_invoice_gross_profit = f"{total_gross_profit:.2f}"
            
            # Calculate the gross profit percentage using total selling amount
            if total_selling_amount > 0:
                gross_profit_percent = (total_gross_profit / total_selling_amount) * 100
                percentage_value = f"{gross_profit_percent:.3f}"  # Store as number, not string with %
                doc.custom_invoice_gross_profit_percent = percentage_value
                
                # Also force set it directly if document is saved
                if hasattr(doc, 'name') and doc.name:
                    frappe.db.set_value("Sales Invoice", doc.name, "custom_invoice_gross_profit_percent", percentage_value, update_modified=False)
                    frappe.db.commit()
                
                frappe.logger().info(f"Percentage calculated: {gross_profit_percent:.3f}% (set as: {percentage_value})")
            else:
                doc.custom_invoice_gross_profit_percent = 0.000
                if hasattr(doc, 'name') and doc.name:
                    frappe.db.set_value("Sales Invoice", doc.name, "custom_invoice_gross_profit_percent", 0.000, update_modified=False)
                    frappe.db.commit()
            
        except Exception as e:
            frappe.logger().error(f"Error in fetch_custom_item_gross_profit: {str(e)}")
            frappe.log_error(frappe.get_traceback(), "fetch_custom_item_gross_profit Error")

