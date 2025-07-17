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



# def fetch_valuation_rate(item_code, voucher_type, voucher_name):
#     """
#     Fetches the valuation rate from the Bin doctype based on the item_code.
#     """
#     # Query Bin doctype for the valuation rate
#     valuation_rate = frappe.db.get_value(
#         "Stock Ledger Entry",
#         {
#             "item_code": item_code,
#             "voucher_type": voucher_type,
#             "voucher_no": voucher_name
#         },
#         "valuation_rate"
#     )

#     return valuation_rate or 0


# this below code works need small enchancements. 
# def fetch_valuation_rate(item_code, voucher_type, voucher_name):
#     """
#     Fetches the valuation rate from the Bin doctype based on the item_code.
#     """
#     # Query Stock Ledger Entry for the valuation rate
#     valuation_rate = frappe.db.get_value(
#         "Stock Ledger Entry",
#         {
#             "item_code": item_code,
#             "voucher_type": voucher_type,
#             "voucher_no": voucher_name
#         },
#         "valuation_rate"
#     )

#     if not valuation_rate:
#         # Log an error if valuation rate is not found
#         frappe.log_error(f"Valuation rate not found for Item: {item_code}, Voucher Type: {voucher_type}, Voucher Name: {voucher_name}", "Fetch Valuation Rate Error")
    
#     return valuation_rate or 0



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

#             # Log the valuation_rate to the Error Log
#             log_message = f"Item: {item.item_code}, Valuation Rate: {valuation_rate}"
#             frappe.log_error(message=log_message, title="Valuation Rate Log")


#             # now we have the valuation rate for each item in the invoice
#             # valuation rate refers to buying price of the item 
#             # now we need to find the selling price of each item 
#             # we can get the selling price from item.amount field
#             selling_price = item.amount

#             # now we have selling price (calculates uom, qty too) 
#             # buying price as valuation rate 
#             item_gross_profit = (selling_price) - (valuation_rate * item.stock_qty)

#             # now we have the gross profit for  each item 
#             item.custom_item_gross_profit = item_gross_profit

#             # #item.custom_item_gross_profit = (item.stock_uom_rate * item.stock_qty) - (valuation_rate * item.stock_qty)
#             # gross_profit = item.custom_item_gross_profit
#             # total_valuation += valuation_rate * item.stock_qty

#             # update the invoice level gross profit
#             total_gross_profit += item.custom_item_gross_profit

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



def fetch_valuation_rate(item_code, voucher_type, voucher_name, warehouse=None):
    """
    Fetches the valuation rate from Stock Ledger Entry for outgoing stock transactions.
    This mimics ERPNext's Gross Profit report logic.
    """
    try:
        # Get the stock ledger entry for the specific voucher (outgoing stock)
        filters = {
            "item_code": item_code,
            "voucher_type": voucher_type,
            "voucher_no": voucher_name,
            "actual_qty": ["<", 0]  # Outgoing stock (negative quantity)
        }
        
        # Add warehouse filter if provided
        if warehouse:
            filters["warehouse"] = warehouse
            
        stock_ledger_entry = frappe.db.get_value(
            "Stock Ledger Entry",
            filters,
            ["valuation_rate", "stock_value_difference"],
            as_dict=True
        )

        if stock_ledger_entry and stock_ledger_entry.valuation_rate:
            return float(stock_ledger_entry.valuation_rate)
        
        # Fallback: Get current valuation rate from Bin
        if warehouse:
            bin_valuation = frappe.db.get_value(
                "Bin", 
                {"item_code": item_code, "warehouse": warehouse}, 
                "valuation_rate"
            )
            if bin_valuation:
                return float(bin_valuation)
        
        # Final fallback: Get latest valuation rate from any Stock Ledger Entry
        latest_valuation = frappe.db.sql("""
            SELECT valuation_rate 
            FROM `tabStock Ledger Entry` 
            WHERE item_code = %s 
              AND valuation_rate > 0 
              AND is_cancelled = 0
            ORDER BY posting_date DESC, posting_time DESC, creation DESC 
            LIMIT 1
        """, (item_code,))
        
        if latest_valuation and latest_valuation[0][0]:
            return float(latest_valuation[0][0])
            
    except Exception as e:
        frappe.log_error(
            f"Error fetching valuation rate for Item: {item_code}, Voucher: {voucher_name}, Error: {str(e)}", 
            "Fetch Valuation Rate Error"
        )
    
    return 0.0


# def calculate_gross_profit(doc, method=None):
#     """
#     Calculate gross profit similar to ERPNext's Gross Profit report.
#     Handles both Sales Invoice and Sales Order.
#     """
#     total_gross_profit = 0.0
#     total_valuation = 0.0

#     for item in doc.items:
#         valuation_rate = 0.0
#         gross_profit = 0.0

#         if doc.doctype == 'Sales Invoice':
#             # Skip if item doesn't affect stock
#             if not item.item_code or not frappe.db.get_value("Item", item.item_code, "is_stock_item"):
#                 item.custom_valuation_rate = 0.0
#                 item.custom_item_gross_profit = 0.0
#                 continue
                
#             # Fetch valuation rate using the same logic as ERPNext Gross Profit report
#             valuation_rate = fetch_valuation_rate(
#                 item.item_code, 
#                 doc.doctype, 
#                 doc.name, 
#                 item.warehouse
#             )
            
#             # Set custom valuation rate field
#             item.custom_valuation_rate = valuation_rate

#             # Log the valuation_rate to the Error Log
#             log_message = f"Item: {item.item_code}, Valuation Rate: {valuation_rate}"
#             frappe.log_error(message=log_message, title="Valuation Rate Log")

#             # Calculate amounts
#             selling_price = item.amount  # Total selling amount (rate * qty)
#             buying_amount = valuation_rate * item.stock_qty  # Total buying amount
            
#             # Calculate gross profit for this item
#             item_gross_profit = selling_price - buying_amount
#             item.custom_item_gross_profit = item_gross_profit
            
#             # Accumulate totals
#             total_valuation += buying_amount
#             total_gross_profit += item_gross_profit

#         elif doc.doctype == 'Sales Order':
#             # Keep existing Sales Order functionality
#             gross_profit = item.gross_profit
#             total_valuation += item.valuation_rate * item.stock_qty
#             total_gross_profit += gross_profit

#     # Set total Gross Profit on the document
#     doc.custom_gross_profit = round(total_gross_profit, 2)

#     # Calculate Gross Profit % at the document level
#     if total_valuation > 0:
#         gross_profit_percent = (total_gross_profit / total_valuation) * 100
#         doc.custom_gross_profit_percent = round(gross_profit_percent, 2)
#     else:
#         doc.custom_gross_profit_percent = 0.00

#     # Format for display only for Sales Invoice
#     if doc.doctype == 'Sales Invoice':
#         doc.custom_gross_profit_percent = f"{doc.custom_gross_profit_percent:.2f}%"
#         doc.custom_gross_profit = f"{doc.custom_gross_profit:.2f}"


def calculate_gross_profit(doc, method=None):
    """
    Calculate gross profit similar to ERPNext's Gross Profit report.
    Handles both Sales Invoice and Sales Order.
    """
    total_gross_profit = 0.0
    total_valuation = 0.0
    total_selling_amount = 0.0

    for item in doc.items:
        valuation_rate = 0.0
        gross_profit = 0.0

        if doc.doctype == 'Sales Invoice':
            # Skip if item doesn't affect stock
            if not item.item_code or not frappe.db.get_value("Item", item.item_code, "is_stock_item"):
                item.custom_valuation_rate = 0.0
                item.custom_item_gross_profit = 0.0
                continue
                
            # Fetch valuation rate using the same logic as ERPNext Gross Profit report
            valuation_rate = fetch_valuation_rate(
                item.item_code, 
                doc.doctype, 
                doc.name, 
                item.warehouse
            )
            
            # Set custom valuation rate field
            item.custom_valuation_rate = valuation_rate

            # Log the valuation_rate to the Error Log
            log_message = f"Item: {item.item_code}, Valuation Rate: {valuation_rate}"
            frappe.log_error(message=log_message, title="Valuation Rate Log")

            # Calculate amounts
            selling_price = item.amount  # Total selling amount (rate * qty)
            buying_amount = valuation_rate * item.stock_qty  # Total buying amount
            
            # Calculate gross profit for this item
            item_gross_profit = selling_price - buying_amount
            item.custom_item_gross_profit = item_gross_profit
            
            # Accumulate totals
            total_valuation += buying_amount
            total_selling_amount += selling_price
            total_gross_profit += item_gross_profit

        elif doc.doctype == 'Sales Order':
            # Keep existing Sales Order functionality
            gross_profit = item.gross_profit
            total_valuation += item.valuation_rate * item.stock_qty
            total_gross_profit += gross_profit

    # Set total Gross Profit on the document
    doc.custom_gross_profit = round(total_gross_profit, 2)

    # Calculate Gross Profit % at the document level
    # ERPNext uses (Gross Profit / Selling Amount) * 100
    if doc.doctype == 'Sales Invoice':
        if total_selling_amount > 0:
            gross_profit_percent = (total_gross_profit / total_selling_amount) * 100
            doc.custom_gross_profit_percent = round(gross_profit_percent, 3)
        else:
            doc.custom_gross_profit_percent = 0.000
    elif doc.doctype == 'Sales Order':
        if total_valuation > 0:
            gross_profit_percent = (total_gross_profit / total_valuation) * 100
            doc.custom_gross_profit_percent = round(gross_profit_percent, 2)
        else:
            doc.custom_gross_profit_percent = 0.00

    # Format for display only for Sales Invoice
    if doc.doctype == 'Sales Invoice':
        doc.custom_gross_profit_percent = f"{doc.custom_gross_profit_percent:.3f}%"
        doc.custom_gross_profit = f"{doc.custom_gross_profit:.2f}"