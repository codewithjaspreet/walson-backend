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




# def before_save_batch(doc, method=None):
#     if doc.reference_doctype and doc.reference_doctype == "Purchase Receipt":
#         expiry_date, vendor_batch = frappe.db.get_value("Purchase Receipt Item",
#                         {"parent":doc.reference_name, "item_code":doc.item},
#                         ["custom_expiry_date", "custom_vendor_batch"]
#                         )

#         if expiry_date:
#             doc.expiry_date = expiry_date

#         if vendor_batch:
#             doc.custom_vendor_batch = vendor_batch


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


def calculate_gross_profit(doc, method=None):

    total_gross_profit = 0
    total_valuation = 0

    for item in doc.items:
        valuation_rate = 0
        gross_profit = 0

        # Fetch valuation rate for the item using fetch_valuation_rate function
        if doc.doctype == 'Sales Invoice':
            valuation_rate = fetch_valuation_rate(item.item_code, doc.doctype, doc.name)
            item.custom_valuation_rate = valuation_rate
            item.custom_item_gross_profit = (item.stock_uom_rate * item.stock_qty) - (valuation_rate * item.stock_qty)
            gross_profit = item.custom_item_gross_profit
            total_valuation += valuation_rate * item.stock_qty

        elif doc.doctype == 'Sales Order':
            gross_profit = item.gross_profit
            total_valuation += item.valuation_rate * item.stock_qty

        # Accumulate item_gross_profit for the entire invoice
        total_gross_profit += gross_profit

    # Set total Gross Profit on the Sales Invoice using custom_gross_profit field
    doc.custom_gross_profit = round(total_gross_profit, 2)

    # Calculate Gross Profit % at the invoice level and set it in custom_gross_profit_percent field
    if total_valuation > 0:
        gross_profit_percent = (total_gross_profit / total_valuation) * 100
        doc.custom_gross_profit_percent = round(gross_profit_percent, 2)
    else:
        doc.custom_gross_profit_percent = 0.00

    if doc.doctype == 'Sales Invoice':
        doc.custom_gross_profit_percent = f"{doc.custom_gross_profit_percent:.2f}%"
        doc.custom_gross_profit = f"{doc.custom_gross_profit:.2f}"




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
