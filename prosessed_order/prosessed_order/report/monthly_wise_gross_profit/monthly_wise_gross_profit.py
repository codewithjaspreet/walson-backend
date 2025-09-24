# Monthly Totals Only Version
import frappe
from frappe import _
from erpnext.buying.utils import get_last_purchase_details
from frappe.utils import flt

def execute(filters=None):
    if not filters:
        filters = {}

    month = filters.get("month")
    year = filters.get("year")

    conditions = ["si.docstatus = 1", "c.disabled = 0", "si.is_return = 0"]
    params = {}

    if year:
        conditions.append("YEAR(si.posting_date) = %(year)s")
        params["year"] = year
    if month:
        conditions.append("MONTH(si.posting_date) = %(month)s")
        params["month"] = month

    where_clause = " AND ".join(conditions)

    # Get sales data
    sales_items = frappe.db.sql(f"""
        SELECT 
            si.name AS invoice,
            si.posting_date,
            si.company,
            sii.item_code,
            sii.qty,
            sii.stock_qty,
            sii.incoming_rate,
            sii.warehouse,
            sii.base_net_amount,
            sii.item_name,
            sii.stock_qty,
            i.is_stock_item,
            i.valuation_rate as item_valuation_rate,
            i.standard_rate as item_standard_rate
        FROM `tabSales Invoice` si
        INNER JOIN `tabSales Invoice Item` sii ON si.name = sii.parent
        LEFT JOIN `tabCustomer` c ON si.customer = c.name
        LEFT JOIN `tabItem` i ON i.name = sii.item_code
        WHERE {where_clause}
        ORDER BY si.posting_date, si.name, sii.item_code
    """, params, as_dict=True)

    # Aggregate data by month
    monthly_totals = {}
    
    for item in sales_items:
        month_name = item.posting_date.strftime("%B %Y")
        
        # Calculate buying amount
        buying_details = get_buying_amount_debug(item)
        
        # Initialize month data if not exists
        if month_name not in monthly_totals:
            monthly_totals[month_name] = {
                "sales": 0,
                "buying": 0,
                "invoices": set(),
                # "total_qty_grams": 0
            }
        
        # Aggregate totals
        monthly_totals[month_name]["sales"] += flt(item.base_net_amount)
        monthly_totals[month_name]["buying"] += buying_details["amount"]
        monthly_totals[month_name]["invoices"].add(item.invoice)
        # monthly_totals[month_name]["total_qty_grams"] += flt(item.stock_qty) or 0
    
    # Build data rows - only monthly totals
    data = []
    for month, totals in sorted(monthly_totals.items()):
        gp = totals["sales"] - totals["buying"]
        gp_percent = (gp / totals["sales"] * 100) if totals["sales"] else 0
        
        row = {
            "Month": month,
            "Total_Invoices": len(totals["invoices"]),
            # "Total_Qty_Grams": totals["total_qty_grams"],
            "Total_Sales_Amount": totals["sales"],
            "Total_Buying_Amount": totals["buying"],
            "Gross_Profit": gp,
            "GP_Percentage": gp_percent
        }
        data.append(row)

    columns = [
        {"label": "Month", "fieldname": "Month", "fieldtype": "Data", "width": 120},
        {"label": "Invoices", "fieldname": "Total_Invoices", "fieldtype": "Int", "width": 80},
        # {"label": "Total Qty", "fieldname": "Total_Qty_Grams", "fieldtype": "Float", "width": 120},
        {"label": "Sales Amount", "fieldname": "Total_Sales_Amount", "fieldtype": "Currency", "width": 120},
        {"label": "Buying Amount", "fieldname": "Total_Buying_Amount", "fieldtype": "Currency", "width": 120},
        {"label": "Gross Profit", "fieldname": "Gross_Profit", "fieldtype": "Currency", "width": 120},
        {"label": "GP %", "fieldname": "GP_Percentage", "fieldtype": "Percent", "width": 80}
    ]

    return columns, data

def get_buying_amount_debug(item):
    """Calculate buying amount and return details"""
    
    buying_rate = 0.0
    method_used = "None"
    qty_to_use = flt(item.stock_qty) if item.is_stock_item else flt(item.qty)
    
    try:
        if not item.is_stock_item:
            # Non-stock items
            try:
                last_purchase = get_last_purchase_details(item.item_code)
                if last_purchase and last_purchase.get("base_rate"):
                    buying_rate = flt(last_purchase.get("base_rate"))
                    method_used = "Last Purchase"
                else:
                    buying_rate = flt(item.item_standard_rate) or 0
                    method_used = "Standard Rate"
            except:
                buying_rate = flt(item.item_standard_rate) or 0
                method_used = "Standard Rate (fallback)"
                
        else:
            # Stock items
            if flt(item.incoming_rate) > 0:
                buying_rate = flt(item.incoming_rate)
                method_used = "Incoming Rate"
            else:
                # Try to get from stock ledger
                sle_rate = frappe.db.sql("""
                    SELECT valuation_rate
                    FROM `tabStock Ledger Entry` 
                    WHERE item_code = %s 
                        AND warehouse = %s 
                        AND posting_date <= %s
                        AND company = %s
                        AND is_cancelled = 0
                        AND valuation_rate > 0
                    ORDER BY posting_date DESC, posting_time DESC, creation DESC
                    LIMIT 1
                """, (item.item_code, item.warehouse, item.posting_date, item.company))
                
                if sle_rate and sle_rate[0][0]:
                    buying_rate = flt(sle_rate[0][0])
                    method_used = "SLE Valuation"
                elif flt(item.item_valuation_rate) > 0:
                    buying_rate = flt(item.item_valuation_rate)
                    method_used = "Item Valuation"
                elif flt(item.item_standard_rate) > 0:
                    buying_rate = flt(item.item_standard_rate)
                    method_used = "Standard Rate"
                else:
                    buying_rate = 0
                    method_used = "No Rate Found"
                    
    except Exception as e:
        method_used = f"Error: {str(e)[:20]}"
        buying_rate = 0.0
    
    buying_amount = buying_rate * qty_to_use
    
    return {
        "rate": buying_rate,
        "amount": buying_amount,
        "method": method_used
    }