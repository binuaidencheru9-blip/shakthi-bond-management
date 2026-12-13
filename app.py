import os
from datetime import datetime, date, timedelta
from decimal import Decimal
from functools import wraps
from flask import Flask, request, redirect, url_for, session, flash, render_template_string, send_file
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func
from io import BytesIO
import csv

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-before-deploying")
db_url = os.environ.get("DATABASE_URL", "sqlite:///shakthi_bond.db")
if db_url.startswith("postgres://"):
    db_url = db_url.replace("postgres://", "postgresql://", 1)
app.config["SQLALCHEMY_DATABASE_URI"] = db_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

def now_local():
    # Store server timestamps in UTC; display in browser/local time where possible.
    return datetime.utcnow()

class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(140), nullable=False)
    sku = db.Column(db.String(60), unique=True)
    unit = db.Column(db.String(30), default="pcs")
    stock = db.Column(db.Float, default=0)
    cost_price = db.Column(db.Float, default=0)
    selling_price = db.Column(db.Float, default=0)

class Shop(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False, unique=True)
    phone = db.Column(db.String(40), default="")
    address = db.Column(db.String(250), default="")
    opening_balance = db.Column(db.Float, default=0)

class Sale(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    invoice_no = db.Column(db.String(40), unique=True, nullable=False)
    shop_id = db.Column(db.Integer, db.ForeignKey("shop.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=now_local, nullable=False)
    subtotal = db.Column(db.Float, default=0)
    discount = db.Column(db.Float, default=0)
    total = db.Column(db.Float, default=0)
    paid = db.Column(db.Float, default=0)
    notes = db.Column(db.String(300), default="")
    shop = db.relationship("Shop", backref="sales")
    items = db.relationship("SaleItem", backref="sale", cascade="all, delete-orphan")

class SaleItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sale_id = db.Column(db.Integer, db.ForeignKey("sale.id"), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id"), nullable=False)
    product_name = db.Column(db.String(140), nullable=False)
    quantity = db.Column(db.Float, nullable=False)
    unit_price = db.Column(db.Float, nullable=False)
    unit_cost = db.Column(db.Float, nullable=False)
    line_total = db.Column(db.Float, nullable=False)
    product = db.relationship("Product")

class Receipt(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(db.Integer, db.ForeignKey("shop.id"), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime, default=now_local)
    note = db.Column(db.String(250), default="")
    shop = db.relationship("Shop", backref="receipts")

class Expense(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    category = db.Column(db.String(80), default="General")
    created_at = db.Column(db.DateTime, default=now_local)
    note = db.Column(db.String(250), default="")

class StockEntry(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id"), nullable=False)
    quantity = db.Column(db.Float, nullable=False)
    cost_price = db.Column(db.Float, default=0)
    created_at = db.Column(db.DateTime, default=now_local)
    note = db.Column(db.String(250), default="")
    product = db.relationship("Product")

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("logged_in"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def money(value):
    return f"₹{(value or 0):,.2f}"

app.jinja_env.filters["money"] = money
app.jinja_env.filters["dt"] = lambda v: v.strftime("%d %b %Y, %I:%M %p") if v else ""

SHELL = """
<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{ title }} · Shakthi Bond</title>
<style>
:root{--navy:#12345a;--blue:#1769aa;--pale:#eef5fb;--ink:#1c2b3a;--muted:#64748b;--line:#e3eaf1;--white:#fff}
*{box-sizing:border-box}body{margin:0;background:#f5f8fc;color:var(--ink);font:15px Arial,sans-serif}
header{background:var(--navy);color:white;padding:17px 22px;display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}
.brand{font-weight:800;letter-spacing:.5px}.brand small{display:block;font-weight:400;font-size:11px;opacity:.8;margin-top:4px}
nav{background:white;padding:12px 20px;display:flex;gap:8px;flex-wrap:wrap;border-bottom:1px solid var(--line)}
nav a,.btn{background:var(--blue);color:white;text-decoration:none;padding:9px 13px;border-radius:8px;font-size:13px;border:0;cursor:pointer;display:inline-block}
nav a{background:var(--pale);color:var(--navy)}nav a:hover{background:#dcebf8}
main{max-width:1200px;margin:24px auto;padding:0 16px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:14px}
.card,.panel{background:white;border:1px solid var(--line);border-radius:13px;padding:18px;margin-bottom:16px;box-shadow:0 2px 8px #18395b08}
.metric{font-size:25px;font-weight:800;margin-top:8px;color:var(--navy)}.muted{color:var(--muted);font-size:13px}
h1{font-size:24px;margin:0 0 18px}h2{font-size:17px;margin:0 0 14px}
form .fields{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px}
label{display:block;font-size:12px;color:var(--muted);margin-bottom:5px}
input,select,textarea{width:100%;padding:10px;border:1px solid #ccd8e4;border-radius:8px;background:white;font:14px Arial}
textarea{min-height:70px}button{font:inherit}.actions{display:flex;gap:8px;flex-wrap:wrap;margin-top:14px}
table{width:100%;border-collapse:collapse;font-size:13px}th,td{text-align:left;padding:11px 9px;border-bottom:1px solid var(--line)}th{color:var(--muted);font-weight:600;background:#f8fafc}
.table-wrap{overflow-x:auto}.right{text-align:right}.flash{padding:11px 14px;background:#e8f5ee;border:1px solid #bde4ca;border-radius:8px;margin-bottom:12px}
.danger{background:#a43b3b}.invoice{max-width:800px;margin:auto}.invoice-head{text-align:center;border-bottom:2px solid var(--navy);padding-bottom:14px;margin-bottom:18px}
.invoice-head h1{margin:0;color:var(--navy);letter-spacing:1px}.invoice-total{font-size:22px;font-weight:800;text-align:right;margin-top:16px}
@media(max-width:600px){header{padding:14px}main{margin:16px auto}nav{padding:10px}nav a{padding:8px 10px}.metric{font-size:22px}}
@media print{header,nav,.no-print{display:none!important}body{background:white}.panel,.card{box-shadow:none;border:0}main{max-width:none;margin:0;padding:0}}
</style></head><body>
<header><div class="brand">SHAKTHI BOND BY SS ENTERPRISES<small>Business Management & Billing</small></div>
<div class="no-print">{% if session.get('logged_in') %}<a href="{{ url_for('logout') }}" style="color:white">Log out</a>{% endif %}</div></header>
{% if session.get('logged_in') %}<nav>
<a href="{{ url_for('dashboard') }}">Dashboard</a><a href="{{ url_for('products') }}">Inventory</a><a href="{{ url_for('new_sale') }}">Create Bill</a><a href="{{ url_for('shops') }}">Shops</a><a href="{{ url_for('expenses') }}">Expenses</a><a href="{{ url_for('reports') }}">Reports</a>
</nav>{% endif %}
<main>{% with messages=get_flashed_messages() %}{% for message in messages %}<div class="flash">{{ message }}</div>{% endfor %}{% endwith %}
{{ body|safe }}</main></body></html>
"""

def page(title, body, **context):
    inner = render_template_string(body, **context)
    return render_template_string(SHELL, title=title, body=inner)

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        if request.form.get("password","") == os.environ.get("APP_PASSWORD", "change-me-now"):
            session["logged_in"] = True
            return redirect(url_for("dashboard"))
        flash("Incorrect password.")
    return page("Login", """
    <div class="panel" style="max-width:420px;margin:50px auto"><h1>Welcome back</h1><p class="muted">Sign in to your business workspace.</p>
    <form method="post"><label>Business password</label><input type="password" name="password" required><div class="actions"><button class="btn">Sign in</button></div></form>
    <p class="muted">Set APP_PASSWORD in your hosting environment before using this website publicly.</p></div>""")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/")
@login_required
def dashboard():
    today = date.today()
    start = datetime.combine(today, datetime.min.time())
    sales_today = db.session.query(func.coalesce(func.sum(Sale.total),0)).filter(Sale.created_at>=start).scalar()
    paid_today = db.session.query(func.coalesce(func.sum(Receipt.amount),0)).filter(Receipt.created_at>=start).scalar()
    expenses_today = db.session.query(func.coalesce(func.sum(Expense.amount),0)).filter(Expense.created_at>=start).scalar()
    all_sales = db.session.query(func.coalesce(func.sum(Sale.total),0)).scalar()
    all_cost = db.session.query(func.coalesce(func.sum(SaleItem.quantity*SaleItem.unit_cost),0)).scalar()
    all_exp = db.session.query(func.coalesce(func.sum(Expense.amount),0)).scalar()
    all_receipts = db.session.query(func.coalesce(func.sum(Receipt.amount),0)).scalar()
    outstanding = max(0, (all_sales or 0) - (all_receipts or 0))
    stock_count = Product.query.count()
    low_stock = Product.query.filter(Product.stock<=5).count()
    return page("Dashboard", """
    <h1>Business overview</h1><div class="grid">
    <div class="card"><div class="muted">Sales today</div><div class="metric">{{ sales|money }}</div></div>
    <div class="card"><div class="muted">Money received today</div><div class="metric">{{ received|money }}</div></div>
    <div class="card"><div class="muted">Expenses today</div><div class="metric">{{ expenses|money }}</div></div>
    <div class="card"><div class="muted">Outstanding payments*</div><div class="metric">{{ outstanding|money }}</div></div>
    <div class="card"><div class="muted">Estimated net profit to date</div><div class="metric">{{ profit|money }}</div></div>
    <div class="card"><div class="muted">Products / low stock</div><div class="metric">{{ products }} / {{ low }}</div></div></div>
    <div class="panel"><h2>Quick actions</h2><div class="actions"><a class="btn" href="{{ url_for('new_sale') }}">Create a bill</a><a class="btn" href="{{ url_for('add_product') }}">Add product</a><a class="btn" href="{{ url_for('add_shop') }}">Add shop</a><a class="btn" href="{{ url_for('add_expense') }}">Record expense</a></div>
    <p class="muted" style="margin-top:16px">*Outstanding = total billed sales minus total receipts recorded. Estimated profit = sales minus cost of items sold minus recorded expenses. Confirm opening balances and old transactions before relying on totals.</p></div>
    """, sales=sales_today, received=paid_today, expenses=expenses_today, outstanding=outstanding,
    profit=(all_sales or 0)-(all_cost or 0)-(all_exp or 0), products=stock_count, low=low_stock)

@app.route("/products")
@login_required
def products():
    rows=Product.query.order_by(Product.name).all()
    return page("Inventory", """<h1>Inventory</h1><div class="actions"><a class="btn" href="{{ url_for('add_product') }}">Add product</a></div><div class="panel table-wrap"><table><tr><th>Product</th><th>SKU</th><th>Stock</th><th>Cost</th><th>Selling price</th></tr>{% for p in rows %}<tr><td>{{ p.name }}</td><td>{{ p.sku or '—' }}</td><td>{{ p.stock }} {{ p.unit }}</td><td>{{ p.cost_price|money }}</td><td>{{ p.selling_price|money }}</td></tr>{% else %}<tr><td colspan="5">No products yet. Add your first product.</td></tr>{% endfor %}</table></div>""", rows=rows)

@app.route("/products/add", methods=["GET","POST"])
@login_required
def add_product():
    if request.method=="POST":
        p=Product(name=request.form["name"].strip(),sku=request.form.get("sku") or None,unit=request.form.get("unit") or "pcs",
        stock=float(request.form.get("stock") or 0),cost_price=float(request.form.get("cost") or 0),selling_price=float(request.form.get("price") or 0))
        db.session.add(p); db.session.commit(); flash("Product added."); return redirect(url_for("products"))
    return page("Add product", """<h1>Add product</h1><div class="panel"><form method="post"><div class="fields">
    <div><label>Product name *</label><input name="name" required></div><div><label>SKU / product code</label><input name="sku"></div>
    <div><label>Unit</label><input name="unit" value="pcs"></div><div><label>Opening stock</label><input name="stock" type="number" step="0.01" min="0" value="0"></div>
    <div><label>Cost price (₹)</label><input name="cost" type="number" step="0.01" min="0" value="0"></div><div><label>Selling price (₹)</label><input name="price" type="number" step="0.01" min="0" value="0"></div></div><div class="actions"><button class="btn">Save product</button></div></form></div>""")

@app.route("/shops")
@login_required
def shops():
    rows=Shop.query.order_by(Shop.name).all()
    return page("Shops", """<h1>Shop accounts</h1><div class="actions"><a class="btn" href="{{ url_for('add_shop') }}">Add shop</a></div><div class="panel table-wrap"><table><tr><th>Shop</th><th>Phone</th><th>Total billed</th><th>Received</th><th>Pending</th><th></th></tr>
    {% for s in rows %}{% set billed=s.sales|sum(attribute='total') %}{% set got=s.receipts|sum(attribute='amount') %}<tr><td>{{ s.name }}</td><td>{{ s.phone or '—' }}</td><td>{{ billed|money }}</td><td>{{ got|money }}</td><td>{{ (billed-got)|money }}</td><td><a href="{{ url_for('shop_detail', shop_id=s.id) }}">Open ledger</a></td></tr>{% else %}<tr><td colspan="6">No shops added yet.</td></tr>{% endfor %}</table></div>""", rows=rows)

@app.route("/shops/add", methods=["GET","POST"])
@login_required
def add_shop():
    if request.method=="POST":
        s=Shop(name=request.form["name"].strip(),phone=request.form.get("phone",""),address=request.form.get("address",""))
        db.session.add(s)
        try: db.session.commit(); flash("Shop added.")
        except: db.session.rollback(); flash("That shop name may already exist.")
        return redirect(url_for("shops"))
    return page("Add shop", """<h1>Add shop</h1><div class="panel"><form method="post"><div class="fields"><div><label>Shop name *</label><input name="name" required></div><div><label>Phone</label><input name="phone"></div><div><label>Address</label><input name="address"></div></div><div class="actions"><button class="btn">Save shop</button></div></form></div>""")

@app.route("/shops/<int:shop_id>")
@login_required
def shop_detail(shop_id):
    s=Shop.query.get_or_404(shop_id)
    return page("Shop ledger", """<h1>{{ s.name }} — Ledger</h1><div class="panel"><p class="muted">{{ s.phone }} {{ s.address }}</p>
    <h2>Record a payment received</h2><form method="post" action="{{ url_for('add_receipt',shop_id=s.id) }}"><div class="fields"><div><label>Amount received (₹)</label><input name="amount" type="number" min="0.01" step="0.01" required></div><div><label>Note / reference</label><input name="note"></div></div><div class="actions"><button class="btn">Save receipt</button></div></form></div>
    <div class="panel table-wrap"><h2>Bills</h2><table><tr><th>Invoice</th><th>Date</th><th>Total</th><th>Paid at billing</th><th></th></tr>{% for x in s.sales %}<tr><td>{{ x.invoice_no }}</td><td>{{ x.created_at|dt }}</td><td>{{ x.total|money }}</td><td>{{ x.paid|money }}</td><td><a href="{{ url_for('invoice',sale_id=x.id) }}">View</a></td></tr>{% endfor %}</table>
    <h2 style="margin-top:20px">Receipts</h2><table><tr><th>Date</th><th>Amount</th><th>Note</th></tr>{% for r in s.receipts %}<tr><td>{{ r.created_at|dt }}</td><td>{{ r.amount|money }}</td><td>{{ r.note }}</td></tr>{% endfor %}</table></div>""", s=s)

@app.route("/shops/<int:shop_id>/receipt", methods=["POST"])
@login_required
def add_receipt(shop_id):
    amount=float(request.form["amount"])
    if amount<=0: flash("Enter an amount above zero.")
    else: db.session.add(Receipt(shop_id=shop_id,amount=amount,note=request.form.get("note",""))); db.session.commit(); flash("Payment receipt saved.")
    return redirect(url_for("shop_detail",shop_id=shop_id))

@app.route("/expenses")
@login_required
def expenses():
    rows=Expense.query.order_by(Expense.created_at.desc()).limit(100).all()
    return page("Expenses", """<h1>Expenses</h1><div class="actions"><a class="btn" href="{{ url_for('add_expense') }}">Add expense</a></div><div class="panel table-wrap"><table><tr><th>Date</th><th>Expense</th><th>Category</th><th>Amount</th><th>Note</th></tr>{% for e in rows %}<tr><td>{{ e.created_at|dt }}</td><td>{{ e.title }}</td><td>{{ e.category }}</td><td>{{ e.amount|money }}</td><td>{{ e.note }}</td></tr>{% else %}<tr><td colspan="5">No expenses recorded.</td></tr>{% endfor %}</table></div>""",rows=rows)

@app.route("/expenses/add", methods=["GET","POST"])
@login_required
def add_expense():
    if request.method=="POST":
        db.session.add(Expense(title=request.form["title"],amount=float(request.form["amount"]),category=request.form.get("category","General"),note=request.form.get("note","")))
        db.session.commit(); flash("Expense saved."); return redirect(url_for("expenses"))
    return page("Add expense", """<h1>Record expense</h1><div class="panel"><form method="post"><div class="fields"><div><label>Expense name *</label><input name="title" required></div><div><label>Amount (₹) *</label><input name="amount" type="number" min="0.01" step="0.01" required></div><div><label>Category</label><input name="category" value="General"></div><div><label>Note</label><input name="note"></div></div><div class="actions"><button class="btn">Save expense</button></div></form></div>""")

@app.route("/billing", methods=["GET","POST"])
@login_required
def new_sale():
    products=Product.query.order_by(Product.name).all()
    shops=Shop.query.order_by(Shop.name).all()
    if request.method=="POST":
        shop=Shop.query.get_or_404(int(request.form["shop_id"]))
        selected=[]
        for p in products:
            qty=float(request.form.get(f"qty_{p.id}") or 0)
            if qty>0:
                if qty>p.stock: flash(f"Not enough stock for {p.name}. Available: {p.stock}"); return redirect(url_for("new_sale"))
                selected.append((p,qty))
        if not selected: flash("Add at least one item."); return redirect(url_for("new_sale"))
        subtotal=sum(q*p.selling_price for p,q in selected)
        discount=max(0,float(request.form.get("discount") or 0))
        total=max(0,subtotal-discount)
        paid=max(0,min(total,float(request.form.get("paid") or 0)))
        inv=f"SB-{datetime.now().strftime('%y%m%d%H%M%S')}"
        sale=Sale(invoice_no=inv,shop_id=shop.id,subtotal=subtotal,discount=discount,total=total,paid=paid,notes=request.form.get("notes",""))
        db.session.add(sale); db.session.flush()
        for p,q in selected:
            db.session.add(SaleItem(sale_id=sale.id,product_id=p.id,product_name=p.name,quantity=q,unit_price=p.selling_price,unit_cost=p.cost_price,line_total=q*p.selling_price))
            p.stock-=q
        if paid>0: db.session.add(Receipt(shop_id=shop.id,amount=paid,note=f"Payment for {inv}"))
        db.session.commit(); return redirect(url_for("invoice",sale_id=sale.id))
    return page("Create bill", """<h1>Create bill</h1>{% if not shops or not products %}<div class="panel">First add at least one shop and one product before creating a bill.</div>{% else %}
    <div class="panel"><form method="post"><div class="fields"><div><label>Shop / customer *</label><select name="shop_id" required>{% for s in shops %}<option value="{{ s.id }}">{{ s.name }}</option>{% endfor %}</select></div><div><label>Discount (₹)</label><input name="discount" type="number" min="0" step="0.01" value="0"></div><div><label>Amount received now (₹)</label><input name="paid" type="number" min="0" step="0.01" value="0"></div></div>
    <h2 style="margin-top:22px">Select items and quantities</h2><div class="table-wrap"><table><tr><th>Product</th><th>Available</th><th>Price</th><th>Quantity</th></tr>{% for p in products %}<tr><td>{{ p.name }}</td><td>{{ p.stock }} {{ p.unit }}</td><td>{{ p.selling_price|money }}</td><td style="max-width:130px"><input name="qty_{{ p.id }}" type="number" min="0" max="{{ p.stock }}" step="0.01" value="0"></td></tr>{% endfor %}</table></div>
    <div style="margin-top:14px"><label>Notes</label><input name="notes"></div><div class="actions"><button class="btn">Create bill and reduce stock</button></div></form></div>{% endif %}""",shops=shops,products=products)

@app.route("/invoice/<int:sale_id>")
@login_required
def invoice(sale_id):
    s=Sale.query.get_or_404(sale_id)
    return page("Invoice", """<div class="invoice panel"><div class="no-print actions"><button class="btn" onclick="window.print()">Print / Save as PDF</button><a class="btn" href="{{ url_for('new_sale') }}">New bill</a></div>
    <div class="invoice-head"><h1>SHAKTHI BOND</h1><strong>BY SS ENTERPRISES</strong><p class="muted">Sales Invoice</p></div>
    <div class="grid" style="grid-template-columns:1fr 1fr"><div><b>Bill to</b><p>{{ s.shop.name }}<br>{{ s.shop.phone }}<br>{{ s.shop.address }}</p></div><div class="right"><b>Invoice: {{ s.invoice_no }}</b><p>{{ s.created_at|dt }}</p></div></div>
    <div class="table-wrap"><table><tr><th>Item</th><th>Qty</th><th>Rate</th><th class="right">Amount</th></tr>{% for i in s.items %}<tr><td>{{ i.product_name }}</td><td>{{ i.quantity }}</td><td>{{ i.unit_price|money }}</td><td class="right">{{ i.line_total|money }}</td></tr>{% endfor %}</table></div>
    <div class="invoice-total">Subtotal: {{ s.subtotal|money }}<br>Discount: {{ s.discount|money }}<br>Total: {{ s.total|money }}<br><span style="font-size:15px;font-weight:500">Received now: {{ s.paid|money }}<br>Balance on this bill: {{ (s.total-s.paid)|money }}</span></div>
    <p style="margin-top:35px;text-align:center" class="muted">Thank you for your business.</p></div>""",s=s)

@app.route("/reports")
@login_required
def reports():
    today=date.today()
    def sums(start):
        sales=db.session.query(func.coalesce(func.sum(Sale.total),0)).filter(Sale.created_at>=start).scalar() or 0
        costs=db.session.query(func.coalesce(func.sum(SaleItem.quantity*SaleItem.unit_cost),0)).join(Sale).filter(Sale.created_at>=start).scalar() or 0
        exp=db.session.query(func.coalesce(func.sum(Expense.amount),0)).filter(Expense.created_at>=start).scalar() or 0
        receipts=db.session.query(func.coalesce(func.sum(Receipt.amount),0)).filter(Receipt.created_at>=start).scalar() or 0
        return sales,costs,exp,receipts
    periods=[("Today",datetime.combine(today,datetime.min.time())),("This week",datetime.combine(today-timedelta(days=today.weekday()),datetime.min.time())),("This month",datetime.combine(today.replace(day=1),datetime.min.time()))]
    data=[]
    for name,start in periods:
        s,c,e,r=sums(start); data.append((name,s,c,e,s-c-e,r))
    return page("Reports", """<h1>Sales & profit reports</h1><div class="panel table-wrap"><table><tr><th>Period</th><th>Sales</th><th>Cost of items sold</th><th>Expenses</th><th>Estimated net profit</th><th>Money received</th></tr>{% for d in data %}<tr><td>{{ d[0] }}</td><td>{{ d[1]|money }}</td><td>{{ d[2]|money }}</td><td>{{ d[3]|money }}</td><td><b>{{ d[4]|money }}</b></td><td>{{ d[5]|money }}</td></tr>{% endfor %}</table></div>
    <p class="muted">Sales are counted by invoice date. Receipts are counted by payment date. Profit is estimated as sales minus item cost minus recorded expenses; it is not the same as cash received.</p>
    <div class="panel"><h2>Export data</h2><p class="muted">Download transaction records as CSV for backup or spreadsheet analysis.</p><div class="actions"><a class="btn" href="{{ url_for('export_sales') }}">Export bills CSV</a><a class="btn" href="{{ url_for('export_products') }}">Export stock CSV</a></div></div>""",data=data)

@app.route("/export/sales.csv")
@login_required
def export_sales():
    out=StringIO()
    writer=csv.writer(out); writer.writerow(["Invoice","Date","Shop","Sales total","Paid at billing","Items"])
    for s in Sale.query.order_by(Sale.created_at.desc()).all():
        writer.writerow([s.invoice_no,s.created_at.isoformat(),s.shop.name,s.total,s.paid,"; ".join(f"{i.product_name} x {i.quantity}" for i in s.items)])
    return send_file(BytesIO(out.getvalue().encode("utf-8-sig")),mimetype="text/csv",as_attachment=True,download_name="shakthi-bond-bills.csv")

@app.route("/export/products.csv")
@login_required
def export_products():
    out=StringIO(); w=csv.writer(out); w.writerow(["Product","SKU","Stock","Unit","Cost price","Selling price"])
    for p in Product.query.all(): w.writerow([p.name,p.sku,p.stock,p.unit,p.cost_price,p.selling_price])
    return send_file(BytesIO(out.getvalue().encode("utf-8-sig")),mimetype="text/csv",as_attachment=True,download_name="shakthi-bond-stock.csv")

from io import StringIO

with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
