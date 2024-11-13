<p>Dear {{ doc.customer_name }},</p>

<p>Thank you for your order. We are pleased to confirm your sales order with the following details:</p>

<table border="1" cellpadding="5" cellspacing="0" width="100%">
  <tr>
    <th>Item</th>
    <th>UOM</th>
    <th>Quantity</th>
    <th>Rate</th>
    <th>Total</th>
  </tr>
  {% for item in doc.items %}
  <tr>
    <td>{{ item.item_name }}</td>
    <td>{{ item.uom }}</td>
    <td>{{ item.qty }}</td>
    <td>{{ item.rate }}</td>
    <td>{{ item.amount }}</td>
  </tr>
  {% endfor %}
</table>

<p><strong>Total Amount: {{ doc.grand_total }}</strong></p>
<p><strong>Expected Delivery Date: {{ doc.delivery_date or "To be confirmed" }}</strong></p>

<p>We appreciate your business and look forward to serving you again.</p>

<p>Best regards,<br>
Bharat Foods</p>


Powered By
<a href="https://www.prosessed.com/">prosessed.com</a>
