from flask import Blueprint

from .common import admin_required, login_required, money, page
from .db import db

reports = Blueprint('reports', __name__)


@reports.route('/admin/reports')
@login_required
@admin_required
def operations_report():
    connection = db()
    appointment_counts = connection.execute(
        'SELECT status,COUNT(*) AS total FROM appointments GROUP BY status ORDER BY status'
    ).fetchall()
    totals = connection.execute('''
        SELECT COUNT(*) AS invoice_count,COALESCE(SUM(total_paise),0) AS invoiced_paise,
               COALESCE(SUM(CASE WHEN payment_status='Paid' THEN total_paise ELSE 0 END),0) AS paid_paise,
               COALESCE(SUM(CASE WHEN payment_status='Pending' THEN total_paise ELSE 0 END),0) AS pending_paise
        FROM invoices
    ''').fetchone()
    low_stock = connection.execute(
        'SELECT name,stock_quantity FROM spare_parts WHERE stock_quantity<=5 ORDER BY stock_quantity,name'
    ).fetchall()
    monthly = connection.execute('''
        SELECT substr(issued_at,1,7) AS month,COUNT(*) AS invoices,
               COALESCE(SUM(total_paise),0) AS invoiced_paise
        FROM invoices GROUP BY substr(issued_at,1,7) ORDER BY month DESC LIMIT 6
    ''').fetchall()
    feedback = connection.execute(
        'SELECT COUNT(*) AS responses,ROUND(AVG(rating),1) AS average_rating FROM service_feedback'
    ).fetchone()
    connection.close()
    return page(
        'Operations report',
        '''<h1>Operations report</h1><p>Current appointment, invoice, stock and customer feedback summary.</p>
        <div class="row g-3 mb-4"><div class="col-md-3"><div class="card card-body"><b>Invoices</b>{{totals.invoice_count}}</div></div>
        <div class="col-md-3"><div class="card card-body"><b>Invoiced</b>{{money(totals.invoiced_paise)}}</div></div>
        <div class="col-md-3"><div class="card card-body"><b>Paid</b>{{money(totals.paid_paise)}}</div></div>
        <div class="col-md-3"><div class="card card-body"><b>Pending</b>{{money(totals.pending_paise)}}</div></div></div>
        <h2>Appointments by status</h2><table class="table"><thead><tr><th>Status</th><th>Count</th></tr></thead><tbody>
        {% for row in appointments %}<tr><td>{{row.status}}</td><td>{{row.total}}</td></tr>{% else %}<tr><td colspan="2">No appointments.</td></tr>{% endfor %}</tbody></table>
        <h2>Recent monthly invoices</h2><table class="table"><thead><tr><th>Month</th><th>Invoices</th><th>Total invoiced</th></tr></thead><tbody>
        {% for row in monthly %}<tr><td>{{row.month}}</td><td>{{row.invoices}}</td><td>{{money(row.invoiced_paise)}}</td></tr>{% else %}<tr><td colspan="3">No invoices.</td></tr>{% endfor %}</tbody></table>
        <h2>Low stock (5 or fewer)</h2><ul>{% for part in low_stock %}<li>{{part.name}} — {{part.stock_quantity}} left</li>{% else %}<li>No parts at or below the low-stock threshold.</li>{% endfor %}</ul>
        <h2>Customer feedback</h2><p>{{feedback.responses}} responses{% if feedback.average_rating is not none %} · average rating {{feedback.average_rating}} / 5{% endif %}</p>
        <a href="/admin/appointments">Back to appointments</a>''',
        appointments=appointment_counts, totals=totals, monthly=monthly,
        low_stock=low_stock, feedback=feedback,
    )

