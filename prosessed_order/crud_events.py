import frappe
from erpnext.stock.doctype.batch.batch import make_batch
from erpnext.buying.doctype.purchase_order.purchase_order import make_purchase_receipt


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


# def before_save_batch(doc, method=None):
#     if doc.reference_doctype and doc.reference_doctype == "Stock Entry":
#         expiry_date, vendor_batch = frappe.db.get_value("Stock Entry Detail",
#                         {"parent":doc.reference_name, "item_code":doc.item},
#                         ["custom_expiry_date", "custom_vendor_batch"]
#                         )

#         if expiry_date:
#             doc.expiry_date = expiry_date

#         if vendor_batch:
#             doc.custom_vendor_batch = vendor_batch

#     if doc.reference_doctype and doc.reference_doctype == "Purchase Receipt":
#         expiry_date, vendor_batch = frappe.db.get_value("Purchase Receipt Item",
#                         {"parent":doc.reference_name, "item_code":doc.item},
#                         ["custom_expiry_date", "custom_vendor_batch"]
#                         )

#         if expiry_date:
#             doc.expiry_date = expiry_date

#         if vendor_batch:
#             doc.custom_vendor_batch = vendor_batch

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
                # Append index to vendor batch
                doc.custom_vendor_batch = f"{item.custom_vendor_batch}-{idx}"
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

        for idx, item in enumerate(doc.items, 1):
            if not frappe.db.get_value('Item', item.item_code, "create_new_batch"):
                if not item.custom_vendor_batch:
                    frappe.throw("Vendor Batch Error", f"Enter Vendor Batch on Item {item.item_code} for Batch Creation")

                if not item.custom_expiry_date:
                    frappe.throw("Expiry Date Error", f"Enter Expiry Date on Item {item.item_code} for Batch Creation")

                # Append serial number to vendor batch
                vendor_batch_with_sno = f"{item.custom_vendor_batch}-{idx}"

                batch_no = make_batch(
                            frappe._dict(
                                {
                                    "item": item.item_code,
                                    "batch_id": vendor_batch_with_sno,
                                    "expiry_date": item.custom_expiry_date,
                                    "reference_doctype": doc.doctype,
                                    "reference_name": doc.name,
                                }
                            )
                        )
                item.batch_no = batch_no


# def create_item_wise_batch(doc, method=None):
#     if doc.doctype in ["Purchase Receipt", "Stock Entry"]:

#         if doc.doctype == "Stock Entry" and doc.stock_entry_type not in ["Manufacture", "Material Receipt", "Repack"]:
#             return

#         for idx, item in enumerate(doc.items, 1):
#             if item.batch_no:
#                 continue  # Skip if batch already exists

#             if not item.custom_vendor_batch:
#                 frappe.throw(f"Enter Vendor Batch for Item {item.item_code}")

#             if not item.custom_expiry_date:
#                 frappe.throw(f"Enter Expiry Date for Item {item.item_code}")

#             # Append unique serial index to vendor batch
#             vendor_batch_with_index = f"{item.custom_vendor_batch}-{idx}"

#             batch_no = make_batch(
#                 frappe._dict({
#                     "item": item.item_code,
#                     "batch_id": vendor_batch_with_index,
#                     "expiry_date": item.custom_expiry_date,
#                     "reference_doctype": doc.doctype,
#                     "reference_name": doc.name,
#                 })
#             )

#             item.batch_no = batch_no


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
                    vendor_batch_with_sno = f"{item.custom_vendor_batch}-{idx}"
                    
                    batch_no = make_batch(
                                frappe._dict(
                                    {
                                        "item": item.item_code,
                                        "batch_id": vendor_batch_with_sno,
                                        "expiry_date": item.custom_expiry_date,
                                        "reference_doctype": doc.doctype,
                                        "reference_name": doc.name,
                                    }
                                )
                            )

                    item.batch_no = batch_no



def update_sales_order_workflow_state(doc, method=None):
    """
    Updates the workflow state of a Sales Order based on the status of related Work Orders or documents
    (such as Delivery Notes and Sales Invoices).
    """
    sales_order = None

    if doc.doctype == "Work Order" and doc.sales_order:
        sales_order = doc.sales_order
    # Else if doc is either a DN or an SI and it has items -  Code Updated by Prashant OPERA-26
    elif doc.doctype in ["Delivery Note", "Sales Invoice"] and getattr(doc, "items", None):
        for item in doc.items:
            if getattr(item, 'sales_order', None):
                sales_order = item.sales_order
                break
            if getattr(item, 'against_sales_order', None):
                sales_order = item.against_sales_order
                break

    if not sales_order:
        return  
    is_si_against_so = frappe.db.get_value(
        'Sales Invoice Item',
        {"sales_order": sales_order, "docstatus": 1},
        'parent'
    )

    if sales_order and (
        (doc.doctype == "Delivery Note" and doc.docstatus == 1 and not is_si_against_so) or
        (doc.doctype == "Sales Invoice" and doc.docstatus == 1)
    ):
        frappe.db.set_value(
            "Sales Order",
            {"name": sales_order},
            "workflow_state",
            doc.workflow_state,
            update_modified=False
        )

    if sales_order and doc.doctype == "Work Order":
        work_orders = frappe.db.get_all(
            "Work Order", 
            filters={"sales_order": sales_order}, 
            fields=["workflow_state"]
        )

        picking_count = sum(1 for wo in work_orders if wo.workflow_state == "Picking")
        production_completed_count = sum(1 for wo in work_orders if wo.workflow_state == "Production Completed")
        
        total_work_orders = len(work_orders)
        if picking_count > 0:
            new_workflow_state = "In Production"
        elif production_completed_count == total_work_orders:
            new_workflow_state = "Production Completed"
        else:
            return

        current_state = frappe.db.get_value("Sales Order", sales_order, "workflow_state")
        if current_state != new_workflow_state:
            frappe.db.set_value(
                "Sales Order", 
                sales_order, 
                "workflow_state", 
                new_workflow_state,
                update_modified=False
            )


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


def update_work_order_workflow_state(doc, method=None):
    if doc.stock_entry_type in ["Material Transfer", "Manufacture", "Material Transfer for Manufacture"] and doc.work_order:
        workflow_state = "In Kitchen" if doc.stock_entry_type in ["Material Transfer", "Material Transfer for Manufacture"] else "Production Completed"

        wo_doc = frappe.get_doc("Work Order", doc.work_order)

        if workflow_state == "Production Completed" and (wo_doc.produced_qty < wo_doc.qty):
            workflow_state = "In Kitchen"

        wo_doc.workflow_state = workflow_state
        wo_doc.save()
        wo_doc.submit()

def create_purchase_receipt(doc, method=None):
    allow_receipt = False
    for item in doc.items:
        if item.delivered_by_supplier != 1:
            allow_receipt = True
            break

    if doc.status not in ["Closed", "On Hold"] and (doc.per_received < 100 and allow_receipt):
        if doc.docstatus == 1 and doc.workflow_state == "Incoming Goods":
            pr_doc = make_purchase_receipt(doc.name)
            pr_doc.save()
