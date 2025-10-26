app_name = "prosessed_order"
app_title = "Prosessed Order"
app_publisher = "Prosessed"
app_description = "A Frappe app with stock and selling module cusotomization for ERPNext"
app_email = "care@prosessed.com"
app_license = "mit"
# required_apps = []

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
app_include_css = "/assets/prosessed_order/css/prosessed_order.css"
# app_include_js = "/assets/prosessed_order/js/prosessed_order.js"

# include js, css files in header of web template
# web_include_css = "/assets/prosessed_order/css/prosessed_order.css"
# web_include_js = "/assets/prosessed_order/js/prosessed_order.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "prosessed_order/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
doctype_js = {
                "Sales Order" : "public/js/sales_order.js",
                "Sales Invoice" : "public/js/sales_invoice.js",
                "Item" : "public/js/items.js",
                "Customer" : "public/js/customer.js",
                "Purchase Order" : "public/js/purchase_order_item.js",
                "Purchase Receipt" : "public/js/purchase_receipt_item.js"
			}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
doctype_list_js = {
    "Sales Order": "public/js/sales_order_list.js",
    "Sales Invoice": "public/js/sales_invoice_list.js",
    "Address":"public/js/address.js"

}

# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# fixtures = [{"doctype": "Print Format", "filters":[["disabled","=", 0]]}, {"doctype": "Role", "filters": [["is_custom", "=", 1]]}]
# fixtures = [{"doctype": "Client Script", "filters":[["enabled","=", 1]]}]
# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "prosessed_order/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "prosessed_order.utils.jinja_methods",
# 	"filters": "prosessed_order.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "prosessed_order.install.before_install"
# after_install = "prosessed_order.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "prosessed_order.uninstall.before_uninstall"
# after_uninstall = "prosessed_order.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "prosessed_order.utils.before_app_install"
# after_app_install = "prosessed_order.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "prosessed_order.utils.before_app_uninstall"
# after_app_uninstall = "prosessed_order.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "prosessed_order.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# DocType Class
# ---------------
# Override standard doctype classes

# override_doctype_class = {
# 	"ToDo": "custom_app.overrides.CustomToDo"
# }

# Document Events
# ---------------
# Hook on document methods and events
# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"prosessed_order.tasks.all"
# 	],
# 	"daily": [
# 		"prosessed_order.tasks.daily"
# 	],
# 	"hourly": [
# 		"prosessed_order.tasks.hourly"
# 	],
# 	"weekly": [
# 		"prosessed_order.tasks.weekly"
# 	],
# 	"monthly": [
# 		"prosessed_order.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "prosessed_order.install.before_tests"

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "prosessed_order.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "prosessed_order.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["prosessed_order.utils.before_request"]
# after_request = ["prosessed_order.utils.after_request"]

# Job Events
# ----------
# before_job = ["prosessed_order.utils.before_job"]
# after_job = ["prosessed_order.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"prosessed_order.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }




doc_events = {
    "Sales Order": {
        # "validate": [
        #     "prosessed_order.crud_events.calculate_gross_profit",
        #     "prosessed_order.api.calculate_custom_sales_uom_qty"
        # ]
        "validate": "prosessed_order.crud_events.calculate_gross_profit"
    },
    "Batch": {
        "before_save": "prosessed_order.crud_events.before_save_batch"
    },
    # "Sales Invoice": {
    #     "validate":[ "prosessed_order.crud_events.update_sales_order_workflow_state",
    #                 "prosessed_order.api.calculate_custom_sales_uom_qty"],
             
    #     "on_submit": "prosessed_order.crud_events.calculate_sales_invoice_gross_profit",
    #     "after_submit": [
    #         "prosessed_order.crud_events.calculate_gross_profit",
    #         "prosessed_order.crud_events.update_sales_order_workflow_state"
    #     ]
    # },
    "Sales Invoice": {
        "validate":"prosessed_order.crud_events.update_sales_order_workflow_state",
             
        "on_submit": "prosessed_order.crud_events.calculate_sales_invoice_gross_profit",
        "after_submit": [
            "prosessed_order.crud_events.calculate_gross_profit",
            "prosessed_order.crud_events.update_sales_order_workflow_state"
        ]
    },
    "Quotation": {
        "before_save": "prosessed_order.utils.before_save_quotation"
    },
    "Purchase Receipt": {
	    "before_submit": "prosessed_order.crud_events.create_item_wise_batch",
        "on_submit": "prosessed_order.crud_events.update_purchase_order_workflow_state",
	    "on_update_after_submit": "prosessed_order.crud_events.update_purchase_order_workflow_state"

	},

	"Stock Entry": {
		"validate" : "prosessed_order.crud_events.create_batch",
		# "before_submit" : "prosessed_order.crud_events.create_item_wise_batch",
	},
    
}





fixtures = [
#     {
#         "dt": "Client Script",
#         "filters": {
#             "name": ["in", [
#                 "Sales Invoice - Client",
#                 "Purchase Order - Client",
#                 "Purchase Order - Client",
#                 "Stock Entry - Client",
#                 "Non GST Customers - Sales Order",
#                 "Non GST Customers - Sales Invoice",
#                 "Non GST Supplier - Purchase Order",
#                 "Non GST Supplier - Purchase Invoice",
#                 "Fetch si sales qty",
#                 "Fetch so sales qty"
#             ]]
#         }
#     },
    {
        "dt": "Role",
        "filters": {
            "name": ["in", [
                "Driver",
                "Warehouse Manager",
                "Office Staff",
                "Sales Rep"
            ]]
        }
    },
    {
        "dt": "Role Profile",
        "filters": {
            "name": ["in", [
                "Customer",
		"Delivery Driver",
        "Sales Rep"
            ]]
        }
    },
    {
        "dt": "Workflow Action Master"
    },
    {
        "dt": "Workflow State"
    },
    {
        "dt": "Workflow",
        "filters": {
            "name": ["in", [
                "Sales Invoice Flow",
                "Sales Order Flow",
                "PO workflow",
                "Sales Rep"
            ]]
        }
    },
    {
        "dt": "Customer Group",
        "filters": {
            "name": ["in", [
                "Non GST Customer"
            ]]
        }
    },
    {
        "dt": "Workspace",
        "filters": {
            "name": ["in", [
                "Stock"
            ]]
        }
    },
    {
        "dt": "Supplier Group",
        "filters": {
            "name": ["in", [
                "Non GST Suppliers"
            ]]
        }
    },
    {
        "dt": "Property Setter",
        "filters": {
            "name": ["in", [
                "Sales Invoice-naming_series-default",
                "Sales Invoice-naming_series-options",
                "Sales Invoice-disable_rounded_total-default",
                "Sales Order-disable_rounded_total-default"
            ]]
        }
    },
    {
        "dt": "Number Card",
        "filters": {
            "label": ["in", [
                # "Gross Profit This Month",
                "Sales Invoice Till Date",
                "Sales order Till Date",
                "Sales Invoice This Month",
                "Sales order This Month",
                "No Of Orders",
                "No Of Invoices"
            ]]
        }
    },
    {
        "dt": "Dashboard Chart",
        "filters": {
            "is_standard": 0,
            "name": ["in", [
                "Sales Order Value Monthly",

            ]]
        }
    },
    {
        "dt": "Report",
        "filters": {
            "name": ["in", [
                "Top Selling Items",
                "Less Selling Items",
                "Overstock Items",
                "Under Stock Items",
                "Current Stock and Sales Movement",
                "Customer Wise Gross Profit",
                "Monthly Wise Gross Profit",
                "Sales Rep Wise Gross Profit",
                "Item Group Wise Gross Profit",
                "Invoice Wise Gross Profit",
                "Purchase Order Consumption",
                "Batches Expiring in 90 Days"
            ]]
        }
    },
    {
        "dt": "Custom Field",
        "filters": {
            "name": ["in", [
                "Sales Order-custom_name",
                "Sales Order-custom_gross_profit_percent",
                "Sales Order-custom_order_source",
                "Sales Order-custom_note",
                "Sales Order-custom_cash_sales_customer_note",
                "Sales Order-custom_gross_profit_",
                "Sales Order-custom_gross_profit",
                "Sales Order-custom_old_id",
                # "Sales Order-custom_item_card",
                "Sales Order-custom_section_break_mvzlw",
                "Sales Order-custom_sales_rep",
                "Sales Order Item-custom_item_detail_notes",
                "Sales Order-custom_field_visit",
                "Sales Order-custom_city",
                "Sales Order-custom_link_to_communication",
                "Sales Order-custom_email_status",
                "Sales Order-custom_communication_status",
                "Sales Order-custom_sent_to",
                "Sales Order-custom_sent_on",
                "Sales Order-custom_read_receipt_on",
                "Sales Order-custom_email_status",
                "Sales Order Item-custom_sales_uom_qty",
                
                "Address-custom_note",

                "Batch-custom_vendor_batch",

                "Customer-custom_xero_contact_id",
                "Customer-custom_old_id",
                "Customer-custom_business",
                "Customer-custom_company",
		        "Customer-custom_give_mobile_app_access",
                "Customer-custom_hide_price",
                "Customer-custom_price_range",
                "Customer-custom_range",

                "Company-custom_disable_discount_apply",
                "Company-custom_disable_price_edit",

                "Sales Invoice-custom_attach_proof",
                "Sales Invoice-custom_sales_invoice_gross_profit",
                "Sales Invoice-custom_sales_invoice_gross_profit_percent",
                "Sales Invoice-custom_xero_invoice_status",
                "Sales Invoice-custom_xero_credit_note_number",
                "Sales Invoice-custom_xero_credit_note_id",
                "Sales Invoice-custom_tracking_number",
                "Sales Invoice-custom_transporter_name",
                "Sales Invoice-custom_xero_sales_invoice_id",
                "Sales Invoice-custom_xero_invoice_id",
                "Sales Invoice Item-custom_valuation_rate",
                "Sales Invoice-custom_link_to_communication",
                "Sales Invoice-custom_email_status",
                "Sales Invoice-custom_communication_status",
                "Sales Invoice-custom_sent_to",
                "Sales Invoice-custom_sent_on",
                "Sales Invoice-custom_read_receipt_on",
                "Sales Invoice-custom_communication",
                "Sales Invoice-custom_email_status",
                "Sales Invoice Item-custom_sales_uom_qty",
                
                "Quotation-custom_order_source",
                "Quotation-custom_quotation_detail_notes",

                "Quotation Item-custom_quotation_item_details",

                "Delivery Note Item-custom_no_of_stickers",

                "Item-custom_publish_on_app",
                "Item-custom_column_break_2cied",
                "Item-custom_location",
                "Item-custom_old_id",
                "Item-custom_business",
                "Item-custom_inspection_parameter_template",
                "Item-custom_company",
                "Item-custom_specification",
                "Item-custom_product_type",
                "Item-custom_is_recommended",
                "Item Group-custom_hassubcategories",

                "Purchase Order-custom_attach_document_proof",
                "Purchase Order-custom_old_id",

                "Purchase Receipt Item-custom_no_of_stickers",
                "Purchase Receipt Item-custom_po_qty",
                "Purchase Receipt Item-custom_purchase_order_item_id",
                "Purchase Receipt Item-custom_expiry_date",
                "Purchase Receipt Item-custom_vendor_batch",

                "Stock Entry Detail-custom_expiry_date",
                "Stock Entry Detail-custom_vendor_batch",
                "Stock Entry Detail-custom_no_of_stickers",

                "Supplier-custom_old_id",
                "Supplier-custom_business",
                "Supplier-custom_company",
                "Supplier-custom_provide_private_labelling",
                "Supplier-custom_company_profile",
                "Supplier-custom_category_of_interest",
                "Supplier-custom_tab_8",
                "Supplier-custom_exporting_country",
                "Supplier-custom_export_experience_",
                "Supplier-custom_annual_revenue_in_usd",
                "Supplier-custom_company_background",
                "Supplier-custom_is_recommended",

                "Pricing Rule-custom_offer_banner_image",
                "Pricing Rule-custom_offer_text",
                "Pricing Rule-custom_pricing_rule_description",
            ]]
        }
    },


]
