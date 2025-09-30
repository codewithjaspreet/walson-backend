import frappe
import json
import logging
from frappe.utils.pdf import get_pdf
from frappe.utils import get_url
import os
import base64
import requests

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
        
        # Log group structure for debugging
        for group in items_data["group_tree"]:
            frappe.logger().info(f"Group: {group.get('name', '')} - Items: {len(group.get('items', []))}")
        
        # Log some sample image URLs for debugging
        sample_items = []
        for group in items_data["group_tree"]:
            items = group.get("items", [])
            for item in items[:3]:  # First 3 items from each group
                if item.get("image"):
                    sample_items.append({
                        "item_code": item.get("item_code", ""),
                        "image_url": item.get("image", ""),
                        "normalized_url": normalize_url(item.get("image", ""))
                    })
        
        if sample_items:
            frappe.logger().info(f"Sample image URLs: {sample_items}")
        
        # Generate HTML content for PDF
        html_content = generate_pdf_html(items_data["group_tree"], show_prices, show_stock, show_item_code, True)  # Enable images
        
        # Validate HTML structure
        if html_content.count('<div class="catalogue-page">') != html_content.count('</div>') - html_content.count('<div class="item-cell">') - html_content.count('<div class="item-content">') - html_content.count('<div class="header">') - html_content.count('<div class="items-grid">'):
            frappe.logger().warning("HTML structure validation failed - mismatched div tags")
        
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
    """Generate PDF - runs synchronously in dev mode, background in production."""
    try:
        # Run synchronously in developer mode for faster testing
        if frappe.conf.get('developer_mode'):
            result = generate_catalogue_pdf(
                filters=filters,
                show_prices=show_prices,
                show_stock=show_stock,
                show_item_code=show_item_code,
                include_images=include_images
            )
            
            return {
                "success": True,
                "message": "PDF generated successfully (dev mode)",
                "result": result
            }
        else:
            # Production: use background job
            job = frappe.enqueue(
                method="prosessed_order.prosessed_order.page.catalogue.catalogue.generate_catalogue_pdf",
                queue="default",
                timeout=600,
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
        frappe.log_error(f"Failed to generate PDF: {str(e)}")
        return {"success": False, "message": f"Failed to generate PDF: {str(e)}"}

@frappe.whitelist()
def check_job_status(job_id):
    """Check the status of a background job"""
    try:
        job = frappe.get_doc("Background Job", job_id)
        return {
            "success": True,
            "status": job.status,
            "result": job.result
        }
    except Exception as e:
        frappe.logger().error(f"Error checking job status: {str(e)}")
        return {
            "success": False,
            "message": str(e)
        }

def normalize_url(url: str) -> str:
    """Ensure image URL is absolute and valid."""
    if not url:
        return None

    url = url.strip()

    # If ERPNext file path like /files/product.jpg
    if url.startswith("/files/"):
        # Get the full site URL and append the file path
        site_url = frappe.get_site_url()
        return f"{site_url}{url}"
    
    # If it's a relative path, make it absolute
    if url.startswith("/"):
        site_url = frappe.get_site_url()
        return f"{site_url}{url}"

    # If starts without protocol (amazon, cloudfront, custom sites)
    if url.startswith("media-") or url.startswith("db8hgex") or url.startswith("napoornagroceries"):
        return "https://" + url

    # Already absolute
    if url.startswith("http://") or url.startswith("https://"):
        return url

    return None


def get_base64_image(url):
    """Download image from absolute/relative URL and return as base64 data URI."""
    try:
        full_url = normalize_url(url)
        if not full_url:
            frappe.logger().warning(f"Could not normalize URL: {url}")
            return None

        # Add user agent to avoid blocking
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        
        resp = requests.get(full_url, timeout=15, headers=headers, verify=False)
        if resp.status_code == 200:
            content_type = resp.headers.get("Content-Type", "").lower()
            if "png" in content_type:
                mime = "image/png"
            elif "webp" in content_type:
                mime = "image/webp"
            elif "gif" in content_type:
                mime = "image/gif"
            else:
                mime = "image/jpeg"

            encoded = base64.b64encode(resp.content).decode("utf-8")
            frappe.logger().info(f"Successfully encoded image: {url} -> {len(encoded)} chars")
            return f"data:{mime};base64,{encoded}"
        else:
            frappe.logger().warning(f"Image fetch failed {full_url} - status {resp.status_code}")
    except Exception as e:
        frappe.logger().warning(f"Image fetch error for {url}: {e}")

    return None

def generate_pdf_html(group_tree, show_prices, show_stock, show_item_code, include_images=True):
    """Generate HTML for PDF catalogue with 3-column layout, exactly 3 rows per page (9 items),
    with headers and footers on every page using table-based approach."""

    html = """
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <title>Catalogue</title>
        <style>
            @page {
                size: A4;
                margin: 8mm;
            }

            body {
                font-family: Arial, sans-serif;
                color: #333;
                margin: 0;
                padding: 0;
                line-height: 1.2;
                font-size: 10px;
            }
            
            .page {
                page-break-inside: avoid;
                height: 270mm;
                position: relative;
                margin-bottom: 0;
            }
            
            .page:not(:last-child) {
                page-break-after: always;
            }
            
            .page-header {
                height: 50px;
                background: white;
                border-bottom: 2px solid #d32f2f;
                text-align: center;
                padding: 8px 0;
                margin-bottom: 8px;
            }
            
            .page-header h1 {
                color: #d32f2f;
                margin: 0 0 2px 0;
                font-size: 15px;
                font-weight: bold;
            }
            
            .page-header .subtitle {
                font-size: 9px;
                color: #666;
                margin: 0;
            }
            
            .page-content {
                min-height: 180mm;
                max-height: 180mm;
                overflow: hidden;
            }
            
            .page-footer {
                position: absolute;
                bottom: 0;
                left: 0;
                right: 0;
                height: 30px;
                background: white;
                border-top: 1px solid #ccc;
                text-align: center;
                padding: 6px 0;
                font-size: 8px;
                color: #666;
                page-break-inside: avoid;
            }
            
            .group-title {
                color: #d32f2f;
                font-size: 12px;
                font-weight: bold;
                margin: 10px 0 6px 0;
                border-bottom: 1px solid #d32f2f;
                padding-bottom: 2px;
                page-break-after: avoid;
            }
            
            .group-title:first-child {
                margin-top: 0;
            }
            
            table.catalogue {
                width: 100%;
                border-spacing: 6px;
                table-layout: fixed;
                margin-bottom: 6px;
            }
            
            tr {
                page-break-inside: avoid;
            }
            
            td.item-cell {
                width: 33.33%;
                vertical-align: top;
                border: 1px solid #d32f2f;
                border-radius: 5px;
                padding: 6px;
                text-align: center;
                box-sizing: border-box;
                height: 160px;
            }
            
            td {
                width: 33.33%;
            }
            
            .item-content {
                display: flex;
                flex-direction: column;
                justify-content: flex-start;
                align-items: center;
                height: 100%;
            }
            
            .item-image {
                max-height: 75px;
                max-width: 100%;
                width: auto;
                height: auto;
                margin-bottom: 4px;
                object-fit: contain;
                object-position: center;
                overflow: hidden;
                border-radius: 3px;
            }
            
            .placeholder {
                height: 75px;
                width: 100%;
                margin-bottom: 4px;
                background: #f8f8f8;
                display: flex;
                align-items: center;
                justify-content: center;
                font-size: 9px;
                color: #999;
                border-radius: 3px;
            }
            
            .item-name {
                font-weight: bold;
                font-size: 10px;
                margin-bottom: 2px;
                word-wrap: break-word;
                text-align: center;
                line-height: 1.2;
            }
            
            .brand {
                font-size: 8px;
                color: #666;
                margin-bottom: 2px;
            }
            
            .price {
                font-size: 9px;
                font-weight: bold;
                color: #fff;
                background: #d32f2f;
                padding: 2px 4px;
                border-radius: 2px;
                display: inline-block;
                margin: 2px 0;
            }
            
            .item-code {
                font-size: 8px;
                color: #444;
                font-family: monospace;
                margin-top: 1px;
            }
            
            .stock {
                font-size: 8px;
                color: #000;
                margin-top: 1px;
            }
        </style>
    </head>
    <body>
    """

    # Collect all items with group information
    all_items = []
    
    for group in group_tree:
        items = group.get("items", [])
        if not items:
            continue
        
        group_name = group.get("name", "")
        for item in items:
            item["group_name"] = group_name
            all_items.append(item)
    
    # Very conservative pagination to prevent footer overflow
    # Each row takes ~172px (160px cell + 12px spacing)
    # Group title takes ~28px
    # Safe maximum: 2 full rows (6 items) + 1 partial row (up to 3 items) = max 9 items
    # With group titles: limit to 2 groups per page maximum
    
    pages = []
    current_page = []
    current_group = None
    groups_on_page = 0
    
    for item in all_items:
        item_group = item["group_name"]
        is_new_group = (item_group != current_group)
        
        # Calculate metrics after adding this item
        items_after_add = len(current_page) + 1
        rows_after_add = (items_after_add + 2) // 3
        groups_after_add = groups_on_page + (1 if is_new_group else 0)
        
        # Very conservative breaking rules
        should_break = False
        
        if len(current_page) > 0:
            # Never exceed 9 items (3 rows)
            if items_after_add > 9:
                should_break = True
            # If we have 8+ items and adding new group, break
            elif items_after_add >= 8 and is_new_group:
                should_break = True
            # If we already have 2 groups, limit to 6 items max
            elif groups_on_page >= 2 and items_after_add > 6:
                should_break = True
            # If adding 3rd group, break
            elif groups_after_add > 2:
                should_break = True
            # If 2 groups and would reach 3 rows, break
            elif groups_on_page >= 2 and rows_after_add >= 3:
                should_break = True
        
        if should_break:
            pages.append(current_page)
            current_page = []
            current_group = None
            groups_on_page = 0
            is_new_group = True
        
        if is_new_group:
            groups_on_page += 1
        
        current_page.append(item)
        current_group = item_group
    
    # Add remaining items as last page
    if current_page:
        pages.append(current_page)
    
    # Generate HTML for each page
    total_pages = len(pages)
    
    for page_num, page_items in enumerate(pages):
        # Start new page
        html += f'''
        <div class="page">
            <div class="page-header">
                <h1>Fresh Deals</h1>
                <div class="subtitle">Premium Quality Products at Best Prices</div>
            </div>
            
            <div class="page-content">
        '''
        
        # Process items for this page
        current_group_name = None
        items_in_row = 0
        table_started = False
        
        for i, item in enumerate(page_items):
            # Show group title when group changes
            if item["group_name"] != current_group_name:
                # Close current row and table if open
                if items_in_row > 0:
                    while items_in_row < 3:
                        html += '<td></td>'
                        items_in_row += 1
                    html += '</tr>'
                
                if table_started:
                    html += '</table>'
                    table_started = False
                
                # Add group title and start new table
                html += f'<div class="group-title">{item["group_name"]}</div>'
                html += '<table class="catalogue">'
                table_started = True
                current_group_name = item["group_name"]
                items_in_row = 0
            
            # Start new row if needed
            if items_in_row == 0:
                html += '<tr>'
            
            # Add item cell
            html += '<td class="item-cell"><div class="item-content">'
            
            # Add image or placeholder
            if include_images and item.get("image"):
                try:
                    base64_img = get_base64_image(item["image"])
                    if base64_img:
                        html += f'<div style="height: 75px; width: 100%; display: flex; align-items: center; justify-content: center; overflow: hidden; margin-bottom: 4px;"><img src="{base64_img}" class="item-image" alt="Product Image"></div>'
                    else:
                        html += '<div class="placeholder">No Image</div>'
                except Exception as e:
                    frappe.logger().warning(f"Failed to process image for item {item.get('item_code', '')}: {e}")
                    html += '<div class="placeholder">No Image</div>'
            else:
                html += '<div class="placeholder">No Image</div>'
            
            # Item details
            html += f'<div class="item-name">{item.get("item_name", "")}</div>'
            if item.get("brand"):
                html += f'<div class="brand">{item.get("brand")}</div>'
            if show_prices:
                price = item.get("price", 0)
                price_display = f"₹ {float(price):.2f}"
                html += f'<div class="price">{price_display}</div>'
            if show_item_code:
                html += f'<div class="item-code">{item.get("item_code", "")}</div>'
            if show_stock:
                stock_qty = item.get("stock_qty", 0)
                html += f'<div class="stock">Stock: {stock_qty}</div>'
            
            html += '</div></td>'
            items_in_row += 1
            
            # Close row after 3 items
            if items_in_row == 3:
                html += '</tr>'
                items_in_row = 0
        
        # Fill remaining cells in the last row if needed
        if items_in_row > 0:
            while items_in_row < 3:
                html += '<td></td>'
                items_in_row += 1
            html += '</tr>'
        
        # Close final table
        if table_started:
            html += '</table>'
        
        # Close page content and add footer
        html += f'''
            </div>
            
            <div class="page-footer">
                <div>www.freshdeals.com | Email: orders@freshdeals.com | Tel: +91-XXXXXXXXXX | Page {page_num + 1} of {total_pages}</div>
            </div>
        </div>
        '''
    
    html += """
    </body>
    </html>
    """
    return html