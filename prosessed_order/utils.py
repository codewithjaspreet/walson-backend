import frappe

def before_save_quotation(doc, method):
    # Step 1: Find the warehouse of the first non-free item
    main_warehouse = None
    for item in doc.items:
        if not item.is_free_item and item.warehouse:
            main_warehouse = item.warehouse
            break

    # Step 2: Fill warehouse for free items if missing
    if main_warehouse:
        for item in doc.items:
            if item.is_free_item and not item.warehouse:
                item.warehouse = main_warehouse

    # Step 3: Sort items by item_group and then item_name alphabetically
    sorted_items = sorted(
        doc.items,
        key=lambda x: ((x.item_group or "").lower(), (x.item_name or "").lower())
    )

    # Step 4: Update sorted items and reset idx
    for idx, item in enumerate(sorted_items, start=1):
        item.idx = idx  # Important: Reset the idx correctly
    doc.items = sorted_items
