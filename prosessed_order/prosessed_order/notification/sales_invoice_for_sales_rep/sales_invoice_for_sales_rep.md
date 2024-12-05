<p>Hello {{ doc.owner }},</p>

<p>A new invoice has been created for one of your customers. Please find the invoice details below for your records:</p>

<ul>
    <li><strong>Customer Name:</strong> {{ doc.customer_name }}</li>
    <li><strong>Invoice Number:</strong> {{ doc.name }}</li>
    <li><strong>Invoice Date:</strong> {{ doc.posting_date }}</li>
    <li><strong>Due Date:</strong> {{ doc.due_date }}</li>
    <li><strong>Amount Due:</strong> {{ doc.grand_total }}</li>
</ul>

<p>You can view the full invoice here: <a href="{{ doc.get_url() }}">Link to Invoice</a></p>

<p>Please follow up with the customer to ensure they have received the invoice and to address any potential questions they might have.</p>

<p>Thank you for your continued efforts and dedication.</p>

<p>Best regards,</p>

<p>Bharat Foods</p>

<p>Powered By
<a href="https://www.prosessed.com/">prosessed.com</a></p>
