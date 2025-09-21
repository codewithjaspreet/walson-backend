import frappe
import json
import logging
from frappe.utils.pdf import get_pdf
from frappe.utils import get_url
import os

logger = logging.getLogger(__name__)

@frappe.whitelist()
def get_item_groups():
    """Return all Item Groups ordered by name."""
    try:
        item_groups = frappe.db.sql("""
            SELECT name, parent_item_group 
            FROM `tabItem Group`
            ORDER BY name ASC
        """, as_dict=True)
        return item_groups
    except Exception as e:
        frappe.log_error(f"Catalogue: get_item_groups failed: {str(e)}")
        return []

@frappe.whitelist()
def get_brands():
    """Return all Brands."""
    try:
        brands = frappe.get_all("Brand", fields=["name"], order_by="name")
        return brands
    except Exception as e:
        frappe.log_error(f"Catalogue: get_brands failed: {str(e)}")
        return []

@frappe.whitelist()
def get_price_list():
    """Return all Price Lists."""
    try:
        price_lists = frappe.get_all("Price List", fields=["name"], order_by="name")
        return price_lists
    except Exception as e:
        frappe.log_error(f"Catalogue: get_price_list failed: {str(e)}")
        return []

@frappe.whitelist()
def get_customers():
    """Return all Customers."""
    try:
        customers = frappe.get_all("Customer", fields=["name", "customer_name"], order_by="customer_name")
        return customers
    except Exception as e:
        frappe.log_error(f"Catalogue: get_customers failed: {str(e)}")
        return []

@frappe.whitelist()
def get_items(filters=None):
    """Return items grouped by item group (simple version for catalogue)."""
    try:
        if not filters:
            filters = {}
        elif isinstance(filters, str):
            filters = json.loads(filters)

        price_list = filters.get("price_list") or "Standard Selling"

        # Build conditions
        conditions = ["i.disabled = 0"]
        params = [price_list]

        if item_group_filter := filters.get("item_group"):
            lft, rgt = frappe.get_cached_value("Item Group", item_group_filter, ["lft", "rgt"])
            conditions.append("ig.lft >= %s AND ig.rgt <= %s")
            params.extend([lft, rgt])

        if filters.get("brand"):
            conditions.append("i.brand = %s")
            params.append(filters["brand"])

        if filters.get("search"):
            search = filters["search"].replace("%", "\\%")
            conditions.append("(i.item_name LIKE %s OR i.name LIKE %s)")
            params.extend([f"%{search}%", f"%{search}%"])

        condition_str = " AND ".join(conditions)

        # Limit only for screen view (not when page_length=0)
        limit = ""
        if filters.get("page_length") and int(filters.get("page_length")) > 0:
            limit = f"LIMIT {int(filters.get('page_length'))}"

        query = f"""
            SELECT
                i.name as item_code,
                i.item_name,
                i.item_group,
                i.brand,
                i.image,
                COALESCE(ip.price_list_rate, 0) as price,
                COALESCE(bin_summary.total_qty, 0) as stock_qty
            FROM `tabItem` i
            LEFT JOIN `tabItem Group` ig ON i.item_group = ig.name
            LEFT JOIN `tabItem Price` ip ON i.name = ip.item_code AND ip.price_list = %s
            LEFT JOIN (
                SELECT item_code, SUM(actual_qty) as total_qty 
                FROM `tabBin` 
                GROUP BY item_code
            ) bin_summary ON i.name = bin_summary.item_code
            WHERE {condition_str}
            ORDER BY i.item_group, i.item_name
            {limit}
        """

        items = frappe.db.sql(query, tuple(params), as_dict=True)

        # Group into tree
        grouped_items = {}
        for item in items:
            group = item.get("item_group", "Others")
            if group not in grouped_items:
                grouped_items[group] = {
                    "name": group,
                    "items": [],
                    "children": [],
                }
            grouped_items[group]["items"].append(item)

        return {"group_tree": list(grouped_items.values())}

    except Exception as e:
        frappe.log_error(f"Catalogue: get_items failed: {str(e)}")
        return {"group_tree": []}

@frappe.whitelist()
def generate_catalogue_pdf(filters=None, show_prices=True, show_stock=True, show_item_code=True, include_images=True):
    """Generate PDF catalogue in background and return file URL for download."""
    try:
        if not filters:
            filters = {}
        elif isinstance(filters, str):
            filters = json.loads(filters)
        
        # Convert string booleans to actual booleans
        show_prices = str(show_prices).lower() == 'true'
        show_stock = str(show_stock).lower() == 'true'
        show_item_code = str(show_item_code).lower() == 'true'
        include_images = False  # Force disable images to avoid PDF generation issues - will be re-enabled once image handling is improved
        
        # Get items data - always fetch all items for PDF regardless of screen pagination
        pdf_filters = filters.copy() if filters else {}
        pdf_filters["page_length"] = 0  # 0 means fetch all items
        items_data = get_items(pdf_filters)
        
        # Images are disabled for now to ensure PDF generation works reliably
        # TODO: Re-enable images once image handling is improved
        
        if not items_data or not items_data.get("group_tree"):
            return {"success": False, "message": "No items found to generate PDF"}
        
        # Count total items for logging
        total_items = sum(len(group.get("items", [])) for group in items_data["group_tree"])
        frappe.logger().info(f"Generating PDF with {total_items} total items")
        
        # Generate HTML content for PDF
        html_content = generate_pdf_html(items_data["group_tree"], show_prices, show_stock, show_item_code, include_images)
        
        # Generate PDF
        pdf_content = get_pdf(html_content)
        
        # Save PDF to filesystem
        from datetime import datetime
        current_time = datetime.now()
        filename = f"catalogue_{current_time.strftime('%Y%m%d_%H%M%S')}.pdf"
        file_path = os.path.join(frappe.get_site_path("public", "files"), filename)
        
        with open(file_path, "wb") as f:
            f.write(pdf_content)
        
        # Create File document
        file_doc = frappe.get_doc({
            "doctype": "File",
            "file_name": filename,
            "file_url": f"/files/{filename}",
            "is_private": 0,
            "content": pdf_content
        })
        file_doc.insert()
        
        # Return success with download URL
        download_url = get_url(f"/files/{filename}")
        
        return {
            "success": True,
            "message": "PDF generated successfully",
            "file_url": download_url,
            "filename": filename
        }
        
    except Exception as e:
        frappe.log_error(f"Catalogue PDF generation failed: {str(e)}")
        return {"success": False, "message": f"PDF generation failed: {str(e)}"}

@frappe.whitelist()
def generate_catalogue_pdf_background(filters=None, show_prices=True, show_stock=True, show_item_code=True, include_images=True):
    """Enqueue PDF generation in background and return job ID."""
    try:
        # Enqueue the PDF generation task
        job = frappe.enqueue(
            method="prosessed_order.prosessed_order.page.catalogue.catalogue.generate_catalogue_pdf",
            queue="default",
            timeout=600,  # 10 minutes timeout
            filters=filters,
            show_prices=show_prices,
            show_stock=show_stock,
            show_item_code=show_item_code,
            include_images=include_images
        )
        
        return {
            "success": True,
            "message": "PDF generation started in background",
            "job_id": job.id
        }
        
    except Exception as e:
        frappe.log_error(f"Failed to enqueue PDF generation: {str(e)}")
        return {"success": False, "message": f"Failed to start PDF generation: {str(e)}"}

def generate_pdf_html(group_tree, show_prices, show_stock, show_item_code, include_images=True):
    """Generate HTML content for PDF generation with proper repeated header, footer & images (with placeholders)."""

    import frappe

    # Get the user's default company
    default_company = frappe.defaults.get_user_default("Company") or "Your Company"

    # Fetch company details dynamically from ERPNext
    company_doc = frappe.get_doc("Company", default_company)
    company_name = company_doc.company_name or default_company
    company_logo = company_doc.company_logo or "/assets/frappe/images/ui/default_company.png"
    company_address = getattr(company_doc, "default_address", "9, Your Address Here, Your City")
    company_state = getattr(company_doc, "default_state", "State, PIN Code")
    company_email = company_doc.get("email_id") or "sales@freshdeals.com"
    company_website = company_doc.get("website") or "freshdeals.com"

    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <title>Catalogue</title>
        <style>
            @page {{ size: A4; margin: 12mm; }}
            body {{
                font-family: Arial, sans-serif;
                color: #333;
                margin: 0;
                padding: 0;
                line-height: 1.2;
            }}
            .header {{
                background-color: #d32f2f;
                color: white;
                padding: 15px 20px;
                margin-bottom: 20px;
                page-break-inside: avoid;
                display: flex;
                justify-content: space-between;
                align-items: center;
            }}
            .header-left {{ display: flex; align-items: center; }}
            .header-left img {{
                height: 60px;
                margin-right: 10px;
            }}
            .company-name {{
                font-size: 28px;
                font-weight: bold;
                color: white;
                letter-spacing: 2px;
                margin: 0;
            }}
            .header-right {{ text-align: right; }}
            .company-details {{
                font-size: 14px;
                color: white;
                margin: 0;
                line-height: 1.3;
            }}
            .footer {{
                text-align: right;
                font-size: 12px;
                color: #d32f2f;
                font-weight: 500;
                margin-top: 10px;
                border-top: 1px solid #ddd;
                padding-top: 5px;
            }}
            .group-title {{
                color: #d32f2f;
                font-size: 16px;
                font-weight: bold;
                margin: 15px 0 10px 0;
                border-bottom: 2px solid #d32f2f;
                padding-bottom: 5px;
                page-break-inside: avoid;
                page-break-after: avoid;
            }}
            .catalogue-page {{
                page-break-after: always;
                padding: 10px;
                box-sizing: border-box;
                display: flex;
                flex-direction: column;
                min-height: 100%;
            }}
            .page-content {{ flex: 1; }}
            .items-grid {{
                display: table;
                table-layout: fixed;
                width: 100%;
                border-collapse: collapse;
                margin-bottom: 15px;
            }}
            .items-row {{ display: table-row; }}
            .item-cell {{
                display: table-cell;
                width: 25%;
                height: 200px;
                padding: 10px;
                border: 1.5px solid #d32f2f;
                border-radius: 8px;
                background: #fff;
                text-align: center;
                vertical-align: top;
                box-sizing: border-box;
            }}
            .item-content {{ height: 100%; text-align: center; }}
            .title {{
                font-weight: bold;
                font-size: 11px;
                line-height: 1.2;
                height: 28px;
                overflow: hidden;
            }}
            .subtitle {{
                font-size: 9px;
                height: 18px;
                overflow: hidden;
                color: #666;
                margin-bottom: 4px;
                font-weight: 500;
            }}
            .image-wrapper {{
                height: 80px;
                width: 100%;
                display: flex;
                align-items: center;
                justify-content: center;
                overflow: hidden;
                margin-bottom: 5px;
                border-radius: 4px;
                background: #f8f8f8;
            }}
            .item-img {{
                max-width: 90px;
                max-height: 70px;
                display: block;
                object-fit: contain;
            }}
            .placeholder {{
                font-size: 9px;
                color: #999;
                text-align: center;
            }}
            .price {{
                font-size: 10px;
                font-weight: bold;
                color: #fff;
                background: #d32f2f;
                padding: 4px 8px;
                border-radius: 4px;
                display: inline-block;
                margin: 4px 0;
                white-space: nowrap;
            }}
            .item-code {{
                font-size: 8px;
                color: #888;
                font-family: monospace;
                height: 14px;
                overflow: hidden;
            }}
            .stock_qty {{
                font-size: 8px;
                color: #444;
                font-weight: 500;
                height: 14px;
                overflow: hidden;
            }}
            .empty-cell {{
                display: table-cell;
                width: 25%;
                height: 200px;
                padding: 10px;
                visibility: hidden;
            }}
        </style>
    </head>
    <body>
    """

    # Flatten items with group info
    all_items = []
    for group in group_tree:
        for item in group.get("items", []):
            item["group_name"] = group.get("name", "")
            all_items.append(item)

    items_per_row = 4
    items_per_page = 12  # 3 rows × 4 columns

    current_group_name = None
    page_item_count = 0
    row_item_count = 0
    page_open = False
    row_open = False

    for i, item in enumerate(all_items):
        # Start a new page if needed
        if page_item_count == 0:
            if page_open:
                if row_open:
                    while row_item_count < items_per_row:
                        html += '<div class="empty-cell"></div>'
                        row_item_count += 1
                    html += '</div>'
                    row_open = False
                html += f'<div class="footer">{company_website}</div></div>'
            html += f'''<div class="catalogue-page">
                <div class="page-content">
                    <div class="header">
                        <div class="header-left">
                            <img src="{company_logo}" alt="Company Logo">
                            <div class="company-name">{company_name}</div>
                        </div>
                        <div class="header-right">
                            <div class="company-details">{company_address}</div>
                            <div class="company-details">{company_state}</div>
                            <div class="company-details">{company_website}</div>
                            <div class="company-details">{company_email}</div>
                        </div>
                    </div>'''
            page_open = True
            page_item_count = 0
            row_item_count = 0

        # New group title
        if item["group_name"] != current_group_name:
            if row_open:
                while row_item_count < items_per_row:
                    html += '<div class="empty-cell"></div>'
                    row_item_count += 1
                html += '</div>'
                row_open = False
                row_item_count = 0
            html += f'<h2 class="group-title">{item["group_name"]}</h2>'
            html += '<div class="items-grid">'
            current_group_name = item["group_name"]

        # Start row if needed
        if row_item_count == 0:
            html += '<div class="items-row">'
            row_open = True

        # Item cell with image / placeholder
        brand_display = item.get("brand", "") if item.get("brand") and item.get("brand") != "None" else ""
        item_html = f'''
            <div class="item-cell">
                <div class="item-content">
                    <div class="title">{item.get("item_name", "")}</div>
                    <div class="subtitle">{brand_display}</div>
        '''
        if include_images:
            if item.get("image"):
                item_html += f'<div class="image-wrapper"><img src="{item["image"]}" alt="img" class="item-img" /></div>'
            else:
                item_html += '<div class="image-wrapper placeholder">No Image</div>'

        if show_prices:
            price = item.get("price", 0)
            price_display = f"₹ {float(price):.2f}" if price else "₹ 0.00"
            item_html += f'<div class="price">{price_display}</div>'
        if show_item_code:
            item_html += f'<div class="item-code">{item.get("item_code", "")}</div>'
        if show_stock:
            stock_qty = item.get("stock_qty", 0)
            item_html += f'<div class="stock_qty">Stock: {stock_qty}</div>'
        item_html += '</div></div>'
        html += item_html

        row_item_count += 1
        page_item_count += 1

        if row_item_count == items_per_row:
            html += '</div>'
            row_open = False
            row_item_count = 0

        if page_item_count == items_per_page:
            if row_open:
                while row_item_count < items_per_row:
                    html += '<div class="empty-cell"></div>'
                    row_item_count += 1
                html += '</div>'
                row_open = False
            html += f'</div><div class="footer">{company_website}</div></div>'
            page_open = False
            page_item_count = 0

    if page_open:
        if row_open:
            while row_item_count < items_per_row:
                html += '<div class="empty-cell"></div>'
                row_item_count += 1
            html += '</div>'
        html += f'</div><div class="footer">{company_website}</div></div>'

    html += """
    </body>
    </html>
    """
    return html
