import frappe
import json
import logging
from frappe.utils.pdf import get_pdf
from frappe.utils import get_url
import os
from PIL import Image
import io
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
    import io, os, base64, requests
    from PIL import Image
    import frappe

    def compress_image(image_data, max_size=(150, 150), quality=70):
        """Compress image but preserve transparency (use PNG if alpha present)"""
        try:
            img = Image.open(io.BytesIO(image_data))

            has_transparency = img.mode in ('RGBA', 'LA', 'P')
            if img.mode == 'P':
                img = img.convert('RGBA')

            # Resize if image is too large
            img.thumbnail(max_size, Image.Resampling.LANCZOS)

            output = io.BytesIO()

            # Save with transparency support
            if has_transparency:
                img.save(output, format='PNG', optimize=True)
            else:
                img = img.convert('RGB')
                img.save(output, format='JPEG', quality=quality, optimize=True)

            return output.getvalue()
        except Exception as e:
            frappe.logger().warning(f"Image compression failed: {str(e)}")
            return None

    def get_base64_from_file(file_url):
        """Read image from filesystem, compress, and convert to base64"""
        try:
            if not file_url:
                return None

            if file_url.startswith("/"):
                file_url = file_url.lstrip("/")

            file_path = frappe.get_site_path("public", file_url)

            if not os.path.exists(file_path):
                return None

            with open(file_path, "rb") as f:
                image_data = f.read()

            compressed_data = compress_image(image_data)
            if not compressed_data:
                if len(image_data) > 500000:
                    return None
                compressed_data = image_data

            # Detect image type (PNG if transparency preserved)
            try:
                img = Image.open(io.BytesIO(compressed_data))
                mime_type = "image/png" if img.mode in ('RGBA', 'LA') else "image/jpeg"
            except Exception:
                mime_type = "image/jpeg"

            encoded = base64.b64encode(compressed_data).decode("utf-8")
            return f"data:{mime_type};base64,{encoded}"

        except Exception as e:
            frappe.logger().warning(f"Error reading file {file_url}: {str(e)}")
            return None

    def get_base64_from_url(url):
        """Download image from external URL, compress, and convert to base64"""
        try:
            headers = {'User-Agent': 'Mozilla/5.0'}
            resp = requests.get(url, timeout=10, headers=headers, verify=False)

            if resp.status_code == 200:
                compressed_data = compress_image(resp.content)
                if not compressed_data:
                    if len(resp.content) > 500000:
                        return None
                    compressed_data = resp.content

                try:
                    img = Image.open(io.BytesIO(compressed_data))
                    mime_type = "image/png" if img.mode in ('RGBA', 'LA') else "image/jpeg"
                except Exception:
                    mime_type = "image/jpeg"

                encoded = base64.b64encode(compressed_data).decode("utf-8")
                return f"data:{mime_type};base64,{encoded}"
        except Exception as e:
            frappe.logger().warning(f"Error fetching URL {url}: {str(e)}")
            return None

    def get_base64_logo(file_url):
        """Get logo as base64 - handles both local files and external URLs"""
        try:
            if not file_url:
                return None
            if file_url.startswith("http://") or file_url.startswith("https://"):
                return get_base64_from_url(file_url)
            return get_base64_from_file(file_url)
        except Exception:
            frappe.log_error("Logo Fetch Error", frappe.get_traceback())
            return None

    def get_base64_image(file_url):
        """Get image as base64 - handles both local files and external URLs"""
        try:
            if not file_url:
                return None
            if file_url.startswith("http://") or file_url.startswith("https://"):
                return get_base64_from_url(file_url)
            return get_base64_from_file(file_url)
        except Exception:
            return None

    # Fetch Company Info
    try:
        company_name = frappe.defaults.get_user_default("Company") or frappe.db.get_single_value("Global Defaults", "default_company")
        if not company_name:
            raise Exception("No default company set.")

        company_logo = frappe.get_value("Company", company_name, "company_logo")
        if not company_logo:
            logo_file = frappe.get_value("File", {
                "attached_to_doctype": "Company",
                "attached_to_name": company_name,
                "is_private": 0
            }, "file_url")
            company_logo = logo_file if logo_file else None

        company_logo = get_base64_logo(company_logo)

        # Fetch address via Dynamic Link
        address_link = frappe.get_all("Dynamic Link", {
            "link_doctype": "Company",
            "link_name": company_name,
            "parenttype": "Address"
        }, ["parent"], limit=1)

        if address_link:
            address = frappe.get_doc("Address", address_link[0]["parent"])
            parts = [address.get("address_line1"), address.get("address_line2"),
                     address.get("city"), address.get("state"), address.get("pincode")]
            company_address = ", ".join([p for p in parts if p])
        else:
            company_address = "Company address not set"
    except Exception:
        company_name = "No Company Found"
        company_logo = None
        company_address = "Company address not set"

    # HTML Start
    html = """
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <title>Catalogue</title>
        <style>
            @page { size: A4; margin: 8mm; }
            body {
                font-family: Arial, sans-serif;
                color: #333;
                margin: 0;
                padding: 0;
                font-size: 10px;
                line-height: 1.2;
            }
            .page {
                display: flex;
                flex-direction: column;
                min-height: 100vh;
                justify-content: space-between;
                box-sizing: border-box;
                page-break-after: always;
            }
            .page:last-child {
                page-break-after: avoid;
            }
            .page-header {
                background: #d32f2f;
                display: grid;
                grid-template-columns: auto 1fr;
                align-items: center;
                padding: 10px 20px;
                height: 80px;
                margin-bottom: 10px;
            }
            .header-left {
                display: flex;
                align-items: center;
                gap: 15px;
            }
            .company-logo {
                height: 50px;
                width: 50px;
                object-fit: contain;
                border-radius: 8px;
                background-color: transparent;
            }
            .company-name {
                color: white;
                font-size: 18px;
                font-weight: bold;
                text-transform: uppercase;
                letter-spacing: 1px;
                margin: 0;
            }
            .header-right {
                justify-self: end;
                align-self: flex-start;
                color: white;
                text-align: right;
                font-size: 11px;
                max-width: 90%;
            }
            .company-address {
                font-size: 11px;
                margin: 0;
                white-space: normal;
                word-break: break-word;
            }
            .page-content {
                flex-grow: 1;
                padding-bottom: 5px;
            }
            .group-title {
                color: #d32f2f;
                font-size: 14px;
                font-weight: bold;
                margin: 15px 0 10px 0;
                border-bottom: 1px solid #d32f2f;
                padding-bottom: 3px;
                page-break-after: avoid;
            }
            table.catalogue {
                width: 100%;
                border-spacing: 8px;
                table-layout: fixed;
                margin-bottom: 10px;
            }
            tr { page-break-inside: avoid; }
            td.item-cell {
                width: 33.33%;
                vertical-align: top;
                border: 1px solid #d32f2f;
                border-radius: 6px;
                padding: 8px;
                text-align: center;
                box-sizing: border-box;
                height: 160px;
            }
            .item-content {
                display: flex;
                flex-direction: column;
                justify-content: flex-start;
                align-items: center;
                height: 100%;
            }
            .item-image {
                max-height: 70px;
                max-width: 100%;
                margin-bottom: 5px;
                object-fit: contain;
                border-radius: 4px;
            }
            .placeholder {
                height: 70px;
                width: 100%;
                margin-bottom: 5px;
                background: #f8f8f8;
                display: flex;
                align-items: center;
                justify-content: center;
                font-size: 10px;
                color: #999;
                border-radius: 4px;
            }
            .item-name {
                font-weight: bold;
                font-size: 11px;
                margin-bottom: 3px;
                text-align: center;
            }
            .brand {
                font-size: 9px;
                color: #666;
                margin-bottom: 3px;
            }
            .price {
                font-size: 10px;
                font-weight: bold;
                color: #fff;
                background: #d32f2f;
                padding: 2px 5px;
                border-radius: 3px;
                display: inline-block;
                margin: 2px 0;
            }
            .item-code {
                font-size: 9px;
                color: #444;
                font-family: monospace;
                margin-top: 2px;
            }
            .stock {
                font-size: 9px;
                color: #000;
                margin-top: 2px;
            }
            .page-footer {
                margin-top: auto;
                padding: 10px 0 0;
                text-align: center;
                font-size: 9px;
                color: #555;
            }
        </style>
    </head>
    <body>
    """

    # Flatten and render pages (same as before)
    all_items = []
    for group in group_tree:
        items = group.get("items", [])
        if not items:
            continue
        group_name = group.get("name", "")
        for item in items:
            item["group_name"] = group_name
            all_items.append(item)

    pages, current_page, current_group = [], [], None
    for item in all_items:
        item_group = item["group_name"]
        if item_group != current_group and current_page:
            pages.append({"group_name": current_group, "items": current_page})
            current_page = []
        rows_after_add = (len(current_page) + 1 + 2) // 3
        if rows_after_add > 4 and current_page:
            pages.append({"group_name": current_group, "items": current_page})
            current_page = []
        current_page.append(item)
        current_group = item_group
    if current_page:
        pages.append({"group_name": current_group, "items": current_page})

    total_pages = len(pages)

    # Render pages
    for page_num, page in enumerate(pages, start=1):
        html += f'''
        <div class="page">
            <div class="page-header">
                <div class="header-left">'''
        if company_logo:
            html += f'<img src="{company_logo}" class="company-logo" alt="Logo">'
        html += f'<div class="company-name">{company_name}</div></div>'
        html += f'<div class="header-right"><div class="company-address">{company_address}</div></div>'
        html += '</div><div class="page-content">'
        html += f'<div class="group-title">{page["group_name"]}</div><table class="catalogue">'

        items_in_row = 0
        for item in page["items"]:
            if items_in_row == 0:
                html += '<tr>'
            html += '<td class="item-cell"><div class="item-content">'
            if include_images and item.get("image"):
                base64_img = get_base64_image(item["image"])
                if base64_img:
                    html += f'<img src="{base64_img}" class="item-image" alt="Image">'
                else:
                    html += '<div class="placeholder">No Image</div>'
            else:
                html += '<div class="placeholder">No Image</div>'
            html += f'<div class="item-name">{item.get("item_name", "")}</div>'
            if item.get("brand"):
                html += f'<div class="brand">{item["brand"]}</div>'
            if show_prices:
                html += f'<div class="price">₹ {float(item.get("price", 0)):.2f}</div>'
            if show_item_code:
                html += f'<div class="item-code">{item.get("item_code", "")}</div>'
            if show_stock:
                html += f'<div class="stock">Stock: {item.get("stock_qty", 0)}</div>'
            html += '</div></td>'
            items_in_row += 1
            if items_in_row == 3:
                html += '</tr>'
                items_in_row = 0
        if items_in_row > 0:
            while items_in_row < 3:
                html += '<td></td>'
                items_in_row += 1
            html += '</tr>'
        html += '</table></div>'
        html += f'<div class="page-footer">Page {page_num} of {total_pages}</div>'
        html += '</div>'

    html += "</body></html>"
    return html
