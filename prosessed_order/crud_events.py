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
            if not frappe.db.get_value('Item', item.item_code, "create_new_batch") and not item.batch_no:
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
    Populates:
    - For Sales Invoice: custom fields at item + invoice level
    - For Sales Order: only custom_gross_profit and custom_gross_profit_percent at document level
    Using ERPNext’s built-in Gross Profit report logic
    """
    if doc.doctype not in ("Sales Invoice", "Sales Order") or not doc.items:
        return

    date_field = doc.posting_date if doc.doctype == "Sales Invoice" else doc.transaction_date

    filters = frappe._dict({
        "company": doc.company,
        "from_date": date_field,
        "to_date": date_field,
        "group_by": "Invoice",
    })

    if doc.doctype == 'Sales Invoice':
        filters["sales_invoice"] = doc.name
    elif doc.doctype == 'Sales Order':
        filters["sales_order"] = doc.name

    try:
        columns, data = run_gross_profit_report(filters)
    except Exception as e:
        frappe.log_error(str(e), "Gross Profit Calculation Error")
        return

    item_map = {
        (item.item_code, item.item_name): item for item in doc.items
    }

    total_gross_profit = 0.0
    total_selling = 0.0
    total_buying = 0.0

    for row in data:
        if not isinstance(row, dict):
            continue
        # Only consider item lines (not subtotal/parent lines)
        if not row.get("item_code"):
            continue

        gross_profit = flt(row.get("gross_profit"))
        buying_amount = flt(row.get("buying_amount"))
        selling_amount = flt(row.get("selling_amount"))

        total_gross_profit += gross_profit
        total_selling += selling_amount
        total_buying += buying_amount

        if doc.doctype == "Sales Invoice":
            item_key = (row.get("item_code"), row.get("item_name"))
            item = item_map.get(item_key)
            if item:
                item.custom_valuation_rate = flt(row.get("valuation_rate"))
                item.custom_item_gross_profit = gross_profit
                item.custom_item_gross_profit_percent = flt(row.get("gross_profit_%"))

    doc.custom_gross_profit = round(total_gross_profit, 2)

    if doc.doctype == "Sales Invoice":
        gross_profit_percent = (total_gross_profit / total_selling) * 100 if total_selling else 0
        doc.custom_gross_profit_percent = f"{round(gross_profit_percent, 3):.3f}%"
        doc.custom_gross_profit = f"{float(doc.custom_gross_profit):.2f}"
    
    
    elif doc.doctype == "Sales Order":
        # Manual calculation for Sales Order using current valuation rates
        total_gross_profit = 0.0
        
        for item in doc.items:
            item_code = item.item_code
            selling_amount = flt(item.amount)  # This already contains qty × rate
            
            # Get current valuation rate
            valuation_rate = get_current_valuation_rate(item_code, doc.company, item.warehouse)
            
            # Calculate buying amount (cost) - use stock_qty for proper UOM conversion
            stock_qty = flt(item.stock_qty) if hasattr(item, 'stock_qty') else flt(item.qty)
            buying_amount = flt(valuation_rate) * stock_qty
            
            # Calculate gross profit for this item
            item_gross_profit = selling_amount - buying_amount
            total_gross_profit += item_gross_profit
        
        # Use document total for percentage calculation
        order_total = flt(doc.total)
        
        # Calculate overall gross profit percentage
        gross_profit_percent = (total_gross_profit / order_total) * 100 if order_total else 0
        
        # Populate document-level fields - set as float values, not formatted strings
        doc.custom_gross_profit = round(total_gross_profit, 2)
        doc.custom_gross_profit_percent = round(gross_profit_percent, 2)




def get_current_valuation_rate(item_code, company, warehouse=None):
    """Get current valuation rate for an item"""
    try:
        # Method 1: Get from bin if warehouse is specified
        if warehouse:
            valuation_rate = frappe.db.get_value(
                "Bin", 
                {"item_code": item_code, "warehouse": warehouse}, 
                "valuation_rate"
            )
            if valuation_rate and flt(valuation_rate) > 0:
                return flt(valuation_rate)
        
        # Method 2: Get latest stock ledger entry valuation rate
        valuation_rate = frappe.db.sql("""
            SELECT incoming_rate 
            FROM `tabStock Ledger Entry` 
            WHERE item_code = %s 
                AND company = %s 
                AND incoming_rate > 0
                AND is_cancelled = 0
            ORDER BY posting_date DESC, posting_time DESC, creation DESC 
            LIMIT 1
        """, (item_code, company))
        
        if valuation_rate and valuation_rate[0][0]:
            return flt(valuation_rate[0][0])
        
        # Method 3: Get from item price (buying)
        buying_price_list = frappe.db.get_single_value("Buying Settings", "buying_price_list")
        if buying_price_list:
            buying_price = frappe.db.get_value(
                "Item Price",
                {
                    "item_code": item_code,
                    "buying": 1,
                    "price_list": buying_price_list
                },
                "price_list_rate"
            )
            
            if buying_price:
                return flt(buying_price)
        
        # Method 4: Get last purchase rate from Purchase Receipt
        last_purchase_rate = frappe.db.sql("""
            SELECT pri.rate
            FROM `tabPurchase Receipt Item` pri
            JOIN `tabPurchase Receipt` pr ON pri.parent = pr.name
            WHERE pri.item_code = %s 
                AND pr.company = %s
                AND pr.docstatus = 1
            ORDER BY pr.posting_date DESC, pr.posting_time DESC
            LIMIT 1
        """, (item_code, company))
        
        if last_purchase_rate and last_purchase_rate[0][0]:
            return flt(last_purchase_rate[0][0])
        
        # Method 5: Get standard rate from item master
        standard_rate = frappe.db.get_value("Item", item_code, "standard_rate")
        if standard_rate:
            return flt(standard_rate)
        
        # Method 6: Get any item price for this item
        any_price = frappe.db.get_value(
            "Item Price",
            {"item_code": item_code},
            "price_list_rate"
        )
        
        if any_price:
            return flt(any_price)
        
        return 0.0
        
    except Exception as e:
        frappe.log_error(f"Error getting valuation rate for {item_code}: {str(e)}", "Valuation Rate Error")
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

