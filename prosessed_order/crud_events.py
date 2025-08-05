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
        gross_profit_on_order = 0.0
        total_valuation_on_order = 0.0
        total_selling_on_order = 0.0

        for item in doc.items:
            valuation_rate = flt(item.valuation_rate)
            stock_qty = flt(item.stock_qty)
            amount = flt(item.amount)
            item_gross_profit = amount - (valuation_rate * stock_qty)
            gross_profit_on_order += item_gross_profit
            total_valuation_on_order += valuation_rate * stock_qty
            total_selling_on_order += amount

        gross_profit_percent_on_order = (
            (gross_profit_on_order / total_selling_on_order) * 100 if total_selling_on_order else 0
        )

        doc.custom_gross_profit = f"{round(gross_profit_on_order, 2):.2f}"
        doc.custom_gross_profit_percent = f"{round(gross_profit_percent_on_order, 2):.2f}%"


