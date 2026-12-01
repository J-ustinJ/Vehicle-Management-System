from datetime import datetime

from flask import Blueprint, abort, flash, redirect, request, url_for

from .common import admin_required, login_required, page
from .db import db

inspections = Blueprint('inspections', __name__)

CHECKLIST = ('Brakes', 'Tyres', 'Lights', 'Fluids', 'Battery')
RESULTS = ('Not Checked', 'OK', 'Needs Attention', 'N/A')


@inspections.route('/admin/appointments/<int:appointment_id>/inspection', methods=['GET', 'POST'])
@login_required
@admin_required
def inspection_form(appointment_id):
    connection = db()
    appointment = connection.execute(
        '''SELECT a.*,v.registration_number,v.make,v.model,u.name AS customer
           FROM appointments a JOIN vehicles v ON v.id=a.vehicle_id
           JOIN users u ON u.id=v.user_id WHERE a.id=?''',
        (appointment_id,),
    ).fetchone()
    if not appointment:
        connection.close()
        abort(404)

    inspection = connection.execute(
        'SELECT * FROM vehicle_inspections WHERE appointment_id=?', (appointment_id,)
    ).fetchone()

    if request.method == 'POST':
        raw_odometer = request.form.get('odometer_km', '').strip()
        try:
            odometer = int(raw_odometer) if raw_odometer else None
            if odometer is not None and odometer < 0:
                raise ValueError
            now = datetime.now().strftime('%Y-%m-%d %H:%M')
            if inspection:
                inspection_id = inspection['id']
                connection.execute(
                    'UPDATE vehicle_inspections SET created_by=?,odometer_km=?,notes=?,updated_at=? WHERE id=?',
                    (request_user_id(), odometer, request.form.get('notes', '').strip(), now, inspection_id),
                )
            else:
                cursor = connection.execute(
                    '''INSERT INTO vehicle_inspections
                       (appointment_id,created_by,odometer_km,notes,created_at,updated_at)
                       VALUES(?,?,?,?,?,?)''',
                    (appointment_id, request_user_id(), odometer, request.form.get('notes', '').strip(), now, now),
                )
                inspection_id = cursor.lastrowid

            for index, check_name in enumerate(CHECKLIST):
                result = request.form.get(f'result_{index}', 'Not Checked')
                if result not in RESULTS:
                    raise ValueError('Choose a valid result for each inspection item.')
                connection.execute(
                    '''INSERT INTO inspection_checks(inspection_id,check_name,result,notes)
                       VALUES(?,?,?,?)
                       ON CONFLICT(inspection_id,check_name) DO UPDATE SET
                       result=excluded.result,notes=excluded.notes''',
                    (inspection_id, check_name, result, request.form.get(f'check_note_{index}', '').strip()),
                )
            connection.commit()
            connection.close()
            flash('Inspection saved.')
            return redirect(url_for('inspections.inspection_form', appointment_id=appointment_id))
        except ValueError:
            connection.rollback()
            flash('Enter a valid non-negative odometer value and checklist result.')

    inspection = connection.execute(
        'SELECT * FROM vehicle_inspections WHERE appointment_id=?', (appointment_id,)
    ).fetchone()
    saved = {}
    if inspection:
        saved = {row['check_name']: row for row in connection.execute(
            'SELECT * FROM inspection_checks WHERE inspection_id=?', (inspection['id'],)
        ).fetchall()}
    checks = [
        {'index': index, 'name': name, 'result': saved[name]['result'] if name in saved else 'Not Checked',
         'notes': saved[name]['notes'] if name in saved else ''}
        for index, name in enumerate(CHECKLIST)
    ]
    connection.close()
    return page(
        'Vehicle inspection',
        '''<h1>Vehicle inspection</h1>
        <p>{{a.registration_number}} — {{a.make}} {{a.model}} · {{a.customer}} · {{a.service_type}}</p>
        <form method="post" class="card card-body">
        <label>Odometer (km)</label><input class="form-control mb-2" type="number" min="0" name="odometer_km" value="{{i.odometer_km if i and i.odometer_km is not none else ''}}">
        <h2>Checklist</h2>{% for c in checks %}<div class="border rounded p-2 mb-2"><label><b>{{c.name}}</b></label>
        <select class="form-select" name="result_{{c.index}}">{% for option in results %}<option {% if option==c.result %}selected{% endif %}>{{option}}</option>{% endfor %}</select>
        <input class="form-control mt-2" name="check_note_{{c.index}}" value="{{c.notes}}" placeholder="Optional note"></div>{% endfor %}
        <label>Inspection notes</label><textarea class="form-control" name="notes">{{i.notes if i else ''}}</textarea>
        <button class="btn btn-primary mt-3">Save inspection</button></form>
        <p class="mt-3"><a href="/admin/appointments">Back to appointments</a></p>''',
        a=appointment, i=inspection, checks=checks, results=RESULTS,
    )


def request_user_id():
    from flask import session
    return session['user_id']
