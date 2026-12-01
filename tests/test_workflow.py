import pytest
from werkzeug.security import generate_password_hash

from app import create_app, db, init_db


@pytest.fixture
def app(tmp_path):
    test_app = create_app()
    test_app.config.update(
        TESTING=True,
        DATABASE=str(tmp_path / 'test_service.db'),
    )
    test_app.secret_key = 'test-only-secret'
    init_db(test_app)
    return test_app


@pytest.fixture
def client(app):
    return app.test_client()


def register(client, email='customer@example.com', name='Customer'):
    return client.post(
        '/register',
        data={'name': name, 'email': email, 'password': 'password123'},
        follow_redirects=True,
    )


def login(client, email='customer@example.com', password='password123'):
    return client.post(
        '/login',
        data={'email': email, 'password': password},
        follow_redirects=True,
    )


def create_admin(app):
    with app.app_context():
        connection = db()
        connection.execute(
            "INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,'admin')",
            ('Admin', 'admin@example.com', generate_password_hash('password123')),
        )
        connection.commit()
        connection.close()


def create_vehicle(client, registration, make='Honda', model='City', year='2020'):
    return client.post(
        '/vehicles/new',
        data={
            'registration_number': registration,
            'make': make,
            'model': model,
            'year': year,
        },
        follow_redirects=True,
    )


def get_value(app, sql, params=()):
    with app.app_context():
        connection = db()
        row = connection.execute(sql, params).fetchone()
        connection.close()
        return row


def test_register_login_and_duplicate_account(client):
    response = register(client)
    assert b'Registration complete' in response.data

    duplicate = register(client)
    assert b'already exists' in duplicate.data

    logged_in = login(client)
    assert b'My service' in logged_in.data


def test_invalid_login_and_customer_admin_authorization(client):
    invalid = client.post(
        '/login',
        data={'email': 'missing@example.com', 'password': 'wrong-password'},
        follow_redirects=True,
    )
    assert b'Invalid email or password' in invalid.data

    register(client)
    login(client)
    assert client.get('/admin/appointments').status_code == 403
    assert client.get('/admin/reports').status_code == 403


def test_end_to_end_workflow_stock_history_inspection_feedback_and_report(app):
    create_admin(app)
    customer = app.test_client()
    other_customer = app.test_client()
    admin = app.test_client()

    register(customer, 'customer@example.com', 'Customer One')
    register(other_customer, 'other@example.com', 'Customer Two')
    login(customer, 'customer@example.com')
    login(other_customer, 'other@example.com')

    create_vehicle(customer, 'KA01AB1234')
    create_vehicle(other_customer, 'KA02XY9999', make='Tata', model='Nexon', year='2022')
    customer_vehicle = get_value(
        app,
        'SELECT id FROM vehicles WHERE registration_number=?',
        ('KA01AB1234',),
    )['id']

    # A different customer cannot book this vehicle by changing the submitted ID.
    rejected_booking = other_customer.post(
        '/appointments/new',
        data={
            'vehicle_id': customer_vehicle,
            'service_type': 'Oil change',
            'preferred_at': '2026-12-10T10:30',
            'problem': 'Noise from engine',
        },
        follow_redirects=True,
    )
    assert b'Choose one of your own vehicles' in rejected_booking.data

    customer.post(
        '/appointments/new',
        data={
            'vehicle_id': customer_vehicle,
            'service_type': 'Oil change',
            'preferred_at': '2026-12-10T10:30',
            'problem': 'Noise from engine',
        },
        follow_redirects=True,
    )
    appointment_id = get_value(
        app,
        'SELECT id FROM appointments WHERE vehicle_id=?',
        (customer_vehicle,),
    )['id']

    login(admin, 'admin@example.com')
    assert b'Oil change' in admin.get('/admin/appointments').data

    admin.post('/admin/mechanics', data={'name': 'Manish', 'phone': ''})
    admin.post(
        '/admin/parts',
        data={'name': 'Oil filter', 'price': '12.50', 'stock_quantity': '10'},
    )
    mechanic_id = get_value(app, 'SELECT id FROM mechanics')['id']
    part_id = get_value(app, 'SELECT id FROM spare_parts WHERE name=?', ('Oil filter',))['id']

    admin.post(
        f'/admin/appointments/{appointment_id}/assign',
        data={'mechanic_id': mechanic_id},
    )
    service_order_id = get_value(
        app,
        'SELECT id FROM service_orders WHERE appointment_id=?',
        (appointment_id,),
    )['id']

    # Admin records the inspection checklist for this appointment.
    inspection = admin.post(
        f'/admin/appointments/{appointment_id}/inspection',
        data={
            'odometer_km': '45678',
            'notes': 'Customer reported engine noise.',
            'result_0': 'Needs Attention',
            'check_note_0': 'Brake pads should be checked.',
            'result_1': 'OK',
            'check_note_1': '',
            'result_2': 'OK',
            'check_note_2': '',
            'result_3': 'Not Checked',
            'check_note_3': '',
            'result_4': 'OK',
            'check_note_4': '',
        },
        follow_redirects=True,
    )
    assert b'Inspection saved' in inspection.data

    admin.post(
        f'/admin/orders/{service_order_id}',
        data={
            'action': 'save',
            'labour_description': 'Oil service',
            'labour_charge': '75.00',
        },
    )
    admin.post(
        f'/admin/orders/{service_order_id}',
        data={
            'action': 'add_part',
            'labour_description': 'Oil service',
            'labour_charge': '75.00',
            'part_id': part_id,
            'quantity': '2',
        },
    )
    completed = admin.post(
        f'/admin/orders/{service_order_id}',
        data={
            'action': 'complete',
            'labour_description': 'Oil service',
            'labour_charge': '75.00',
        },
        follow_redirects=True,
    )
    assert b'Service order updated' in completed.data

    # Two filters were used; completion deducts them once from opening stock of ten.
    stock = get_value(
        app,
        'SELECT stock_quantity FROM spare_parts WHERE id=?',
        (part_id,),
    )['stock_quantity']
    order = get_value(
        app,
        'SELECT status,stock_deducted FROM service_orders WHERE id=?',
        (service_order_id,),
    )
    assert stock == 8
    assert order['status'] == 'Completed'
    assert order['stock_deducted'] == 1
    admin.post(f'/admin/parts/{part_id}/restock', data={'quantity': '2'})
    assert get_value(
        app,
        'SELECT stock_quantity FROM spare_parts WHERE id=?',
        (part_id,),
    )['stock_quantity'] == 10

    admin.post(f'/admin/orders/{service_order_id}/invoice')
    admin.post(f'/admin/orders/{service_order_id}/invoice')
    invoice = get_value(
        app,
        'SELECT * FROM invoices WHERE service_order_id=?',
        (service_order_id,),
    )
    assert invoice['total_paise'] == 10000  # ₹75 + (2 × ₹12.50)
    assert get_value(app, 'SELECT COUNT(*) AS total FROM invoices')['total'] == 1

    admin.post(
        f"/invoices/{invoice['id']}/payment",
        data={'status': 'Paid'},
    )
    paid_invoice = admin.get(f"/invoices/{invoice['id']}")
    assert b'Paid' in paid_invoice.data

    history = customer.get('/customer/history')
    assert b'KA01AB1234' in history.data
    assert b'Needs Attention' in history.data
    assert b'INV-' in history.data

    feedback = customer.post(
        f"/invoices/{invoice['id']}/feedback",
        data={'rating': '5', 'comments': 'Good service.'},
        follow_redirects=True,
    )
    assert b'Thank you' in feedback.data
    assert b'Good service.' in feedback.data

    # Another customer cannot see the invoice or leave feedback for it.
    assert other_customer.get(f"/invoices/{invoice['id']}").status_code == 403
    assert other_customer.post(
        f"/invoices/{invoice['id']}/feedback",
        data={'rating': '1', 'comments': 'Not my invoice.'},
    ).status_code == 403

    report = admin.get('/admin/reports')
    assert report.status_code == 200
    assert b'Operations report' in report.data
    assert b'Customer feedback' in report.data


def test_stock_shortage_does_not_complete_or_deduct_partially(app):
    create_admin(app)
    customer = app.test_client()
    admin = app.test_client()
    register(customer)
    login(customer)

    create_vehicle(customer, 'KA03CD4567')
    create_vehicle(customer, 'KA04EF8910')
    with app.app_context():
        connection = db()
        vehicle_ids = [row['id'] for row in connection.execute(
            'SELECT id FROM vehicles ORDER BY id'
        ).fetchall()]
        connection.close()

    appointment_ids = []
    for vehicle_id in vehicle_ids:
        customer.post(
            '/appointments/new',
            data={
                'vehicle_id': vehicle_id,
                'service_type': 'Brake service',
                'preferred_at': '2026-12-11T10:30',
                'problem': '',
            },
        )
    with app.app_context():
        connection = db()
        appointment_ids = [row['id'] for row in connection.execute(
            'SELECT id FROM appointments ORDER BY id'
        ).fetchall()]
        connection.close()

    login(admin, 'admin@example.com')
    admin.post('/admin/mechanics', data={'name': 'Test Mechanic'})
    mechanic_id = get_value(app, 'SELECT id FROM mechanics')['id']
    admin.post(
        '/admin/parts',
        data={'name': 'Brake pad', 'price': '20.00', 'stock_quantity': '3'},
    )
    part_id = get_value(app, 'SELECT id FROM spare_parts WHERE name=?', ('Brake pad',))['id']

    service_order_ids = []
    for appointment_id in appointment_ids:
        admin.post(
            f'/admin/appointments/{appointment_id}/assign',
            data={'mechanic_id': mechanic_id},
        )
        service_order_ids.append(get_value(
            app,
            'SELECT id FROM service_orders WHERE appointment_id=?',
            (appointment_id,),
        )['id'])

    # Both orders reserve two while three are available. Only one can complete.
    for service_order_id in service_order_ids:
        admin.post(
            f'/admin/orders/{service_order_id}',
            data={
                'action': 'add_part',
                'labour_description': 'Brake service',
                'labour_charge': '0.00',
                'part_id': part_id,
                'quantity': '2',
            },
        )

    admin.post(
        f'/admin/orders/{service_order_ids[0]}',
        data={'action': 'complete', 'labour_description': 'Brake service', 'labour_charge': '0'},
    )
    rejected = admin.post(
        f'/admin/orders/{service_order_ids[1]}',
        data={'action': 'complete', 'labour_description': 'Brake service', 'labour_charge': '0'},
        follow_redirects=True,
    )
    assert b'Insufficient stock' in rejected.data

    remaining = get_value(
        app,
        'SELECT stock_quantity FROM spare_parts WHERE id=?',
        (part_id,),
    )['stock_quantity']
    second_order = get_value(
        app,
        'SELECT status,stock_deducted FROM service_orders WHERE id=?',
        (service_order_ids[1],),
    )
    assert remaining == 1
    assert second_order['status'] == 'In Service'
    assert second_order['stock_deducted'] == 0
