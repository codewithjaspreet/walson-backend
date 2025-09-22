import frappe
from erpnext.stock.doctype.batch.batch import make_batch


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
    if not doc.reference_doctype or not doc.reference_name:
        return

    item_table = None
    if doc.reference_doctype == "Stock Entry":
        item_table = frappe.get_doc("Stock Entry", doc.reference_name).items
    elif doc.reference_doctype == "Purchase Receipt":
        item_table = frappe.get_doc("Purchase Receipt", doc.reference_name).items

    if not item_table:
        return

    for idx, item in enumerate(item_table, start=1):
        if item.item_code == doc.item:
            if item.custom_expiry_date:
                doc.expiry_date = item.custom_expiry_date

            if item.custom_vendor_batch:
                # Format: {last_3_digits_of_doc.name}-{batch_no}-{idx}
                if doc.reference_doctype == "Purchase Receipt":
                    purchase_receipt = frappe.get_doc("Purchase Receipt", doc.reference_name)
                    doc_name_suffix = purchase_receipt.name[-3:] if len(purchase_receipt.name) >= 3 else purchase_receipt.name
                else:
                    doc_name_suffix = doc.name[-3:] if len(doc.name) >= 3 else doc.name
                doc.custom_vendor_batch = f"{item.custom_vendor_batch}/{doc_name_suffix}/{idx}"
            break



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



def create_item_wise_batch(doc, method=None):
    if doc.doctype in ["Purchase Receipt", "Stock Entry"]:

        if doc.doctype == "Stock Entry" and doc.stock_entry_type not in ["Manufacture", "Material Receipt", "Repack"]:
            return

        for idx, item in enumerate(doc.items, 1):
            # Check if item has batch tracking enabled
            if not frappe.db.get_value('Item', item.item_code, "has_batch_no"):
                continue

            if not frappe.db.get_value('Item', item.item_code, "create_new_batch"):
                if not item.custom_vendor_batch:
                    frappe.throw("Vendor Batch Error", f"Enter Vendor Batch on Item {item.item_code} for Batch Creation")

                if not item.custom_expiry_date:
                    frappe.throw("Expiry Date Error", f"Enter Expiry Date on Item {item.item_code} for Batch Creation")

                # Create vendor batch name with index
                vendor_batch_with_index = f"{item.custom_vendor_batch}-{idx}"

                # Get doc name suffix for batch ID
                doc_name_suffix = doc.name[-3:] if len(doc.name) >= 3 else doc.name

                # Create batch ID in format: {vendor_batch}/{doc_name_suffix}/{idx}
                batch_id = f"{item.custom_vendor_batch}/{doc_name_suffix}/{idx}"

                batch_no = make_batch(
                            frappe._dict(
                                {
                                    "item": item.item_code,
                                    "batch_id": batch_id,
                                    "expiry_date": item.custom_expiry_date,
                                    "reference_doctype": doc.doctype,
                                    "reference_name": doc.name,
                                }
                            )
                        )
                item.batch_no = batch_no

def create_batch(doc, method=None):
     if doc.doctype == "Stock Entry":

        if doc.stock_entry_type not in ["Manufacture", "Material Receipt", "Repack"]:
            return



        for idx, item in enumerate(doc.items, 1):

            if not frappe.db.get_value('Item', item.item_code, "has_batch_no"):
                continue

            if not frappe.db.get_value('Item', item.item_code, "create_new_batch"):
                if not item.custom_vendor_batch:
                    frappe.throw("Vendor Batch Error", f"Enter Vendor Batch on Item {item.item_code} for Batch Creation")

                if not item.custom_expiry_date:
                    frappe.throw("Expiry Date Error", f"Enter Expiry Date on Item {item.item_code} for Batch Creation")



                if item.custom_vendor_batch and item.custom_expiry_date:
                    # Create vendor batch name with index
                    vendor_batch_with_index = f"{item.custom_vendor_batch}-{idx}"

                    # Get doc name suffix for batch ID
                    doc_name_suffix = doc.name[-3:] if len(doc.name) >= 3 else doc.name

                    # Create batch ID in format: {vendor_batch}/{doc_name_suffix}/{idx}
                    batch_id = f"{item.custom_vendor_batch}/{doc_name_suffix}/{idx}"

                    batch_no = make_batch(
                                frappe._dict(
                                    {
                                        "item": item.item_code,
                                        "batch_id": batch_id,
                                        "expiry_date": item.custom_expiry_date,
                                        "reference_doctype": doc.doctype,
                                        "reference_name": doc.name,
                                    }
                                )
                            )

                    item.batch_no = batch_no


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





from erpnext.accounts.report.gross_profit.gross_profit import execute as run_gross_profit_report
from frappe.utils import flt
import frappe

def calculate_gross_profit(doc, method=None):
    """
    Calculates and sets:
    - custom_gross_profit
    - custom_gross_profit_percent

    For Sales Order only, using ERPNext’s Gross Profit report logic.
    """
    if doc.doctype != "Sales Order" or not doc.items:
        return

    filters = frappe._dict({
        "company": doc.company,
        "from_date": doc.transaction_date,
        "to_date": doc.transaction_date,
        "group_by": "Invoice",
        "sales_order": doc.name
    })

    try:
        columns, data = run_gross_profit_report(filters)
    except Exception as e:
        frappe.log_error(str(e), "Gross Profit Calculation Error (Sales Order)")
        return

    gross_profit_on_order = 0.0
    total_valuation_on_order = 0.0
    total_selling_on_order = 0.0

    for item in doc.items:
        valuation_rate = flt(get_sales_order_valuation_rate(item.item_code, item.warehouse))
        stock_qty = flt(item.stock_qty)
        amount = flt(item.amount)

        item_gross_profit = amount - (valuation_rate * stock_qty)

        gross_profit_on_order += item_gross_profit
        total_valuation_on_order += valuation_rate * stock_qty
        total_selling_on_order += amount

    gross_profit_percent_on_order = (
        (gross_profit_on_order / total_selling_on_order) * 100 if total_selling_on_order else 0
    )

    doc.custom_gross_profit = flt(gross_profit_on_order, 2)
    doc.custom_gross_profit_percent = flt(gross_profit_percent_on_order, 2)




def get_current_valuation_rate(item_code, company, warehouse=None):
    """
    Get the current valuation rate for an item - same as in calculate_gross_profit function.
    This is kept for compatibility but the main function now uses the report logic.
    """
    try:
        # Try to get from stock ledger entry first
        filters = {
            "item_code": item_code,
            "company": company,
            "is_cancelled": 0
        }

        if warehouse:
            filters["warehouse"] = warehouse

        # Get the latest valuation rate from Stock Ledger Entry
        sle = frappe.db.get_list("Stock Ledger Entry",
            filters=filters,
            fields=["valuation_rate"],
            order_by="posting_date desc, posting_time desc, creation desc",
            limit=1
        )

        if sle and sle[0].valuation_rate:
            return flt(sle[0].valuation_rate)

        # Fallback to get valuation rate from bin
        if warehouse:
            bin_doc = frappe.db.get_value("Bin",
                {"item_code": item_code, "warehouse": warehouse},
                "valuation_rate"
            )
            if bin_doc:
                return flt(bin_doc)

        # Final fallback to item's standard rate
        item_doc = frappe.get_doc("Item", item_code)
        return flt(item_doc.standard_rate or 0)

    except Exception as e:
        frappe.logger().error(f"Error getting valuation rate for {item_code}: {str(e)}")
        return 0.0





def update_purchase_order_workflow_state(doc, method=None):
    purchase_order = str()
    if doc.items:
        for item in doc.items:
            if item.purchase_order:
                purchase_order = item.purchase_order
                break

    if purchase_order and doc.docstatus == 1:
        frappe.db.set_value("Purchase Order",
            {
                "name":purchase_order
            },
            "workflow_state",
            doc.workflow_state,
            update_modified=False
        )


import frappe
from frappe.utils import flt
from erpnext.accounts.report.gross_profit.gross_profit import execute as run_gross_profit_report

@frappe.whitelist()
def calculate_sales_invoice_gross_profit(doc=None, method=None):
    """
    Calculate gross profit for Sales Invoice using ERPNext's built-in Gross Profit report logic.
    This ensures consistency with the Gross Profit report numbers.

    Updates:
    - custom_sales_invoice_gross_profit (Float)
    - custom_sales_invoice_gross_profit_percent (Data)

    Can be called from client-side or server-side hooks.
    """
    if isinstance(doc, str):
        doc = frappe.get_doc("Sales Invoice", doc)
    elif isinstance(doc, dict):
        doc = frappe.get_doc(doc)
    elif not doc:
        return

    if doc.doctype != "Sales Invoice" or not doc.items:
        return

    try:
        filters = frappe._dict({
            "company": doc.company,
            "from_date": doc.posting_date,
            "to_date": doc.posting_date,
            "group_by": "Invoice",
            "sales_invoice": doc.name
        })

        columns, data = run_gross_profit_report(filters)

        # Debug logging
        frappe.logger().info(f"Gross Profit Report Data for {doc.name}: {len(data)} rows")
        for row in data:
            if isinstance(row, dict) and row.get("item_code"):
                frappe.logger().info(f"Report Row: {row.get('item_code')} - GP: {row.get('gross_profit')} - GP%: {row.get('gross_profit_%')}")

        frappe.logger().info(f"Sales Invoice Items: {len(doc.items)} items")
        for item in doc.items:
            frappe.logger().info(f"SI Item: {item.item_code} - {item.item_name}")

        # Create a list-based mapping to handle duplicate item codes
        item_map = {}
        for idx, item in enumerate(doc.items):
            if item.item_code not in item_map:
                item_map[item.item_code] = []
            item_map[item.item_code].append((idx, item))

        # Additional debug logging for duplicate items
        frappe.logger().info(f"Item mapping created:")
        for item_code, items_list in item_map.items():
            frappe.logger().info(f"  {item_code}: {len(items_list)} occurrences")
            for idx, item in items_list:
                frappe.logger().info(f"    Index {idx}: Qty={item.qty}, Amount={item.amount}")

        total_gross_profit = 0.0
        total_selling = 0.0
        total_buying = 0.0

        for row in data:
            if not isinstance(row, dict) or not row.get("item_code"):
                continue

            gross_profit = flt(row.get("gross_profit"))
            buying_amount = flt(row.get("buying_amount"))
            selling_amount = flt(row.get("selling_amount"))

            total_gross_profit += gross_profit
            total_selling += selling_amount
            total_buying += buying_amount

            item = None
            item_code = row.get("item_code")
            row_qty = flt(row.get("qty", 0))
            row_amount = flt(row.get("selling_amount", 0))

            # Strategy 1: Find by item_code and quantity/amount matching
            if item_code in item_map:
                # Create a copy to iterate over safely
                items_to_check = item_map[item_code].copy()
                for idx, doc_item in items_to_check:
                    doc_qty = flt(doc_item.qty, 0)
                    doc_amount = flt(doc_item.amount, 0)
                    
                    # Use dynamic tolerance for better precision
                    tolerance_qty = max(0.01, abs(doc_qty) * 0.001)
                    tolerance_amount = max(0.01, abs(doc_amount) * 0.001)
                    
                    # Match by quantity and amount (most precise)
                    if abs(doc_qty - row_qty) < tolerance_qty and abs(doc_amount - row_amount) < tolerance_amount:
                        item = doc_item
                        # Remove this item from the original list safely
                        try:
                            item_map[item_code].remove((idx, doc_item))
                        except ValueError:
                            frappe.logger().warning(f"Could not remove item {item_code} from mapping")
                        break
                
                # If no exact match found, use the first available item
                if not item and item_map[item_code]:
                    idx, item = item_map[item_code].pop(0)

            # Strategy 2: Fallback - only if no items left in item_map
            if not item and item_code in item_map and not item_map[item_code]:
                # All items of this code have been matched, skip
                frappe.logger().warning(f"All items for {item_code} have been matched, skipping report row")
                continue

            if item:
                # Set valuation rate
                item.custom_valuation_rate = flt(row.get("valuation_rate"))
                
                # Set gross profit
                item.custom_item_gross_profit = gross_profit
                
                # Set gross profit percentage
                gross_profit_percent = flt(row.get("gross_profit_%", 0))
                item.custom_item_gross_profit_percent = gross_profit_percent

        gross_profit_percent = (total_gross_profit / total_selling) * 100 if total_selling else 0

        profit_value = flt(total_gross_profit, 2)
        percent_value = f"{round(gross_profit_percent, 3):.3f}%"

        update_data = {
            "custom_sales_invoice_gross_profit": profit_value,
            "custom_sales_invoice_gross_profit_percent": percent_value
        }

        if frappe.db.exists("Sales Invoice", doc.name):
            frappe.db.set_value("Sales Invoice", doc.name, update_data, update_modified=False)

            # Update all items, not just those with valuation_rate
            for item in doc.items:
                item_update_data = {}
                
                if hasattr(item, 'custom_valuation_rate'):
                    item_update_data["custom_valuation_rate"] = item.custom_valuation_rate
                if hasattr(item, 'custom_item_gross_profit'):
                    item_update_data["custom_item_gross_profit"] = item.custom_item_gross_profit
                if hasattr(item, 'custom_item_gross_profit_percent'):
                    item_update_data["custom_item_gross_profit_percent"] = item.custom_item_gross_profit_percent
                
                if item_update_data:
                    frappe.db.set_value("Sales Invoice Item", item.name, item_update_data, update_modified=False)
            frappe.db.commit()

        return {
            "gross_profit": profit_value,
            "gross_profit_percent": percent_value,
            "total_selling": total_selling,
            "total_buying": total_buying,
            "message": "Gross profit calculated successfully"
        }

    except Exception as e:
        error_msg = f"Error calculating gross profit for Sales Invoice {doc.name}: {str(e)}"
        frappe.log_error(error_msg, "Sales Invoice Gross Profit Error")
        return None



def get_item_valuation_rate(item_code, company, warehouse=None):
    """
    Get the valuation rate for an item.
    """
    try:
        # Try to get from stock ledger entry first
        filters = {
            "item_code": item_code,
            "company": company,
            "is_cancelled": 0
        }

        if warehouse:
            filters["warehouse"] = warehouse

        # Get the latest valuation rate from Stock Ledger Entry
        sle = frappe.db.get_list("Stock Ledger Entry",
            filters=filters,
            fields=["valuation_rate"],
            order_by="posting_date desc, posting_time desc, creation desc",
            limit=1
        )

        if sle and sle[0].valuation_rate:
            return flt(sle[0].valuation_rate)

        # Fallback to get valuation rate from bin
        if warehouse:
            bin_doc = frappe.db.get_value("Bin",
                {"item_code": item_code, "warehouse": warehouse},
                "valuation_rate"
            )
            if bin_doc:
                return flt(bin_doc)

        # Final fallback to item's standard rate
        item_doc = frappe.get_doc("Item", item_code)
        return flt(item_doc.standard_rate or 0)

    except Exception as e:
        frappe.logger().error(f"Error getting valuation rate for {item_code}: {str(e)}")
        return 0.0



def get_sales_order_valuation_rate(item_code, warehouse=None):
    """
    Get valuation rate for Sales Order:
    1. From Bin (if warehouse is provided)
    2. From 'Standard Buying' price list
    3. Else, return 0.0
    """
    try:
        # Step 1: Bin.valuation_rate
        if warehouse:
            bin_rate = frappe.db.get_value("Bin", {
                "item_code": item_code,
                "warehouse": warehouse
            }, "valuation_rate")
            if bin_rate and float(bin_rate) > 0:
                return float(bin_rate)
        # Step 2: Fixed Buying Price List: 'Standard Buying'
        buying_price = frappe.db.get_value(
            "Item Price",
            {
                "item_code": item_code,
                "buying": 1,
                "price_list": "Standard Buying"
            },
            "price_list_rate"
        )
        if buying_price and float(buying_price) > 0:
            return float(buying_price)
        # Step 3: Fallback
        return 0.0
    except Exception as e:
        frappe.log_error(f"Error getting Sales Order valuation rate for {item_code}: {str(e)}")
        return 0.0
