import frappe
from frappe import auth
from frappe.utils import cint
from frappe.utils.nestedset import get_root_of
from erpnext.stock.utils import scan_barcode
from typing import Dict, Optional
from urllib.parse import quote
from frappe.utils.pdf import get_pdf
from frappe.model.document import Document
from frappe.utils import random_string
import json
import requests
from frappe.utils import get_url
import time


@frappe.whitelist()
def get_inspection_form_pdf(docname):
	res = {}
	pdf_file = frappe.get_print(doctype="Inspection Form",name=docname, print_format="Inspection Report Format", as_pdf=True)
	res["filename"] = f'{docname}.pdf'
	res["filecontent"] = pdf_file
	res["type"] =  'pdf'
	frappe.response["message"] = res

@frappe.whitelist(allow_guest=True)
def login(usr, pwd):
	try:
		login_manager = frappe.auth.LoginManager()
		login_manager.authenticate(user=usr, pwd=pwd)
		login_manager.post_login()
	except frappe.exceptions.AuthenticationError:
		frappe.clear_messages()
		frappe.local.response["message"] = {
			"success_key":0,
			"message":"Authentication Error!"
		}

		return

	api_generate = generate_keys(frappe.session.user)
	user = frappe.get_doc('User', frappe.session.user)

	frappe.response["message"] = {
		"success_key":1,
		"message":"Authentication success",
		"sid":frappe.session.sid,
		"api_key":user.api_key,
		"api_secret":api_generate,
		"username":user.username,
		"email":user.email
	}

def generate_keys(user):
	user_details = frappe.get_doc('User', user)
	api_secret = frappe.generate_hash(length=15)

	if not user_details.api_key:
		api_key = frappe.generate_hash(length=15)
		user_details.api_key = api_key

	user_details.api_secret = api_secret
	user_details.save()

	return api_secret

@frappe.whitelist(allow_guest=True)
def signup(**kwargs):
	data = {"message":""}
	if not kwargs["first_name"]:
		data["message"] = "Name cannot be null"
		return data

	if not kwargs["email"]:
		data["message"] = "Email cannot be null"
		return data

	if not kwargs["password"]:
		data["message"] = "Password cannot be null"
		return data

	if frappe.db.get_value("User", kwargs["email"]):
		data["message"] = "Email Id Already Exists"
		return data

	user = frappe.new_doc("User")
	user.email = kwargs["email"]
	user.first_name = kwargs["first_name"]
	user.send_welcome_email = 0
	user.user_type = 'System User'

	user.save(ignore_permissions=True)
	user.new_password = kwargs["password"]
	user.save(ignore_permissions = True)
	user.add_roles('System Manager')

	data["message"] = "Account Created, Please Login"

	frappe.response["message"] = {
		"success_key" : 1,
		"message" : data["message"]
	}

@frappe.whitelist()
def search_for_serial_or_batch_or_barcode_number(search_value: str) -> Dict[str, Optional[str]]:
	return scan_barcode(search_value)

def search_by_term(search_term):
	result = search_for_serial_or_batch_or_barcode_number(search_term) or {}
	item_code = result.get("item_code", search_term)
	serial_no = result.get("serial_no", "")
	batch_no = result.get("batch_no", "")
	barcode = result.get("barcode", "")
	if not result:
		return
	item_doc = frappe.get_doc("Item", item_code)
	if not item_doc:
		return
	item = {
		"barcode": barcode,
		"batch_no": batch_no,
		"description": item_doc.description,
		"is_stock_item": item_doc.is_stock_item,
		"item_code": item_doc.name,
		"item_image": item_doc.image,
		"item_name": item_doc.item_name,
		"serial_no": serial_no,
		"stock_uom": item_doc.stock_uom,
		"uom": item_doc.stock_uom,
	}
	if barcode:
		barcode_info = next(filter(lambda x: x.barcode == barcode, item_doc.get("barcodes", [])), None)
		if barcode_info and barcode_info.uom:
			uom = next(filter(lambda x: x.uom == barcode_info.uom, item_doc.uoms), {})
			item.update(
				{
					"uom": barcode_info.uom,
					"conversion_factor": uom.get("conversion_factor", 1),
				}
			)

	item_stock_qty = frappe.db.get_value("Bin", {"item_code":item_code},"actual_qty")
	item_stock_qty = item_stock_qty if item_stock_qty else 0 // item.get("conversion_factor", 1)
	item.update({"actual_qty": item_stock_qty})

	price = frappe.get_list(
		doctype="Item Price",
		filters={
			"item_code": item_code,
		},
		fields=["uom", "currency", "price_list_rate"],
	)

	def __sort(p):
		p_uom = p.get("uom")
		if p_uom == item.get("uom"):
			return 0
		elif p_uom == item.get("stock_uom"):
			return 1
		else:
			return 2

	# sort by fallback preference. always pick exact uom match if available
	price = sorted(price, key=__sort)
	if len(price) > 0:
		p = price.pop(0)
		item.update(
			{
				"currency": p.get("currency"),
				"price_list_rate": p.get("price_list_rate"),
			}
		)
	return {"items": [item]}

def add_search_fields_condition(search_term):
	condition = ""
	search_fields = frappe.get_all("POS Search Fields", fields=["fieldname"])
	if search_fields:
		for field in search_fields:
			condition += " or item.`{0}` like {1}".format(
				field["fieldname"], frappe.db.escape("%" + search_term + "%")
			)
	return condition

def get_conditions(search_term):
	condition = "("
	condition += """item.name like {search_term}
		or item.item_name like {search_term}""".format(
		search_term=frappe.db.escape("%" + search_term + "%")
	)
	condition += add_search_fields_condition(search_term)
	condition += ")"

	return condition

@frappe.whitelist()
def get_items(start, page_length, item_group, search_term="", warehouse=""):
	# warehouse, hide_unavailable_items = frappe.db.get_value(
	#   "POS Profile", pos_profile, ["warehouse", "hide_unavailable_items"]
	# )
	hide_unavailable_items =False
	result = []

	if search_term:
		result = search_by_term(search_term) or []
		if result:
			return result

	if not frappe.db.exists("Item Group", item_group):
		item_group = get_root_of("Item Group")

	condition = get_conditions(search_term)
	# condition += get_item_group_condition(pos_profile)
	lft, rgt = frappe.db.get_value("Item Group", item_group, ["lft", "rgt"])
	bin_join_selection, bin_join_condition = "", ""

	if hide_unavailable_items:
		bin_join_selection = ", `tabBin` bin"
		bin_join_condition = (
			"AND bin.item_code = item.name AND bin.actual_qty > 0"
		)

	items_data = frappe.db.sql(
		"""
		SELECT
			item.name AS item_code,
			item.item_name,
			item.description,
			item.stock_uom,
			item.image AS item_image,
			item.is_stock_item

		FROM
			`tabItem` item {bin_join_selection}
		WHERE
			item.disabled = 0
			AND item.has_variants = 0
			AND item.is_sales_item = 1
			AND item.is_stock_item = 1
			AND item.is_fixed_asset = 0
			AND item.item_group in (SELECT name FROM `tabItem Group` WHERE lft >= {lft} AND rgt <= {rgt})
			AND {condition}
			{bin_join_condition}
		ORDER BY
			item.name asc
		LIMIT
			{page_length} offset {start}""".format(
			start=cint(start),
			page_length=cint(page_length),
			lft=cint(lft),
			rgt=cint(rgt),
			condition=condition,
			bin_join_selection=bin_join_selection,
			bin_join_condition=bin_join_condition,
		),
		as_dict=1,
	)

	if items_data:
		items = [d.item_code for d in items_data]
		item_prices_data = frappe.get_all(
			"Item Price",
			fields=["item_code", "price_list_rate", "currency"],
			filters={"item_code": ["in", items]},
		)

		item_prices = {}
		for d in item_prices_data:
			item_prices[d.item_code] = d

		for item in items_data:
			item_code = item.item_code
			item_price = item_prices.get(item_code) or {}
			is_qty_available = frappe.db.get_value("Bin", {"item_code":item_code},["actual_qty", "warehouse"])

			if warehouse:
				is_qty_available = frappe.db.get_value("Bin", {"item_code":item_code, "warehouse":warehouse},["actual_qty", "warehouse"])

			item_stock_qty, bin_warehouse = is_qty_available if is_qty_available else [False,False]

			if not item_stock_qty:
				item_stock_qty = 0

			if not bin_warehouse:
				bin_warehouse= None

			row = {}
			row.update(item)
			row.update(
				{
					"price_list_rate": item_price.get("price_list_rate"),
					"currency": item_price.get("currency"),
					"actual_qty": item_stock_qty,
					"warehouse": bin_warehouse
				}
			)
			result.append(row)

	return {"items": result}






@frappe.whitelist(allow_guest=True)
def get_customer_details(customer_id):
	# Check if customer is enabled
	customer = frappe.get_doc("Customer", customer_id)

	if customer.disabled:
		frappe.throw("Customer is disabled.")

	# Extracting credit limits from the child table
	credit_limits = [{"credit_limit": cl.credit_limit} for cl in customer.credit_limits]

	# Fetch Customer Details
	data = {
		"customer_id": customer.name,
		"customer_name": customer.customer_name,
		"customer_group": customer.customer_group,
		"customer_phone": customer.mobile_no,
		"customer_email": customer.email_id,
		"credit_limits": credit_limits,  # List of credit limits from the child table
		"total_sales_orders": frappe.db.count("Sales Order", filters={"customer": customer.name}),
		"total_sales_invoices": frappe.db.count("Sales Invoice", filters={"customer": customer.name}),
	}

	# Calculating Total Invoice Amount and Outstanding
	invoices = frappe.get_all(
		"Sales Invoice",
		filters={"customer": customer.name, "docstatus": 1},
		fields=["name", "grand_total", "outstanding_amount", "posting_date", "due_date", "docstatus"],
	)

	# Summing invoice amounts and outstanding amounts
	data["total_invoice_amount"] = sum(inv.grand_total for inv in invoices)
	data["total_outstanding"] = sum(inv.outstanding_amount for inv in invoices)

	# Build Sales Invoice Data with Outstanding Amount
	data["sales_invoices"] = []
	for inv in invoices:
		data["sales_invoices"].append({
			"invoice_id": inv.name,
			"date": inv.posting_date,
			"workflow_status": inv.get("workflow_state", "N/A"),
			"docstatus": inv.docstatus,
			"grand_total": inv.grand_total,
			"outstanding_amount": inv.outstanding_amount,
			"due_date": inv.due_date,
			"payment_status": "Paid" if inv.outstanding_amount == 0 else "Unpaid"
		})

	# Fetch Payment Entries and include Paid Amount
	payment_entries = frappe.get_all(
		"Payment Entry",
		filters={"party": customer.name, "party_type": "Customer"},
		fields=["name", "reference_no", "party", "paid_amount"]
	)

	data["payment_entries"] = [{
		"payment_entry_id": entry.name,
		"transaction_reference": entry.reference_no,
		"party_id": entry.party,
		"paid_amount": entry.paid_amount,
		"payment_reference_type": entry.get("reference_type"),
		"payment_reference_name": entry.get("reference_name")
	} for entry in payment_entries]

	# Salespersons and Addresses
	data["sales_persons_involved"] = [sp.sales_person for sp in customer.sales_team]
	data["addresses"] = frappe.get_all(
		"Address",
		filters={"link_name": customer.name},
		fields=["address_line1", "city", "country"]
	)

	# Payment Terms Template
	data["payment_terms_template"] = customer.payment_terms

	return data






@frappe.whitelist()
def update_item_price(item_code, price_type, price, uom):
	if item_code and price_type and price and uom:
		# Check if Item Price with this item_code and price_list does not exist
		if not frappe.db.exists("Item Price", {"item_code": item_code, "price_list": price_type}):
			# If no item price exists, create a new one
			item_price_doc = frappe.new_doc("Item Price")
			item_price_doc.item_code = item_code
			item_price_doc.price_list_rate = float(price)
			item_price_doc.uom = uom
			# Set price_list based on price_type and other attributes
			if price_type == "Standard Buying":
				item_price_doc.buying = 1
				item_price_doc.price_list = "Standard Buying"
			elif price_type == "Standard Selling":
				item_price_doc.selling = 1
				item_price_doc.price_list = "Standard Selling"
			# Save the new item price document
			item_price_doc.save()
			frappe.msgprint("Item Price updated")
		else:
			# If item price exists, update it
			item = frappe.get_doc("Item Price", {"item_code": item_code, "price_list": price_type})
			item.price_list_rate = float(price)
			item.save()
			frappe.msgprint("Item Price Created")





@frappe.whitelist()
def give_mobile_app_access(doc):
	doc = json.loads(doc)
	"""
	Triggered when the checkbox 'Give Mobile App Access' is checked on a Customer.
	"""
	if doc.get("custom_give_mobile_app_access"):
		# Generate default password
		default_password = "orderit@123"

		# Create User
		email_id = doc.get("email_id")
		if not email_id:
			frappe.throw("Customer does not have an email address. Please provide an email to proceed.")

		if not frappe.db.exists("User", email_id):
			user = frappe.get_doc({
				"doctype": "User",
				"email": email_id,
				"first_name": doc.get("customer_name"),
				"send_welcome_email": 0,  # Disable standard welcome email
				"new_password": default_password,
				"role_profile_name": "Customer",
			})
			user.insert()

			customer_name = doc.get("customer_name")
			# Send app download link email
			company_name = frappe.db.get_single_value("Global Defaults", "default_company")

			send_app_download_email(email_id,default_password,company_name)
			frappe.msgprint(f"App download email sent to {email_id}")


			custom_company = doc.get("custom_company")
			# Create user info in external system
			create_user_in_external_system(email_id, customer_name, custom_company)
			frappe.msgprint(f"User created in the external system for {email_id}")


def send_app_download_email(email, password, company_name):
    """
    Sends a welcome email with the mobile app download links and login credentials, including a reset password link.
    """
    user = frappe.get_doc("User", email)
    reset_password_link = get_url(f"/update-password?key={user.reset_password()}")

    subject = f"Welcome to {company_name} B2B Storefront"

    message = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
      <meta charset="UTF-8">
      <title>Welcome Email</title>
      <meta name="viewport" content="width=device-width, initial-scale=1.0">
    </head>
    <body style="font-family: 'Roboto', Arial, sans-serif; background-color: #f5f7fa; margin: 0; padding: 0; color: #333;">

      <div style="max-width: 600px; background-color: #ffffff; margin: 40px auto; padding: 40px 30px; border-radius: 12px; box-shadow: 0 8px 24px rgba(0,0,0,0.08);">

        <p style="margin: 0 0 15px 0;">Dear Sir,</p>

        <p style="margin: 0 0 15px 0;">Welcome to the <strong>{company_name}</strong> B2B Storefront Portal!</p>

        <p style="margin: 0 0 15px 0;">With our mobile app, you can effortlessly place orders with <strong>{company_name}</strong>, browse through our product catalog, and stay updated on the latest offers and schemes.</p>

        <p style="margin: 0 0 15px 0;">You can also track your past orders, view invoices, monitor payments, and even request customized quotes — all in just a few taps.</p>

        <p style="margin: 0 0 15px 0;"><strong>Let's get started:</strong></p>

        <p style="margin: 0 0 15px 0;">Please download the mobile app from the links below:</p>

        <div style="text-align: center; margin: 30px 0;">
          <a href="https://play.google.com/store/apps/details?id=com.expofoods.orderit" style="display: inline-block; margin: 10px;">
            <img src="https://upload.wikimedia.org/wikipedia/commons/7/78/Google_Play_Store_badge_EN.svg" alt="Get it on Google Play" style="width: 160px; height: 50px; object-fit: contain;">
          </a>
          <a href="https://developer.apple.com/assets/elements/badges/download-on-the-app-store.svg" style="display: inline-block; margin: 10px;">
            <img src="https://developer.apple.com/assets/elements/badges/download-on-the-app-store.svg" alt="Download on the App Store" style="width: 160px; height: 50px; object-fit: contain;">
          </a>
        </div>

        <div style="background-color: #f0f2f5; padding: 15px 20px; border-radius: 8px; margin: 20px 0; font-size: 15px; line-height: 1.6;">
          <strong>Login Details:</strong><br>
          Email: {email}<br>
          Password: <strong>{password}</strong><br><br>
          You can reset your password from <a href="{reset_password_link}" style="color: #007BFF; text-decoration: none;">this link</a>.
        </div>

        <p style="margin: 0 0 15px 0;">Happy Ordering!!</p>

        <p style="margin: 0 0 15px 0;"><strong>{company_name}</strong></p>

        <div style="margin-top: 30px; text-align: center; font-size: 13px; color: #777;">
          Powered by
          <div>
            <a href="https://prosessed.com" target="_blank">
              <img src="https://www.prosessed.ai/_next/static/media/happy.b5757097.svg" alt="Prosessed Logo" style="width: 120px; margin-top: 10px;">
            </a>
          </div>
        </div>

      </div>

    </body>
    </html>
    """

    frappe.sendmail(
        recipients=email,
        subject=subject,
        message=message,
        now=True
    )












def create_user_in_external_system(email, customer_name, company):
	"""
	Create the user info in an external system.
	"""
	headers = {
		"Authorization": "token d2d8d7bec18d904:639c44986beeba8",
		"Content-Type": "application/json",
	}

	# Check if the company exists in the external system
	business_url = "https://app.prosessed.com/api/resource/Business"
	business_response = requests.get(business_url, headers=headers)

	if business_response.status_code != 200:
		frappe.log_error(f"Failed to fetch businesses: {business_response.text}", "External System Business Check")
		frappe.throw("Failed to verify businesses in external system. Please contact the administrator.")


	businesses = business_response.json().get("data", [])
	businesses_list = []

	for row in businesses:
		businesses_list.append(row.get("name"))

	current_url = frappe.utils.get_url()
	# Check if the company exists
	if company not in businesses_list:
		# Create the company in the external system
		create_business_payload = {
			"business_name": company,
			"custom_portal_link": current_url
		}
		create_business_response = requests.post(business_url, json=create_business_payload, headers=headers)

		if create_business_response.status_code != 200:
			frappe.log_error(f"Failed to create business: {create_business_response.text}", "External System Business Creation")
			frappe.throw("Failed to create business in external system. Please contact the administrator.")
		frappe.msgprint(f"Business '{company}' created successfully in the external system.")


	# Create the user in the external system
	user_url = "https://app.prosessed.com/api/resource/All User Master"
	user_payload = {
		"email_id": email,
		"full_name": customer_name,
		"type_of_user": "External",
		"company_name": company,
		"company_url": current_url
	}

	user_response = requests.post(user_url, json=user_payload, headers=headers)
	if user_response.status_code != 200:
		frappe.log_error(f"Failed to create user in external system: {user_response.text}", "External System User Creation")
		frappe.throw("Failed to create user in external system. Please contact the administrator.")
	frappe.msgprint(f"User '{email}' created successfully in the external system.")



@frappe.whitelist()
def get_last_buying_price(item_code):
    result = frappe.db.sql("""
        SELECT poi.rate
        FROM `tabPurchase Order Item` poi
        JOIN `tabPurchase Order` po ON po.name = poi.parent
        WHERE poi.item_code = %(item_code)s
			AND po.docstatus = 1
        ORDER BY po.transaction_date DESC, po.creation DESC
        LIMIT 1
    """, {"item_code": item_code}, as_dict=True)

    return result[0].rate if result else 0


@frappe.whitelist()
def get_average_buying_price(item_code):
    result = frappe.db.sql("""
        SELECT AVG(poi.rate) as avg_rate
        FROM `tabPurchase Order Item` poi
        JOIN `tabPurchase Order` po ON po.name = poi.parent
        WHERE poi.item_code = %(item_code)s
			AND po.docstatus = 1
    """, {"item_code": item_code}, as_dict=True)

    return result[0].avg_rate if result and result[0].avg_rate else 0


@frappe.whitelist()
def update_email_status(doctype, doc_names):
    """
    Update email status from Communication records for Sales Order or Sales Invoice.

    Args:
        doctype: "Sales Order" or "Sales Invoice"
        doc_names: List of document names (JSON string or list)

    Returns:
        dict: Status with count of updated records
    """
    try:
        # Convert JSON string to list if needed
        if isinstance(doc_names, str):
            import json
            doc_names = json.loads(doc_names)

        # Validate doctype
        if doctype not in ["Sales Order", "Sales Invoice"]:
            return {
                "success": False,
                "error": "Invalid doctype. Only Sales Order and Sales Invoice allowed."
            }

        updated_count = 0

        for doc_name in doc_names:
            # Get the latest email communication for this document
            communication = frappe.get_all(
                "Communication",
                filters={
                    "reference_doctype": doctype,
                    "reference_name": doc_name,
                    "communication_medium": "Email"
                },
                fields=["name", "recipients", "communication_date", "status", "delivery_status", "read_by_recipient_on"],
                order_by="communication_date desc",
                limit=1
            )

            # Get document
            doc = frappe.get_doc(doctype, doc_name)

            if communication:
                # Email was sent - update fields from Communication
                comm = communication[0]
                doc.custom_email_status = "Sent"
                doc.custom_sent_to = comm.get("recipients", "")
                doc.custom_sent_on = comm.get("communication_date")
                doc.custom_communication_status = comm.get("delivery_status", "Sent")
                doc.custom_link_to_communication = comm.get("name")
                doc.custom_read_receipt_on = comm.get("read_by_recipient_on", "")
            else:
                # No email sent - set as Unsent
                doc.custom_email_status = "Unsent"
                doc.custom_sent_to = ""
                doc.custom_sent_on = ""
                doc.custom_communication_status = "Unsent"
                doc.custom_link_to_communication = ""
                doc.custom_read_receipt_on = ""

            # Save without validation for speed
            doc.db_update()
            updated_count += 1

        frappe.db.commit()

        return {
            "success": True,
            "updated_count": updated_count
        }

    except Exception as e:
        frappe.log_error(message=str(e), title="Update Email Status Error")
        return {
            "success": False,
            "error": str(e)
        }


GOOGLE_MAPS_API_KEY = 'AIzaSyAmId3xR3vI4Rf3lCdbJhA4sBvriKio_6s'

@frappe.whitelist()
def update_place_id(lat: float = None, long: float = None):
    """
    Fetch Google Place ID for a given latitude and longitude
    and save it in the current Address document (based on lat/long match).

    Args:
        lat (float): Latitude
        long (float): Longitude

    Returns:
        dict: Result message and saved place_id
    """
    try:
        if not lat or not long:
            return {"status": False, "message": "Latitude and Longitude are required"}

        # Get place ID from Google Geocoding API
        url = f"https://maps.googleapis.com/maps/api/geocode/json?latlng={lat},{long}&key={GOOGLE_MAPS_API_KEY}"
        res = requests.get(url)
        data = res.json()

        if data.get("status") != "OK" or not data.get("results"):
            frappe.logger().error(f"Google Geocode API Error: {data}")
            return {"status": False, "message": "No place found for given coordinates"}

        place_id = data["results"][0].get("place_id")

        # Find address doc with same lat/long (to update)
        address = frappe.db.get_value(
            "Address",
            {"custom_latitude": lat, "custom_longitude": long},
            "name"
        )

        if not address:
            return {
                "status": False,
                "message": "No Address found with matching latitude and longitude"
            }

        # Save the place ID
        frappe.db.set_value("Address", address, "custom_google_map_link", place_id)
        frappe.db.commit()

        return {
            "status": True,
            "message": f"Place ID updated successfully for Address {address}",
            "place_id": place_id,
            "address": address
        }

    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Update Address Place ID Error")
        return {"status": False, "message": str(e)}


<<<<<<< HEAD
@frappe.whitelist()
def calculate_custom_sales_uom_qty(doc, method=None):
    """
    Auto-calculate custom_sales_uom_qty for each Sales Order Item
    as: actual_qty / conversion_factor
    """
    for item in doc.items:
        if item.actual_qty and item.conversion_factor:
            item.custom_sales_uom_qty = item.actual_qty / item.conversion_factor
        else:
            item.custom_sales_uom_qty = 0.0  # or None
=======


# @frappe.whitelist()
# def bulk_sync_address_geolocation():
#     """
#     Bulk sync geolocation for Address records using Google Maps Geocoding API.
#     - Fills: custom_latitude, custom_longitude, custom_google_map_link (stores place_id)
#     - Skips addresses that already have a Google Map link.
#     - Logs errors using frappe.log_error().
#     """

#     if not GOOGLE_MAPS_API_KEY:
#         frappe.throw("Please set your Google Maps API key in site_config.json or frappe.conf.")

#     addresses = frappe.get_all(
#         "Address",
#         fields=[
#             "name",
#             "address_line1",
#             "address_line2",
#             "city",
#             "state",
#             "country",
#             "custom_google_map_link",
#         ],
#     )

#     updated = 0
#     skipped = 0
#     failed = 0

#     for addr in addresses:
#         try:
#             # Skip if already has a Google Map Link
#             if addr.custom_google_map_link:
#                 skipped += 1
#                 continue

#             # Build full address string
#             full_address = ", ".join(filter(None, [
#                 addr.address_line1,
#                 addr.address_line2,
#                 addr.city,
#                 addr.state,
#                 addr.country
#             ]))

#             if not full_address.strip():
#                 skipped += 1
#                 frappe.log_error(f"Empty address for {addr.name}", "Bulk Geolocation Skipped")
#                 continue

#             # Hit Google Geocode API
#             url = "https://maps.googleapis.com/maps/api/geocode/json"
#             params = {"address": full_address, "key": GOOGLE_MAPS_API_KEY}

#             response = requests.get(url, params=params)
#             data = response.json()

#             if not data.get("results"):
#                 failed += 1
#                 frappe.log_error(
#                     f"No geocode found for {addr.name} ({full_address})\nResponse: {data}",
#                     "Bulk Geolocation Missing Result"
#                 )
#                 continue

#             result = data["results"][0]
#             location = result.get("geometry", {}).get("location", {})
#             place_id = result.get("place_id")

#             # Update address record
#             frappe.db.set_value("Address", addr.name, {
#                 "custom_latitude": location.get("lat"),
#                 "custom_longitude": location.get("lng"),
#                 "custom_google_map_link": place_id
#             })

#             updated += 1

#             # small delay to avoid API rate limit
#             time.sleep(0.2)

#         except Exception as e:
#             failed += 1
#             frappe.log_error(
#                 f"Error while geocoding {addr.name}: {frappe.get_traceback()}",
#                 "Bulk Geolocation Error"
#             )

#     frappe.db.commit()

#     summary = f"✅ {updated} updated | ⚙️ {skipped} skipped | ❌ {failed} failed"
#     frappe.log_error(summary, "Bulk Geolocation Summary")

#     return summary





@frappe.whitelist()
def start_bulk_sync_address_geolocation(batch_size: int = 50):
    """
    Enqueue background job for bulk syncing address geolocations.
    """
    frappe.enqueue(
        "prosessed_order.api.bulk_sync_address_geolocation",
        queue="long",
        batch_size=batch_size,
        job_name="Bulk Address Geolocation Sync"
    )
    return "⏳ Geolocation sync job has been queued successfully."


def bulk_sync_address_geolocation(batch_size: int = 50):
    """
    Bulk sync geolocation for Address records using Google Maps Geocoding API.
    Optimized to run in batches and avoid timeouts.
    """

    if not GOOGLE_MAPS_API_KEY:
        frappe.throw("Please set your Google Maps API key in site_config.json or frappe.conf.")

    addresses = frappe.get_all(
        "Address",
        fields=[
            "name",
            "address_line1",
            "address_line2",
            "city",
            "state",
            "country",
            "custom_google_map_link",
        ],
        limit_page_length=0
    )

    total = len(addresses)
    frappe.log_error(f"Starting geolocation sync for {total} addresses", "Bulk Geolocation Start")

    updated, skipped, failed = 0, 0, 0

    for i in range(0, total, batch_size):
        batch = addresses[i:i + batch_size]

        for addr in batch:
            try:
                # Skip if already has Google Map Link
                if addr.custom_google_map_link:
                    skipped += 1
                    continue

                # Build full address string
                full_address = ", ".join(filter(None, [
                    addr.address_line1,
                    addr.address_line2,
                    addr.city,
                    addr.state,
                    addr.country
                ]))

                if not full_address.strip():
                    skipped += 1
                    continue

                # Call Google API
                result = call_google_geocode(full_address)
                if not result:
                    failed += 1
                    continue

                location = result.get("geometry", {}).get("location", {})
                place_id = result.get("place_id")

                frappe.db.set_value("Address", addr.name, {
                    "custom_latitude": location.get("lat"),
                    "custom_longitude": location.get("lng"),
                    "custom_google_map_link": place_id
                })

                updated += 1
                time.sleep(0.15)  # respect API limits

            except Exception as e:
                failed += 1
                frappe.log_error(frappe.get_traceback(), f"Error geocoding {addr.name}")

        frappe.db.commit()
        frappe.publish_realtime("bulk_geolocation_progress", {"done": i + len(batch), "total": total})

    summary = f"✅ {updated} updated | ⚙️ {skipped} skipped | ❌ {failed} failed"
    frappe.log_error(summary, "Bulk Geolocation Summary")

    return summary


def call_google_geocode(full_address, retries=3):
    """Make a Google Maps Geocoding API call with retry & backoff."""
    url = "https://maps.googleapis.com/maps/api/geocode/json"
    params = {"address": full_address, "key": GOOGLE_MAPS_API_KEY}

    for attempt in range(retries):
        try:
            resp = requests.get(url, params=params, timeout=10)
            data = resp.json()

            if data.get("status") == "OK" and data.get("results"):
                return data["results"][0]

            # Retry on temporary quota/rate issues
            if data.get("status") in ["OVER_QUERY_LIMIT", "RESOURCE_EXHAUSTED"]:
                time.sleep(2 ** attempt)
                continue

            frappe.log_error(f"Failed geocoding: {full_address}\nResponse: {data}", "Geocode Error")
            return None

        except requests.RequestException:
            time.sleep(2 ** attempt)

    return None
>>>>>>> 27b102e6755b8bae325c3d6a8bec0f7b43bad63d
