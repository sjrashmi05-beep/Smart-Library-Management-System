import os, time, datetime as dt
from functools import wraps
from urllib.parse import quote_plus
from flask import Flask, render_template, request, redirect, url_for, flash, session, abort, Response
from markupsafe import Markup
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash as gph, check_password_hash as cph
from werkzeug.utils import secure_filename
from covers import cover_svg

db = SQLAlchemy()
today = dt.date.today
ADM = ('admin', 'librarian'); ALL = ('admin', 'librarian', 'student')

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True); name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False); pw = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default='student', nullable=False); active = db.Column(db.Boolean, default=True)
    def __str__(self): return self.name
class Named:
    name = db.Column(db.String(120), nullable=False)
    def __str__(self): return self.name
    @property
    def n_books(self): return len(self.books)
class Author(Named, db.Model): id = db.Column(db.Integer, primary_key=True)
class Publisher(Named, db.Model): id = db.Column(db.Integer, primary_key=True)
class Category(Named, db.Model): id = db.Column(db.Integer, primary_key=True)
class Book(db.Model):
    id = db.Column(db.Integer, primary_key=True); isbn = db.Column(db.String(20), unique=True, nullable=False)
    title = db.Column(db.String(200), nullable=False)
    author_id = db.Column(db.ForeignKey('author.id'), nullable=False); publisher_id = db.Column(db.ForeignKey('publisher.id'), nullable=False)
    category_id = db.Column(db.ForeignKey('category.id'), nullable=False)
    quantity = db.Column(db.Integer, default=1, nullable=False); available = db.Column(db.Integer, default=1, nullable=False)
    cover = db.Column(db.String(200)); rating = db.Column(db.Float, default=0)
    author = db.relationship('Author', backref='books'); publisher = db.relationship('Publisher', backref='books')
    category = db.relationship('Category', backref='books')
    def __str__(self): return self.title
    @property
    def cover_url(self): return f'/static/uploads/{self.cover}' if self.cover else f'/cover/{self.id}.svg'
class Plan(db.Model):
    id = db.Column(db.Integer, primary_key=True); name = db.Column(db.String(80), nullable=False)
    duration_days = db.Column(db.Integer, nullable=False); max_books = db.Column(db.Integer, nullable=False)
    def __str__(self): return self.name
class Member(db.Model):
    id = db.Column(db.Integer, primary_key=True); user_id = db.Column(db.ForeignKey('user.id'), unique=True, nullable=False)
    phone = db.Column(db.String(20)); user = db.relationship('User', backref=db.backref('member', uselist=False))
    def __str__(self): return self.user.name
class Subscription(db.Model):
    id = db.Column(db.Integer, primary_key=True); member_id = db.Column(db.ForeignKey('member.id'), nullable=False)
    plan_id = db.Column(db.ForeignKey('plan.id'), nullable=False); start = db.Column(db.Date, nullable=False); end = db.Column(db.Date, nullable=False)
    member = db.relationship('Member', backref='subs'); plan = db.relationship('Plan')
    @property
    def status(self): return 'Active' if self.end >= today() else 'Expired'
class Issue(db.Model):
    id = db.Column(db.Integer, primary_key=True); book_id = db.Column(db.ForeignKey('book.id'), nullable=False)
    member_id = db.Column(db.ForeignKey('member.id'), nullable=False)
    issued = db.Column(db.Date, nullable=False); due = db.Column(db.Date, nullable=False); returned = db.Column(db.Date)
    book = db.relationship('Book'); member = db.relationship('Member', backref='issues')
    @property
    def overdue(self): return self.returned is None and self.due < today()
    @property
    def late_days(self): return max(0, ((self.returned or today()) - self.due).days)
    @property
    def progress(self):
        if self.returned: return 100
        return min(100, int((today() - self.issued).days / max(1, (self.due - self.issued).days) * 100))
class Req(db.Model):
    id = db.Column(db.Integer, primary_key=True); book_id = db.Column(db.ForeignKey('book.id'), nullable=False)
    member_id = db.Column(db.ForeignKey('member.id'), nullable=False)
    kind = db.Column(db.String(10), nullable=False); status = db.Column(db.String(12), default='pending', nullable=False)
    created = db.Column(db.DateTime, default=dt.datetime.now)
    book = db.relationship('Book'); member = db.relationship('Member', backref='reqs')
class Penalty(db.Model):
    id = db.Column(db.Integer, primary_key=True); issue_id = db.Column(db.ForeignKey('issue.id'), nullable=False)
    member_id = db.Column(db.ForeignKey('member.id'), nullable=False); amount = db.Column(db.Float, nullable=False)
    paid = db.Column(db.Boolean, default=False); paid_on = db.Column(db.Date)
    issue = db.relationship('Issue'); member = db.relationship('Member', backref='penalties')
class Setting(db.Model):
    key = db.Column(db.String(40), primary_key=True); value = db.Column(db.String(200))
class Log(db.Model):
    id = db.Column(db.Integer, primary_key=True); text = db.Column(db.String(250)); created = db.Column(db.DateTime, default=dt.datetime.now)
class Note(db.Model):
    id = db.Column(db.Integer, primary_key=True); text = db.Column(db.String(250)); created = db.Column(db.DateTime, default=dt.datetime.now)

MODELS = {m.__name__: m for m in (Author, Publisher, Category, Plan, Member, Book)}
DEF = dict(lib_name='Smart Library', fine_per_day='5', loan_days='14', max_books='3')
RATINGS = {'1984': 4.8, 'Cosmos': 4.7, 'Clean Code': 4.6, 'Sapiens': 4.5, 'Computer Networks': 4.2, 'Animal Farm': 4.4, 'Pale Blue Dot': 4.6, 'Homo Deus': 4.3}
ICONS = dict(
  grid='<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
  user='<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4.4 3.6-7 8-7s8 2.6 8 7"/>',
  book='<path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z"/><path d="M4 21V5"/><path d="M9 7h6"/>',
  swap='<path d="M17 3l4 4-4 4"/><path d="M3 7h18"/><path d="M7 21l-4-4 4-4"/><path d="M21 17H3"/>',
  inbox='<path d="M4 4h16v12h-5l-1 3h-4l-1-3H4z"/><path d="M8 9h8M8 12h5"/>',
  users='<circle cx="9" cy="8" r="3.5"/><path d="M2 20c0-3.6 3-6 7-6s7 2.4 7 6"/><path d="M16 4.6a3.5 3.5 0 0 1 0 6.8M18 14.3c2.3.7 4 2.5 4 5.7"/>',
  building='<path d="M4 21V7l8-4 8 4v14"/><path d="M9 21v-6h6v6"/><path d="M9 10h.01M15 10h.01"/>',
  pen='<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>',
  star='<path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z"/>',
  card='<rect x="2" y="5" width="20" height="14" rx="2"/><path d="M2 10h20M6 15h4"/>',
  key='<circle cx="8" cy="15" r="4"/><path d="M10.8 12.2L20 3M16 7l3 3M14 9l2 2"/>',
  shield='<path d="M12 3l8 3v6c0 4.5-3.2 8-8 9-4.8-1-8-4.5-8-9V6z"/><path d="M9 12l2 2 4-4"/>',
  coin='<circle cx="12" cy="12" r="9"/><path d="M15 8.5c-.6-1-1.700-1.500-3-1.500-1.700 0-3 .9-3 2.200 0 3 6 1.500 6 4.600 0 1.300-1.300 2.200-3 2.200-1.400 0-2.500-.6-3-1.600M12 5.500V7m0 10v1.500"/>',
  cog='<circle cx="12" cy="12" r="3"/><path d="M19.400 15a1.700 1.700 0 0 0 .3 1.800l.1.1a2 2 0 1 1-2.800 2.800l-.1-.1a1.700 1.700 0 0 0-1.800-.3 1.700 1.700 0 0 0-1 1.500V21a2 2 0 1 1-4 0v-.1a1.700 1.700 0 0 0-1.100-1.500 1.700 1.700 0 0 0-1.800.3l-.1.1a2 2 0 1 1-2.800-2.800l.1-.1a1.700 1.700 0 0 0 .3-1.800 1.700 1.700 0 0 0-1.500-1H3a2 2 0 1 1 0-4h.1a1.700 1.700 0 0 0 1.500-1.100 1.700 1.700 0 0 0-.3-1.800l-.1-.1a2 2 0 1 1 2.800-2.800l.1.1a1.700 1.700 0 0 0 1.800.3H9a1.700 1.700 0 0 0 1-1.500V3a2 2 0 1 1 4 0v.1a1.700 1.700 0 0 0 1 1.500 1.700 1.700 0 0 0 1.800-.3l.1-.1a2 2 0 1 1 2.800 2.800l-.1.1a1.700 1.700 0 0 0-.3 1.800V9a1.700 1.700 0 0 0 1.500 1H21a2 2 0 1 1 0 4h-.1a1.700 1.700 0 0 0-1.500 1z"/>',
  out='<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="M16 17l5-5-5-5M21 12H9"/>',
  bell='<path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.700 21a2 2 0 0 1-3.400 0"/>',
  search='<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.300-4.300"/>',
  plus='<path d="M12 5v14M5 12h14"/>', clock='<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  alert='<path d="M12 3l10 18H2z"/><path d="M12 10v5M12 18h.01"/>', bookmark='<path d="M6 3h12v18l-6-4-6 4z"/>',
)
def S(k):
    r = db.session.get(Setting, k); return r.value if r else DEF[k]
def log(t): db.session.add(Log(text=t))
def notify(t): db.session.add(Note(text=t))
def me(): return db.session.get(User, session['uid']) if session.get('uid') else None
def need(*roles):
    def d(f):
        @wraps(f)
        def w(*a, **k):
            u = me()
            if not u or not u.active: return redirect(url_for('login'))
            if roles and u.role not in roles: abort(403)
            return f(*a, **k)
        return w
    return d

T = lambda n, l: (n, l, 'text')
FK = lambda n, l, m: (n, l, 'fk:' + m)
ENT = {
 'books': dict(M=Book, title='Books', view=ALL, write=ADM, cols=['cover', 'isbn', 'title', 'author', 'publisher', 'category', 'rating', 'available', 'quantity'],
   fields=[T('isbn', 'ISBN'), T('title', 'Title'), FK('author_id', 'Author', 'Author'), FK('publisher_id', 'Publisher', 'Publisher'),
           FK('category_id', 'Category', 'Category'), ('quantity', 'Quantity', 'number'), ('cover', 'Cover image', 'file')]),
 'authors': dict(M=Author, title='Authors', view=ADM, write=ADM, cols=['name', 'n_books'], fields=[T('name', 'Name')]),
 'publishers': dict(M=Publisher, title='Publishers', view=ADM, write=ADM, cols=['name', 'n_books'], fields=[T('name', 'Name')]),
 'categories': dict(M=Category, title='Categories', view=ADM, write=ADM, cols=['name', 'n_books'], fields=[T('name', 'Name')]),
 'plans': dict(M=Plan, title='Membership Plans', view=ADM, write=('admin',), cols=['name', 'duration_days', 'max_books'],
   fields=[T('name', 'Plan name'), ('duration_days', 'Duration (days)', 'number'), ('max_books', 'Max books', 'number')]),
 'subscriptions': dict(M=Subscription, title='Subscriptions', view=ADM, write=ADM, cols=['member', 'plan', 'start', 'end', 'status'],
   fields=[FK('member_id', 'Member', 'Member'), FK('plan_id', 'Plan', 'Plan'), ('start', 'Start date', 'date')]),
}

def create_app(cfg=None):
    base = os.path.dirname(os.path.abspath(__file__))
    app = Flask(__name__, template_folder=os.path.join(base, '..', 'frontend', 'templates'), static_folder=os.path.join(base, '..', 'frontend', 'static'))
    uri = os.getenv('DATABASE_URL')
    if not uri and os.getenv('DB_HOST'):
        uri = 'mysql+pymysql://%s:%s@%s/%s' % (os.getenv('DB_USER', 'library'), quote_plus(os.getenv('DB_PASSWORD', '')), os.getenv('DB_HOST'), os.getenv('DB_NAME', 'smartlibrary'))
    app.config.update(SECRET_KEY=os.getenv('SECRET_KEY', 'dev-secret'), SQLALCHEMY_DATABASE_URI=uri or 'sqlite:///library.db',
                      MAX_CONTENT_LENGTH=4 * 1024 * 1024, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax', PERMANENT_SESSION_LIFETIME=dt.timedelta(days=30))
    app.config.update(cfg or {})
    db.init_app(app)
    UP = os.path.join(app.static_folder, 'uploads'); os.makedirs(UP, exist_ok=True)

    NAV = [('/', 'Dashboard', 'grid', ADM, 'Main menu'), ('/me', 'My Library', 'user', ('student',), 'Main menu'), ('/books', 'Books', 'book', ALL, 'Main menu'),
           ('/circulation', 'Books Circulation', 'swap', ADM, 'Main menu'), ('/requests', 'Book Requests', 'inbox', ALL, 'Main menu'), ('/members', 'Members', 'users', ADM, 'Main menu'),
           ('/publishers', 'Publishers', 'building', ADM, 'Management'), ('/authors', 'Authors', 'pen', ADM, 'Management'), ('/plans', 'Membership Plans', 'star', ('admin',), 'Management'),
           ('/subscriptions', 'Subscriptions', 'card', ADM, 'Management'), ('/users', 'Users', 'key', ('admin',), 'Management'), ('/roles', 'Roles & Permissions', 'shield', ('admin',), 'Management'),
           ('/penalties', 'Penalties', 'coin', ADM, 'Management'), ('/settings', 'Settings', 'cog', ('admin',), 'Settings & others'), ('/logout', 'Logout', 'out', ALL, 'Settings & others')]

    def stars(r):
        r = float(r or 0)
        if r <= 0: return Markup('<span class="stars none">New</span>')
        return Markup(f'<span class="stars" style="--p:{min(r, 5) / 5 * 100:.0f}%" title="{r:.1f} out of 5">&#9733;&#9733;&#9733;&#9733;&#9733;</span> <b class="rnum">{r:.1f}</b>')
    def ico(n, cls='ic'):
        return Markup(f'<svg class="{cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICONS[n]}</svg>')
    app.jinja_env.globals.update(stars=stars, ico=ico)

    @app.context_processor
    def ctx():
        u = me(); notes = Note.query.order_by(Note.id.desc()).limit(5).all() if u and u.role in ADM else []
        return dict(user=u, lib=S('lib_name'), nav=[(a, b, c, g) for a, b, c, r, g in NAV if u and u.role in r], bell=notes)
    @app.errorhandler(403)
    @app.errorhandler(404)
    def err(e): return render_template('error.html', e=e), e.code

    def back(): return redirect(request.referrer or '/')

    @app.route('/cover/<int:id>.svg')
    def cover(id):
        b = db.session.get(Book, id) or abort(404)
        return Response(cover_svg(b.title, b.author.name), mimetype='image/svg+xml', headers={'Cache-Control': 'public, max-age=600'})

    # ---------- auth ----------
    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if request.method == 'GET' and me(): return redirect('/')
        if request.method == 'POST':
            u = User.query.filter_by(email=request.form.get('email', '').strip().lower()).first()
            if u and cph(u.pw, request.form.get('password', '')):
                if not u.active: flash('This account is deactivated. Contact the library.', 'r'); return redirect('/login')
                session.clear(); session['uid'] = u.id; session.permanent = bool(request.form.get('remember')); return redirect('/')
            flash('Wrong email or password.', 'r')
        return render_template('auth.html', register=request.args.get('register') == '1')
    @app.post('/register')
    def register():
        n, e, p = (request.form.get(k, '').strip() for k in ('name', 'email', 'password'))
        e = e.lower()
        if not n or '@' not in e or len(p) < 6: flash('Enter a name, a valid email and a password of 6+ characters.', 'r'); return redirect('/login?register=1')
        if User.query.filter_by(email=e).first(): flash('That email is already registered.', 'r'); return redirect('/login?register=1')
        u = User(name=n, email=e, pw=gph(p), role='student'); db.session.add(u); db.session.flush()
        db.session.add(Member(user_id=u.id, phone=request.form.get('phone', '')[:20])); log(f'New member registered: {n}'); db.session.commit()
        flash('Account created. Please sign in.', 'g'); return redirect('/login')
    @app.route('/logout')
    def logout(): session.clear(); return redirect('/login')

    # ---------- dashboard ----------
    @app.route('/')
    @need()
    def dash():
        u = me()
        if u.role == 'student': return redirect('/me')
        t = today(); fine = float(S('fine_per_day'))
        issued = Issue.query.filter_by(returned=None).count()
        overdue_rows = Issue.query.filter(Issue.returned.is_(None), Issue.due < t).order_by(Issue.due).all()
        overdue = len(overdue_rows)
        reserved = Req.query.filter(Req.kind == 'reserve', Req.status.in_(['pending', 'available'])).count()
        total = int(db.session.query(db.func.coalesce(db.func.sum(Book.quantity), 0)).scalar())
        avail = int(db.session.query(db.func.coalesce(db.func.sum(Book.available), 0)).scalar())
        members = Member.query.count()
        week = Issue.query.filter(Issue.issued >= t - dt.timedelta(days=6)).count()
        active_subs = Subscription.query.filter(Subscription.end >= t).count()
        unpaid = Penalty.query.filter_by(paid=False).count()
        stats = [('Total Books', total, 'blue', 'book', f'{Book.query.count()} titles in catalogue'),
                 ('Total Members', members, 'green', 'users', f'{active_subs} active subscriptions'),
                 ('Issued Books', issued, 'yellow', 'swap', f'{week} issued in the last 7 days'),
                 ('Reserved Books', reserved, 'purple', 'bookmark', 'Waiting for a copy or pickup'),
                 ('Overdue Books', overdue, 'red', 'alert', f'{unpaid} unpaid fine{"" if unpaid == 1 else "s"}')]
        # most borrowed categories
        cr = (db.session.query(Category.name, db.func.count(Issue.id)).select_from(Issue).join(Book, Issue.book_id == Book.id)
              .join(Category, Book.category_id == Category.id).group_by(Category.id, Category.name).order_by(db.func.count(Issue.id).desc()).all())
        ctotal = sum(n for _, n in cr) or 1
        cats = [dict(name=n, count=c, pct=round(c * 100 / ctotal)) for n, c in cr[:5]]
        # top borrowed books
        counts = dict(db.session.query(Issue.book_id, db.func.count(Issue.id)).group_by(Issue.book_id).all())
        ids = sorted(counts, key=lambda k: -counts[k])[:5]
        by_id = {b.id: b for b in Book.query.filter(Book.id.in_(ids)).all()} if ids else {}
        top_books = [dict(book=by_id[i], count=counts[i]) for i in ids if i in by_id]
        top_rated = Book.query.filter(Book.rating > 0).order_by(Book.rating.desc(), Book.title).limit(6).all()
        ar = (db.session.query(Author.name, db.func.count(Issue.id)).select_from(Issue).join(Book, Issue.book_id == Book.id)
              .join(Author, Book.author_id == Author.id).group_by(Author.id, Author.name).order_by(db.func.count(Issue.id).desc()).limit(4).all())
        authors = [dict(name=n, count=c, books=Book.query.join(Author).filter(Author.name == n).count()) for n, c in ar]
        # fines collected, last 6 weeks
        wk = [(t - dt.timedelta(days=7 * k + 6), t - dt.timedelta(days=7 * k)) for k in range(5, -1, -1)]
        fines = [0.0] * 6
        for p in Penalty.query.filter(Penalty.paid.is_(True), Penalty.paid_on >= wk[0][0]).all():
            for k, (a, b) in enumerate(wk):
                if a <= p.paid_on <= b: fines[k] += p.amount
        paid_total = float(db.session.query(db.func.coalesce(db.func.sum(Penalty.amount), 0)).filter(Penalty.paid.is_(True)).scalar())
        # borrowed vs returned, last 14 days
        days = [t - dt.timedelta(days=k) for k in range(13, -1, -1)]
        bor = {d: 0 for d in days}; ret = {d: 0 for d in days}
        for i in Issue.query.filter(db.or_(Issue.issued >= days[0], Issue.returned >= days[0])).all():
            if i.issued in bor: bor[i.issued] += 1
            if i.returned in ret: ret[i.returned] += 1
        trend = dict(labels=[d.strftime('%d %b') for d in days], borrowed=[bor[d] for d in days], returned=[ret[d] for d in days])
        chart = dict(cats=dict(labels=[c['name'] for c in cats], data=[c['count'] for c in cats]),
                     fines=dict(labels=[a.strftime('%d %b') for a, _ in wk], data=fines), trend=trend,
                     stock=dict(labels=['Available', 'Issued', 'Overdue'], data=[avail, issued - overdue, overdue]))
        hour = dt.datetime.now().hour
        greet = 'Good morning' if hour < 12 else 'Good afternoon' if hour < 18 else 'Good evening'
        return render_template('dashboard.html', stats=stats, chart=chart, cats=cats, top_books=top_books, top_rated=top_rated, authors=authors,
                               overdue_rows=overdue_rows[:5], fine=fine, paid_total=paid_total, total=total, avail=avail, issued=issued, overdue=overdue,
                               recent=Issue.query.order_by(Issue.issued.desc(), Issue.id.desc()).limit(6).all(), greet=greet,
                               logs=Log.query.order_by(Log.id.desc()).limit(6).all(), notes=Note.query.order_by(Note.id.desc()).limit(4).all())
    @app.post('/overdue/<int:id>/notify')
    @need(*ADM)
    def overdue_notify(id):
        i = db.session.get(Issue, id) or abort(404)
        notify(f'Reminder queued for {i.member}: "{i.book.title}" is {i.late_days} days overdue'); log(f'{me().name} sent an overdue reminder to {i.member}')
        db.session.commit(); flash(f'Reminder recorded for {i.member}. (In-app notification only: no email is sent in this demo.)', 'g'); return back()

    # ---------- circulation ----------
    @app.route('/circulation', methods=['GET', 'POST'])
    @need(*ADM)
    def circulation():
        if request.method == 'POST':
            b = db.session.get(Book, int(request.form['book_id'])); m = db.session.get(Member, int(request.form['member_id']))
            sub = Subscription.query.filter(Subscription.member_id == m.id, Subscription.end >= today()).first()
            limit = sub.plan.max_books if sub else int(S('max_books'))
            if b.available < 1: flash('No copies available. Ask the member to reserve this book.', 'r')
            elif not m.user.active: flash('This member account is deactivated.', 'r')
            elif Issue.query.filter_by(member_id=m.id, returned=None).count() >= limit: flash(f'Borrowing limit of {limit} books reached.', 'r')
            else:
                b.available -= 1
                db.session.add(Issue(book_id=b.id, member_id=m.id, issued=today(), due=today() + dt.timedelta(days=int(S('loan_days')))))
                log(f'Issued "{b.title}" to {m}'); db.session.commit(); flash('Book issued.', 'g')
            return redirect('/circulation')
        return render_template('circulation.html', issues=Issue.query.order_by(Issue.id.desc()).all(), books=Book.query.order_by(Book.title).all(),
                               members=Member.query.all(), fine=float(S('fine_per_day')))
    @app.post('/circulation/<int:id>/return')
    @need(*ADM)
    def do_return(id):
        i = db.session.get(Issue, id) or abort(404)
        if i.returned: return redirect('/circulation')
        i.returned = today(); i.book.available += 1
        if i.late_days: db.session.add(Penalty(issue_id=i.id, member_id=i.member_id, amount=i.late_days * float(S('fine_per_day')))); flash(f'Returned {i.late_days} days late. Fine recorded.', 'y')
        else: flash('Book returned.', 'g')
        nxt = Req.query.filter_by(book_id=i.book_id, kind='reserve', status='pending').order_by(Req.id).first()
        if nxt: nxt.status = 'available'; notify(f'"{i.book.title}" is now available for {nxt.member}')
        log(f'Returned "{i.book.title}" from {i.member}'); db.session.commit(); return redirect('/circulation')

    # ---------- requests ----------
    @app.route('/requests')
    @need()
    def requests_():
        u = me(); q = Req.query.order_by(Req.id.desc())
        if u.role == 'student': q = q.filter_by(member_id=u.member.id)
        return render_template('requests.html', rows=q.all(), books=Book.query.order_by(Book.title).all())
    @app.post('/requests/new')
    @need('student')
    def req_new():
        b = db.session.get(Book, int(request.form['book_id'])) or abort(404); m = me().member
        kind = 'request' if b.available > 0 else 'reserve'
        if Req.query.filter(Req.book_id == b.id, Req.member_id == m.id, Req.status.in_(['pending', 'available'])).first():
            flash('You already have an open request for this book.', 'y'); return redirect('/requests')
        db.session.add(Req(book_id=b.id, member_id=m.id, kind=kind)); log(f'{m} {kind}ed "{b.title}"'); db.session.commit()
        flash('Book reserved. We will notify you when it is available.' if kind == 'reserve' else 'Request sent.', 'g'); return redirect('/requests')
    @app.post('/requests/<int:id>/<act>')
    @need(*ADM)
    def req_act(id, act):
        r = db.session.get(Req, id) or abort(404)
        if act not in ('approve', 'reject'): abort(404)
        r.status = 'approved' if act == 'approve' else 'rejected'; notify(f'Request for "{r.book}" {r.status} ({r.member})'); db.session.commit(); return back()

    # ---------- people ----------
    @app.route('/members')
    @need(*ADM)
    def members(): return render_template('people.html', kind='members', rows=Member.query.all())
    @app.route('/users')
    @need('admin')
    def users(): return render_template('people.html', kind='users', rows=User.query.all())
    @app.post('/toggle/<int:id>')
    @need(*ADM)
    def toggle(id):
        u = db.session.get(User, id) or abort(404)
        if u.id == me().id: flash('You cannot deactivate your own account.', 'r')
        elif u.role == 'admin' and me().role != 'admin': abort(403)
        else: u.active = not u.active; log(f'{"Activated" if u.active else "Deactivated"} {u.name}'); db.session.commit()
        return back()
    @app.post('/users/add')
    @need('admin')
    def user_add():
        n, e, p, r = (request.form.get(k, '').strip() for k in ('name', 'email', 'password', 'role'))
        if r not in ALL or not n or '@' not in e or len(p) < 6 or User.query.filter_by(email=e.lower()).first():
            flash('Check the details: valid unique email, role and a 6+ character password.', 'r'); return redirect('/users')
        u = User(name=n, email=e.lower(), pw=gph(p), role=r); db.session.add(u); db.session.flush()
        if r == 'student': db.session.add(Member(user_id=u.id))
        log(f'Created {r} account for {n}'); db.session.commit(); return redirect('/users')
    @app.post('/users/<int:id>/role')
    @need('admin')
    def user_role(id):
        u = db.session.get(User, id) or abort(404)
        if request.form.get('role') in ALL and u.id != me().id:
            u.role = request.form['role']
            if u.role == 'student' and not u.member: db.session.add(Member(user_id=u.id))
            db.session.commit()
        return redirect('/users')
    @app.route('/roles')
    @need('admin')
    def roles(): return render_template('roles.html')

    # ---------- penalties / settings / me ----------
    @app.route('/penalties')
    @need(*ADM)
    def penalties():
        late = [i for i in Issue.query.filter(Issue.returned.is_(None), Issue.due < today()).all()]
        return render_template('penalties.html', unpaid=Penalty.query.filter_by(paid=False).all(), paid=Penalty.query.filter_by(paid=True).order_by(Penalty.id.desc()).all(),
                               late=late, fine=float(S('fine_per_day')))
    @app.post('/penalties/<int:id>/pay')
    @need(*ADM)
    def pay(id):
        p = db.session.get(Penalty, id) or abort(404); p.paid = True; p.paid_on = today()
        log(f'Fine of {p.amount:.0f} paid by {p.member}'); db.session.commit(); return back()
    @app.route('/settings', methods=['GET', 'POST'])
    @need('admin')
    def settings():
        if request.method == 'POST':
            try:
                for k in ('fine_per_day', 'loan_days', 'max_books'):
                    if float(request.form[k]) < 0: raise ValueError
                for k in DEF:
                    s = db.session.get(Setting, k) or Setting(key=k); s.value = request.form[k].strip()[:200]; db.session.add(s)
                if request.form.get('new_password'):
                    if len(request.form['new_password']) < 6: raise ValueError
                    me().pw = gph(request.form['new_password'])
                db.session.commit(); flash('Settings saved.', 'g')
            except (ValueError, KeyError): db.session.rollback(); flash('Enter valid numbers and a password of 6+ characters.', 'r')
            return redirect('/settings')
        return render_template('settings.html', S=S, keys=DEF)
    @app.route('/me')
    @need('student')
    def mine(): return render_template('me.html', m=me().member, subs=me().member.subs, top_rated=Book.query.filter(Book.rating > 0).order_by(Book.rating.desc(), Book.title).limit(6).all())

    # ---------- generic CRUD ----------
    @app.route('/<ent>')
    @need()
    def crud(ent):
        c = ENT.get(ent) or abort(404); u = me()
        if u.role not in c['view']: abort(403)
        q = c['M'].query; s = request.args.get('q', '').strip(); cat = request.args.get('cat', '')
        if ent == 'books':
            q = q.join(Author)
            if s: q = q.filter(db.or_(Book.title.ilike(f'%{s}%'), Book.isbn.ilike(f'%{s}%'), Author.name.ilike(f'%{s}%')))
            if cat.isdigit(): q = q.filter(Book.category_id == int(cat))
        elif s and hasattr(c['M'], 'name'): q = q.filter(c['M'].name.ilike(f'%{s}%'))
        can = u.role in c['write']; ed = request.args.get('edit', '')
        edit = db.session.get(c['M'], int(ed)) if can and ed.isdigit() else None
        opts = {n: MODELS[t[3:]].query.all() for n, l, t in c['fields'] if t.startswith('fk:')}
        return render_template('crud.html', ent=ent, c=c, rows=q.all(), edit=edit, opts=opts, s=s, cat=cat, cats=Category.query.all(), can=can)
    @app.post('/<ent>/save')
    @need(*ADM)
    def save(ent):
        c = ENT.get(ent) or abort(404)
        if me().role not in c['write']: abort(403)
        id = request.form.get('id'); o = db.session.get(c['M'], int(id)) if id else c['M'](); old = getattr(o, 'quantity', 0) or 0
        try:
            for n, l, t in c['fields']:
                v = request.form.get(n, '').strip()
                if t == 'file':
                    f = request.files.get(n)
                    if f and f.filename:
                        if not f.filename.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.webp')): raise ValueError('Cover must be an image file.')
                        fn = f'{int(time.time())}_{secure_filename(f.filename)}'; f.save(os.path.join(UP, fn)); o.cover = fn
                    continue
                if t == 'date': setattr(o, n, dt.date.fromisoformat(v) if v else today()); continue
                if not v: raise ValueError(f'{l} is required.')
                if t == 'number' or t.startswith('fk'):
                    v = int(v)
                    if v < 0: raise ValueError(f'{l} cannot be negative.')
                setattr(o, n, v)
            if ent == 'books':
                o.available = max(0, (o.available if id else old) + o.quantity - old) if id else o.quantity
            if ent == 'subscriptions': o.end = o.start + dt.timedelta(days=db.session.get(Plan, o.plan_id).duration_days)
            db.session.add(o); log(f'{me().name} saved {ent[:-1] if ent != "categories" else "category"} #{id or "new"}'); db.session.commit(); flash('Saved.', 'g')
        except (ValueError, IntegrityError) as e:
            db.session.rollback(); flash(str(e) if isinstance(e, ValueError) and e.args and not str(e).startswith('invalid literal') else 'Could not save: check the values (ISBN must be unique).', 'r')
        return redirect(f'/{ent}')
    @app.post('/<ent>/<int:id>/delete')
    @need(*ADM)
    def delete(ent, id):
        c = ENT.get(ent) or abort(404)
        if me().role not in c['write']: abort(403)
        try: db.session.delete(db.session.get(c['M'], id) or abort(404)); db.session.commit(); flash('Deleted.', 'g')
        except IntegrityError: db.session.rollback(); flash('This record is in use by other records and cannot be deleted.', 'r')
        return redirect(f'/{ent}')

    with app.app_context():
        for _ in range(30):
            try: db.create_all(); ensure_columns(); seed(); break
            except Exception:
                db.session.rollback()
                if app.config.get('TESTING'): raise
                time.sleep(2)
    return app

def ensure_columns():
    """Add columns introduced after the first release (existing databases keep working)."""
    from sqlalchemy import inspect, text
    if 'rating' not in {c['name'] for c in inspect(db.engine).get_columns('book')}:
        db.session.execute(text('ALTER TABLE book ADD COLUMN rating FLOAT DEFAULT 0')); db.session.commit()
        for b in Book.query.all():
            if b.title in RATINGS: b.rating = RATINGS[b.title]
        db.session.commit()

def seed():
    if User.query.first(): return
    for n, e, r in (('Admin', 'admin@library.com', 'admin'), ('Lena Librarian', 'librarian@library.com', 'librarian')):
        db.session.add(User(name=n, email=e, pw=gph(r + '123'), role=r))
    cats = [Category(name=n) for n in ('Fiction', 'Science', 'Technology', 'History')]
    auths = [Author(name=n) for n in ('George Orwell', 'Carl Sagan', 'Robert C. Martin', 'Yuval N. Harari', 'Andrew S. Tanenbaum')]
    pubs = [Publisher(name=n) for n in ('Penguin', 'Random House', 'Pearson', 'Harper')]
    plans = [Plan(name='Basic', duration_days=90, max_books=2), Plan(name='Standard', duration_days=180, max_books=4), Plan(name='Premium', duration_days=365, max_books=8)]
    db.session.add_all(cats + auths + pubs + plans); db.session.flush()
    rows = [('9780451524935', '1984', 0, 0, 0, 5), ('9780345539434', 'Cosmos', 1, 1, 1, 4), ('9780132350884', 'Clean Code', 2, 2, 2, 3), ('9780062316097', 'Sapiens', 3, 3, 3, 4),
            ('9780133591620', 'Computer Networks', 4, 2, 2, 2), ('9780451526342', 'Animal Farm', 0, 0, 0, 3), ('9780345331359', 'Pale Blue Dot', 1, 1, 1, 2), ('9780062464316', 'Homo Deus', 3, 3, 3, 1)]
    books = [Book(isbn=i, title=t, author_id=auths[a].id, publisher_id=pubs[p].id, category_id=cats[c].id, quantity=q, available=q, rating=RATINGS.get(t, 0)) for i, t, a, p, c, q in rows]
    db.session.add_all(books); members = []
    for k, n in enumerate(('Aarav Sharma', 'Diya Patel', 'Rohan Gupta', 'Meera Nair', 'Kabir Singh')):
        u = User(name=n, email=f'{n.split()[0].lower()}@student.com', pw=gph('student123'), role='student'); db.session.add(u); db.session.flush()
        m = Member(user_id=u.id, phone=f'98765432{k}0'); db.session.add(m); db.session.flush(); members.append(m)
        p = plans[k % 3]; db.session.add(Subscription(member_id=m.id, plan_id=p.id, start=today() - dt.timedelta(days=30), end=today() - dt.timedelta(days=30) + dt.timedelta(days=p.duration_days if k != 4 else 10)))
    for k, (bi, mi, ago) in enumerate(((0, 0, 3), (1, 1, 20), (2, 2, 25), (3, 3, 5), (4, 0, 18), (7, 1, 2))):
        b = books[bi]; b.available -= 1
        db.session.add(Issue(book_id=b.id, member_id=members[mi].id, issued=today() - dt.timedelta(days=ago), due=today() - dt.timedelta(days=ago) + dt.timedelta(days=14)))
    # past circulation (returned books) so the dashboard charts have history; (book, member, issued N days ago, kept for N days)
    hist = [(0, 1, 40, 12), (0, 2, 33, 16), (0, 3, 27, 10), (0, 4, 21, 13), (0, 2, 12, 9), (0, 1, 9, 6), (0, 4, 48, 17), (1, 0, 38, 15), (1, 2, 30, 11), (1, 4, 24, 19),
            (1, 3, 15, 8), (1, 1, 6, 4), (2, 3, 36, 14), (2, 4, 28, 20), (2, 1, 16, 10), (2, 0, 8, 5), (2, 2, 44, 18), (3, 2, 42, 13), (3, 0, 31, 17), (3, 4, 22, 12),
            (3, 1, 13, 7), (3, 3, 4, 2), (3, 2, 52, 19), (4, 1, 26, 14), (4, 3, 10, 9), (4, 1, 45, 20), (5, 0, 34, 11), (5, 4, 19, 13), (5, 2, 7, 5), (5, 3, 3, 1),
            (6, 0, 29, 12), (6, 2, 16, 15), (7, 2, 23, 16), (7, 4, 11, 8)]
    unpaid_hist = {(1, 4, 24, 19), (6, 2, 16, 15)}
    for h in hist:
        bi, mi, ago, held = h; iss = today() - dt.timedelta(days=ago); ret = iss + dt.timedelta(days=held)
        i = Issue(book_id=books[bi].id, member_id=members[mi].id, issued=iss, due=iss + dt.timedelta(days=14), returned=ret); db.session.add(i)
        if held > 14:
            db.session.flush(); paid = h not in unpaid_hist
            db.session.add(Penalty(issue_id=i.id, member_id=members[mi].id, amount=(held - 14) * 5.0, paid=paid, paid_on=ret if paid else None))
    db.session.add_all([Req(book_id=books[7].id, member_id=members[2].id, kind='reserve'), Req(book_id=books[1].id, member_id=members[3].id, kind='request')])
    for t in ('Issued "1984" to Aarav Sharma', 'Aarav Sharma reserved "Homo Deus"', 'New member registered: Kabir Singh', 'Returned "Animal Farm" from Meera Nair'): db.session.add(Log(text=t))
    for t in ('3 books are overdue', '"Homo Deus" has 1 pending reservation', 'Subscription for Kabir Singh expires soon'): db.session.add(Note(text=t))
    db.session.commit()

if __name__ == '__main__':
    create_app().run(host='0.0.0.0', port=int(os.getenv('PORT', 5000)), debug=os.getenv('FLASK_DEBUG') == '1')
