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

        if vendor_batch:
            doc.custom_vendor_batch = vendor_batch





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

        for item in doc.items:
            if not frappe.db.get_value('Item', item.item_code, "create_new_batch"):
                if not item.custom_vendor_batch:
                    frappe.throw("Vendor Batch Error", f"Enter Vendor Batch on Item {item.item_code} for Batch Creation")

                if not item.custom_expiry_date:
                    frappe.throw("Expiry Date Error", f"Enter Expiry Date on Item {item.item_code} for Batch Creation")

                batch_no = make_batch(
                            frappe._dict(
                                {
                                    "item": item.item_code,
                                    "batch_id": item.custom_vendor_batch,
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
                # if not item.custom_vendor_batch:
                #     frappe.throw("Vendor Batch Error", f"Enter Vendor Batch on Item {item.item_code} for Batch Creation")

                # if not item.custom_expiry_date:
                #     frappe.throw("Expiry Date Error", f"Enter Expiry Date on Item {item.item_code} for Batch Creation")
                if item.custom_vendor_batch and item.custom_expiry_date:
                    # Append serial number to vendor batch
                    vendor_batch_with_serial = f"{item.custom_vendor_batch}-{idx}"
                    
                    batch_no = make_batch(
                                frappe._dict(
                                    {
                                        "item": item.item_code,
                                        "batch_id": vendor_batch_with_serial,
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

        item_map = {
            (item.item_code, item.item_name): item for item in doc.items
        }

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

            item_key = (row.get("item_code"), row.get("item_name"))
            item = item_map.get(item_key)
            if item:
                item.custom_valuation_rate = flt(row.get("valuation_rate"))
                item.custom_item_gross_profit = gross_profit
                item.custom_item_gross_profit_percent = flt(row.get("gross_profit_%"))

        gross_profit_percent = (total_gross_profit / total_selling) * 100 if total_selling else 0

        profit_value = flt(total_gross_profit, 2)
        percent_value = f"{round(gross_profit_percent, 3):.3f}%"

        update_data = {
            "custom_sales_invoice_gross_profit": profit_value,
            "custom_sales_invoice_gross_profit_percent": percent_value
        }

        if frappe.db.exists("Sales Invoice", doc.name):
            frappe.db.set_value("Sales Invoice", doc.name, update_data, update_modified=False)

            for item in doc.items:
                if hasattr(item, 'custom_valuation_rate') and item.custom_valuation_rate:
                    item_update_data = {
                        "custom_valuation_rate": item.custom_valuation_rate,
                        "custom_item_gross_profit": item.custom_item_gross_profit,
                        "custom_item_gross_profit_percent": item.custom_item_gross_profit_percent
                    }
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
        # Don't re-raise the exception - let submission continue
        return None  # or some default values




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



def get_item_valuation_rate(item_code, company, warehouse=None):
    """
    Get the valuation rate for an item using multiple fallback methods.
    
    Returns the best available valuation rate or 0 if none found.
    """
    try:
        # Method 1: Get from Bin table if warehouse is specified
        if warehouse:
            bin_rate = frappe.db.get_value(
                "Bin", 
                {"item_code": item_code, "warehouse": warehouse}, 
                "valuation_rate"
            )
            if bin_rate and float(bin_rate) > 0:
                return float(bin_rate)
        
        # Method 2: Get latest incoming rate from Stock Ledger Entry
        stock_ledger_rate = frappe.db.sql("""
            SELECT incoming_rate 
            FROM `tabStock Ledger Entry` 
            WHERE item_code = %s 
                AND company = %s 
                AND incoming_rate > 0
                AND is_cancelled = 0
            ORDER BY posting_date DESC, posting_time DESC, creation DESC 
            LIMIT 1
        """, (item_code, company))
        
        if stock_ledger_rate and stock_ledger_rate[0][0]:
            return float(stock_ledger_rate[0][0])
        
        # Method 3: Get from Item's standard rate
        standard_rate = frappe.db.get_value("Item", item_code, "standard_rate")
        if standard_rate and float(standard_rate) > 0:
            return float(standard_rate)
        
        # Method 4: Get from buying price list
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
            if buying_price and float(buying_price) > 0:
                return float(buying_price)
        
        # Method 5: Get last purchase rate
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
            return float(last_purchase_rate[0][0])
        
        # If no rate found, return 0
        frappe.log_error(f"No valuation rate found for item {item_code}", "Sales Invoice Gross Profit")
        return 0.0
        
    except Exception as e:
        frappe.log_error(f"Error getting valuation rate for item {item_code}: {str(e)}", "Sales Invoice Gross Profit Error")
        return 0.0



# valuation rate calculation for sales order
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
