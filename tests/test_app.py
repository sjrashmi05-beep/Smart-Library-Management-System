import datetime as dt, pytest
from app import create_app, db, Book, Issue, Penalty, Member, User

@pytest.fixture
def client():
    app = create_app({'TESTING': True, 'SQLALCHEMY_DATABASE_URI': 'sqlite://'})
    with app.app_context(): yield app.test_client()

def login(c, email, pw): return c.post('/login', data={'email': email, 'password': pw}, follow_redirects=True)

def test_login_and_dashboard_counts(client):
    r = login(client, 'admin@library.com', 'admin123')
    assert b'Total Books' in r.data and b'Overdue Books' in r.data
    assert db.session.query(db.func.sum(Book.quantity)).scalar() == 24

def test_bad_login(client):
    assert b'Wrong email' in login(client, 'admin@library.com', 'nope').data

def test_unauthenticated_redirect(client):
    assert client.get('/books').status_code == 302

def test_student_forbidden(client):
    login(client, 'aarav@student.com', 'student123')
    assert client.get('/users').status_code == 403 and client.get('/circulation').status_code == 403
    assert client.get('/books').status_code == 200

def test_book_crud_search(client):
    login(client, 'admin@library.com', 'admin123')
    client.post('/books/save', data=dict(isbn='111', title='Zebra Tales', author_id=1, publisher_id=1, category_id=1, quantity=2))
    assert b'Zebra Tales' in client.get('/books?q=zebra').data
    b = Book.query.filter_by(isbn='111').first(); assert b.available == 2
    client.post(f'/books/{b.id}/delete'); assert Book.query.filter_by(isbn='111').first() is None

def test_issue_return_availability_and_fine(client):
    login(client, 'librarian@library.com', 'librarian123')
    b = Book.query.filter_by(title='Animal Farm').first(); m = Member.query.filter_by(id=5).first(); start = b.available
    client.post('/circulation', data={'book_id': b.id, 'member_id': m.id})
    i = Issue.query.order_by(Issue.id.desc()).first(); assert b.available == start - 1
    i.due = dt.date.today() - dt.timedelta(days=3); db.session.commit()
    client.post(f'/circulation/{i.id}/return')
    assert b.available == start and Penalty.query.filter_by(issue_id=i.id).first().amount == 15

def test_cannot_issue_unavailable(client):
    login(client, 'admin@library.com', 'admin123')
    b = Book.query.filter_by(title='Homo Deus').first(); assert b.available == 0
    n = Issue.query.count(); client.post('/circulation', data={'book_id': b.id, 'member_id': 3})
    assert Issue.query.count() == n

def test_register_and_reserve(client):
    client.post('/register', data=dict(name='New Kid', email='kid@x.com', password='secret1'))
    login(client, 'kid@x.com', 'secret1')
    b = Book.query.filter_by(title='Homo Deus').first()
    client.post('/requests/new', data={'book_id': b.id})
    assert b'reserve' in client.get('/me').data.lower()

def test_deactivated_cannot_login(client):
    u = User.query.filter_by(email='diya@student.com').first(); u.active = False; db.session.commit()
    assert b'deactivated' in login(client, 'diya@student.com', 'student123').data

def test_login_page_design(client):
    r = client.get('/login'); assert b'Login to your Account' in r.data and b'Create an account' in r.data

def test_dashboard_sections_and_covers(client):
    login(client, 'admin@library.com', 'admin123')
    d = client.get('/').data
    assert b'Top Borrowed Books' in d and b'Top Rated Books' in d and b'Overdue Items Summary' in d
    r = client.get('/cover/1.svg'); assert r.status_code == 200 and r.mimetype == 'image/svg+xml' and b'1984' in r.data

def test_overdue_notify(client):
    login(client, 'librarian@library.com', 'librarian123')
    i = Issue.query.filter(Issue.returned.is_(None), Issue.due < dt.date.today()).first()
    assert client.post(f'/overdue/{i.id}/notify').status_code == 302
