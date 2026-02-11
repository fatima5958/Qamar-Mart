from flask import Flask, render_template, request, jsonify, redirect, flash, url_for, session, send_from_directory, abort
from functools import wraps
import csv
import os
import json
import tempfile
from datetime import datetime, date, timedelta
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import base64

app = Flask(__name__)
app.secret_key = os.environ.get('QM_SECRET', 'qamarmart-enhanced-secret-key-2026')
app.config['JSON_AS_ASCII'] = False
app.config['JSON_SORT_KEYS'] = False
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
app.config['UPLOAD_FOLDER'] = 'uploads/bill_pictures'

# Data files
ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(ROOT, 'data')
UPLOAD_DIR = os.path.join(ROOT, app.config['UPLOAD_FOLDER'])
PRODUCTS_FILE = os.path.join(DATA_DIR, 'products.csv')
SALES_FILE = os.path.join(DATA_DIR, 'sales_log.csv')
USERS_FILE = os.path.join(DATA_DIR, 'users.csv')
STOCK_IN_FILE = os.path.join(DATA_DIR, 'stock_in_log.csv')
CUSTOMERS_FILE = os.path.join(DATA_DIR, 'customers.csv')
BILLS_FILE = os.path.join(DATA_DIR, 'bills.csv')
EXPENSES_FILE = os.path.join(DATA_DIR, 'expenses.csv')
COMPANIES_FILE = os.path.join(DATA_DIR, 'companies.csv')
PAYMENTS_FILE = os.path.join(DATA_DIR, 'payments.csv')
INVOICES_FILE = os.path.join(DATA_DIR, 'invoices.csv')
CUSTOMER_TRANSACTIONS_FILE = os.path.join(DATA_DIR, 'customer_transactions.csv')

# Ensure directories exist
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)

# Constants
LOW_STOCK_THRESHOLD = 5
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'pdf'}

# Urdu Messages (Bilingual Support)
MESSAGES = {
    'ur': {
        'login_required': 'براہ کرم پہلے لاگ ان کریں۔',
        'invalid_credentials': 'غلط صارف نام یا پاس ورڈ۔',
        'access_denied': 'رسائی مسترد۔',
        'product_added': 'پروڈکٹ کامیابی سے شامل ہو گئی۔',
        'product_updated': 'پروڈکٹ اپ ڈیٹ ہو گئی۔',
        'product_deleted': 'پروڈکٹ حذف ہو گئی۔',
        'sale_success': 'فروخت کامیاب ہوئی۔',
        'insufficient_stock': 'کافی اسٹاک دستیاب نہیں۔',
        'product_not_found': 'پروڈکٹ نہیں ملی۔',
        'stock_in_success': 'اسٹاک کامیابی سے شامل ہو گیا۔',
        'customer_added': 'کسٹمر کامیابی سے شامل ہو گیا۔',
        'customer_updated': 'کسٹمر اپ ڈیٹ ہو گیا۔',
        'bill_added': 'بل کامیابی سے شامل ہو گیا۔',
        'bill_deleted': 'بل حذف ہو گیا۔',
        'expense_added': 'خرچہ کامیابی سے شامل ہو گیا۔',
        'payment_recorded': 'ادائیگی ریکارڈ ہو گئی۔',
        'company_added': 'کمپنی کامیابی سے شامل ہو گئی۔',
        'invoice_added': 'انوائس کامیابی سے شامل ہو گئی۔',
        'transaction_recorded': 'لین دین ریکارڈ ہو گیا۔',
    },
    'en': {
        'login_required': 'Please login first.',
        'invalid_credentials': 'Invalid username or password.',
        'access_denied': 'Access denied.',
        'product_added': 'Product added successfully.',
        'product_updated': 'Product updated successfully.',
        'product_deleted': 'Product deleted successfully.',
        'sale_success': 'Sale completed successfully.',
        'insufficient_stock': 'Insufficient stock available.',
        'product_not_found': 'Product not found.',
        'stock_in_success': 'Stock added successfully.',
        'customer_added': 'Customer added successfully.',
        'customer_updated': 'Customer updated successfully.',
        'bill_added': 'Bill added successfully.',
        'bill_deleted': 'Bill deleted successfully.',
        'expense_added': 'Expense added successfully.',
        'payment_recorded': 'Payment recorded successfully.',
        'company_added': 'Company added successfully.',
        'invoice_added': 'Invoice added successfully.',
        'transaction_recorded': 'Transaction recorded successfully.',
    }
}

# ====================================
# AUTHENTICATION & USERS
# ====================================

def init_users():
    """Initialize default users if none exist"""
    if os.path.exists(USERS_FILE):
        return
    with open(USERS_FILE, mode='w', encoding='utf-8', newline='') as fh:
        writer = csv.writer(fh)
        writer.writerow(['username', 'password_hash', 'role'])
        writer.writerow(['admin', generate_password_hash('admin123'), 'admin'])
        writer.writerow(['staff', generate_password_hash('staff123'), 'staff'])

def init_customers():
    """Initialize customers CSV"""
    if not os.path.exists(CUSTOMERS_FILE):
        with open(CUSTOMERS_FILE, mode='w', encoding='utf-8', newline='') as fh:
            writer = csv.writer(fh)
            writer.writerow(['id', 'name', 'phone', 'email', 'address', 'company', 'created_date', 'total_credit', 'total_debit'])

def init_bills():
    """Initialize bills CSV - Enhanced with all fields"""
    if not os.path.exists(BILLS_FILE):
        with open(BILLS_FILE, mode='w', encoding='utf-8', newline='') as fh:
            writer = csv.writer(fh)
            writer.writerow(['bill_no', 'date', 'bill_type', 'customer_id', 'customer_name', 'customer_phone', 
                           'total_amount', 'net_amount', 'due_amount', 'payment_method', 'description', 
                           'picture_path', 'created_by', 'items_json'])

def init_expenses():
    """Initialize expenses CSV - Enhanced"""
    if not os.path.exists(EXPENSES_FILE):
        with open(EXPENSES_FILE, mode='w', encoding='utf-8', newline='') as fh:
            writer = csv.writer(fh)
            writer.writerow(['id', 'date', 'category', 'amount', 'description', 'paid_to', 'payment_method', 'phone_number'])

def init_companies():
    """Initialize companies CSV"""
    if not os.path.exists(COMPANIES_FILE):
        with open(COMPANIES_FILE, mode='w', encoding='utf-8', newline='') as fh:
            writer = csv.writer(fh)
            writer.writerow(['id', 'name', 'phone', 'email', 'address', 'contact_person', 'created_date'])

def init_payments():
    """Initialize payments CSV - Enhanced"""
    if not os.path.exists(PAYMENTS_FILE):
        with open(PAYMENTS_FILE, mode='w', encoding='utf-8', newline='') as fh:
            writer = csv.writer(fh)
            writer.writerow(['id', 'bill_no', 'date', 'amount', 'payment_method', 'reference', 'customer_id'])

def init_invoices():
    """Initialize invoices CSV for stock in"""
    if not os.path.exists(INVOICES_FILE):
        with open(INVOICES_FILE, mode='w', encoding='utf-8', newline='') as fh:
            writer = csv.writer(fh)
            writer.writerow(['invoice_no', 'date', 'supplier', 'total_amount', 'items_json', 'created_by'])

def init_customer_transactions():
    """Initialize customer transactions for credit/debit tracking"""
    if not os.path.exists(CUSTOMER_TRANSACTIONS_FILE):
        with open(CUSTOMER_TRANSACTIONS_FILE, mode='w', encoding='utf-8', newline='') as fh:
            writer = csv.writer(fh)
            writer.writerow(['id', 'customer_id', 'date', 'transaction_type', 'amount', 'description', 'bill_no'])

def load_users():
    """Load users from CSV"""
    users = {}
    if not os.path.exists(USERS_FILE):
        init_users()
    with open(USERS_FILE, mode='r', encoding='utf-8', newline='') as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            if row.get('username'):
                users[row['username']] = {
                    'password_hash': row.get('password_hash'),
                    'role': row.get('role', 'staff')
                }
    return users

def authenticate_user(username, password):
    """Check credentials"""
    users = load_users()
    user = users.get(username)
    if user and check_password_hash(user['password_hash'], password):
        return user['role']
    return None

def require_login(f):
    """Decorator: require login"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user' not in session:
            flash(MESSAGES.get(get_lang(), {}).get('login_required', 'Please login.'), 'error')
            return redirect(url_for('login', next=request.url))
        return f(*args, **kwargs)
    return decorated_function

def require_role(role):
    """Decorator: require specific role"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'user' not in session:
                flash(MESSAGES.get(get_lang(), {}).get('login_required', 'Please login.'), 'error')
                return redirect(url_for('login', next=request.url))
            if session.get('role') != role and session.get('role') != 'admin':
                flash(MESSAGES.get(get_lang(), {}).get('access_denied', 'Access denied.'), 'error')
                return redirect(url_for('dashboard'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def get_lang():
    """Get language preference"""
    q = request.args.get('lang')
    if q in ('en', 'ur'):
        return q
    c = request.cookies.get('lang')
    if c in ('en', 'ur'):
        return c
    return 'en'

def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Initialize all data files
init_users()
init_customers()
init_bills()
init_expenses()
init_companies()
init_payments()
init_invoices()
init_customer_transactions()

# ====================================
# PRODUCT & INVENTORY MANAGEMENT
# ====================================

def _read_csv_dict(path):
    """Read CSV as list of dicts"""
    rows = []
    if not os.path.exists(path):
        return rows
    with open(path, mode='r', encoding='utf-8', newline='') as fh:
        reader = csv.DictReader(fh)
        for r in reader:
            rows.append(r)
    return rows

def load_products():
    """Load all products"""
    products = []
    if not os.path.exists(PRODUCTS_FILE):
        return []

    with open(PRODUCTS_FILE, mode='r', encoding='utf-8', newline='') as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None:
            return []
        
        for row in reader:
            if not row.get('id'):
                continue
            try:
                price = float(row.get('price', 0) or 0)
            except:
                price = 0.0
            try:
                quantity = int(float(row.get('quantity', 0) or 0))
            except:
                quantity = 0
            try:
                cost = float(row.get('cost', 0) or 0)
            except:
                cost = 0.0

            products.append({
                'id': str(row.get('id')).strip(),
                'name': (row.get('name') or '').strip(),
                'price': round(price, 2),
                'quantity': quantity,
                'cost': round(cost, 2),
                'category': (row.get('category') or 'General').strip()
            })

    return products

def save_products(products):
    """Save products with atomic write"""
    tmp = None
    try:
        fd, tmp = tempfile.mkstemp(prefix='products-', dir=DATA_DIR, text=True, suffix='.csv')
        with os.fdopen(fd, 'w', encoding='utf-8', newline='') as fh:
            writer = csv.DictWriter(fh, fieldnames=['id', 'name', 'price', 'quantity', 'cost', 'category'])
            writer.writeheader()
            for p in products:
                writer.writerow({
                    'id': p.get('id', ''),
                    'name': p.get('name', ''),
                    'price': p.get('price', 0),
                    'quantity': p.get('quantity', 0),
                    'cost': p.get('cost', 0),
                    'category': p.get('category', 'General')
                })
        os.replace(tmp, PRODUCTS_FILE)
    finally:
        if tmp and os.path.exists(tmp):
            try:
                os.remove(tmp)
            except:
                pass

def append_product(name, price, quantity, cost=0, category='General'):
    """Add new product"""
    products = load_products()
    try:
        price_v = round(float(price), 2)
    except:
        raise ValueError('Invalid price')
    try:
        qty_v = int(float(quantity))
    except:
        raise ValueError('Invalid quantity')
    try:
        cost_v = round(float(cost), 2)
    except:
        cost_v = 0.0

    max_id = 0
    for p in products:
        try:
            max_id = max(max_id, int(p.get('id', 0)))
        except:
            continue
    
    new_id = max_id + 1
    products.append({
        'id': str(new_id),
        'name': name.strip(),
        'price': price_v,
        'quantity': qty_v,
        'cost': cost_v,
        'category': category.strip()
    })
    save_products(products)
    return new_id

# ====================================
# CUSTOMER MANAGEMENT
# ====================================

def load_customers():
    """Load all customers"""
    customers = []
    if not os.path.exists(CUSTOMERS_FILE):
        return []
    
    with open(CUSTOMERS_FILE, mode='r', encoding='utf-8', newline='') as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            if row.get('id'):
                customers.append({
                    'id': row.get('id'),
                    'name': row.get('name', ''),
                    'phone': row.get('phone', ''),
                    'email': row.get('email', ''),
                    'address': row.get('address', ''),
                    'company': row.get('company', ''),
                    'created_date': row.get('created_date', ''),
                    'total_credit': float(row.get('total_credit', 0) or 0),
                    'total_debit': float(row.get('total_debit', 0) or 0)
                })
    return customers

def save_customers(customers):
    """Save customers"""
    with open(CUSTOMERS_FILE, mode='w', encoding='utf-8', newline='') as fh:
        writer = csv.DictWriter(fh, fieldnames=['id', 'name', 'phone', 'email', 'address', 'company', 
                                                'created_date', 'total_credit', 'total_debit'])
        writer.writeheader()
        for c in customers:
            writer.writerow(c)

def add_customer(name, phone, email='', address='', company=''):
    """Add new customer"""
    customers = load_customers()
    max_id = 0
    for c in customers:
        try:
            max_id = max(max_id, int(c.get('id', 0)))
        except:
            continue
    
    new_id = max_id + 1
    customers.append({
        'id': str(new_id),
        'name': name.strip(),
        'phone': phone.strip(),
        'email': email.strip(),
        'address': address.strip(),
        'company': company.strip(),
        'created_date': datetime.now().strftime('%Y-%m-%d'),
        'total_credit': 0.0,
        'total_debit': 0.0
    })
    save_customers(customers)
    return new_id

def update_customer_balance(customer_id, credit=0, debit=0):
    """Update customer credit/debit balance"""
    customers = load_customers()
    for c in customers:
        if c['id'] == str(customer_id):
            c['total_credit'] = float(c.get('total_credit', 0)) + float(credit)
            c['total_debit'] = float(c.get('total_debit', 0)) + float(debit)
            break
    save_customers(customers)

def add_customer_transaction(customer_id, transaction_type, amount, description='', bill_no=''):
    """Add customer transaction (credit/debit)"""
    transactions = _read_csv_dict(CUSTOMER_TRANSACTIONS_FILE)
    max_id = 0
    for t in transactions:
        try:
            max_id = max(max_id, int(t.get('id', 0)))
        except:
            continue
    
    new_id = max_id + 1
    with open(CUSTOMER_TRANSACTIONS_FILE, mode='a', encoding='utf-8', newline='') as fh:
        writer = csv.writer(fh)
        writer.writerow([
            new_id,
            customer_id,
            datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            transaction_type,
            amount,
            description,
            bill_no
        ])
    
    # Update customer balance
    if transaction_type == 'credit':
        update_customer_balance(customer_id, credit=amount)
    elif transaction_type == 'debit':
        update_customer_balance(customer_id, debit=amount)

# ====================================
# BILL MANAGEMENT
# ====================================

def load_bills():
    """Load all bills"""
    return _read_csv_dict(BILLS_FILE)

def get_next_bill_no():
    """Generate next bill number"""
    bills = load_bills()
    max_no = 0
    for b in bills:
        try:
            bill_no = b.get('bill_no', '')
            if bill_no.startswith('B'):
                num = int(bill_no[1:])
                max_no = max(max_no, num)
        except:
            continue
    return f"B{max_no + 1:05d}"

def add_bill(bill_type, customer_id, customer_name, customer_phone, total_amount, net_amount, 
             due_amount, payment_method, description='', picture_path='', items_json=''):
    """Add new bill (buy or sell)"""
    bill_no = get_next_bill_no()
    
    with open(BILLS_FILE, mode='a', encoding='utf-8', newline='') as fh:
        writer = csv.writer(fh)
        writer.writerow([
            bill_no,
            datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            bill_type,
            customer_id,
            customer_name,
            customer_phone,
            total_amount,
            net_amount,
            due_amount,
            payment_method,
            description,
            picture_path,
            session.get('user', 'system'),
            items_json
        ])
    
    # Record customer transaction if due amount exists
    if float(due_amount) > 0 and customer_id:
        add_customer_transaction(customer_id, 'credit', due_amount, f'Bill {bill_no}', bill_no)
    
    return bill_no

# ====================================
# EXPENSE MANAGEMENT
# ====================================

def load_expenses():
    """Load all expenses"""
    return _read_csv_dict(EXPENSES_FILE)

def add_expense(category, amount, description='', paid_to='', payment_method='cash', phone_number=''):
    """Add new expense"""
    expenses = load_expenses()
    max_id = 0
    for e in expenses:
        try:
            max_id = max(max_id, int(e.get('id', 0)))
        except:
            continue
    
    new_id = max_id + 1
    with open(EXPENSES_FILE, mode='a', encoding='utf-8', newline='') as fh:
        writer = csv.writer(fh)
        writer.writerow([
            new_id,
            datetime.now().strftime('%Y-%m-%d'),
            category,
            amount,
            description,
            paid_to,
            payment_method,
            phone_number
        ])
    return new_id

# ====================================
# COMPANY MANAGEMENT
# ====================================

def load_companies():
    """Load all companies"""
    return _read_csv_dict(COMPANIES_FILE)

def save_companies(companies):
    """Save companies"""
    with open(COMPANIES_FILE, mode='w', encoding='utf-8', newline='') as fh:
        writer = csv.DictWriter(fh, fieldnames=['id', 'name', 'phone', 'email', 'address', 'contact_person', 'created_date'])
        writer.writeheader()
        for c in companies:
            writer.writerow(c)

def add_company(name, phone, email='', address='', contact_person=''):
    """Add new company"""
    companies = load_companies()
    max_id = 0
    for c in companies:
        try:
            max_id = max(max_id, int(c.get('id', 0)))
        except:
            continue
    
    new_id = max_id + 1
    companies.append({
        'id': str(new_id),
        'name': name.strip(),
        'phone': phone.strip(),
        'email': email.strip(),
        'address': address.strip(),
        'contact_person': contact_person.strip(),
        'created_date': datetime.now().strftime('%Y-%m-%d')
    })
    save_companies(companies)
    return new_id

# ====================================
# PAYMENT MANAGEMENT
# ====================================

def load_payments():
    """Load all payments"""
    return _read_csv_dict(PAYMENTS_FILE)

def add_payment(bill_no, amount, payment_method='cash', reference='', customer_id=''):
    """Add payment record"""
    payments = load_payments()
    max_id = 0
    for p in payments:
        try:
            max_id = max(max_id, int(p.get('id', 0)))
        except:
            continue
    
    new_id = max_id + 1
    with open(PAYMENTS_FILE, mode='a', encoding='utf-8', newline='') as fh:
        writer = csv.writer(fh)
        writer.writerow([
            new_id,
            bill_no,
            datetime.now().strftime('%Y-%m-%d'),
            amount,
            payment_method,
            reference,
            customer_id
        ])
    
    # Record as debit transaction for customer
    if customer_id:
        add_customer_transaction(customer_id, 'debit', amount, f'Payment for {bill_no}', bill_no)
    
    return new_id

# ====================================
# INVOICE MANAGEMENT (Stock In)
# ====================================

def load_invoices():
    """Load all invoices"""
    return _read_csv_dict(INVOICES_FILE)

def get_next_invoice_no():
    """Generate next invoice number"""
    invoices = load_invoices()
    max_no = 0
    for inv in invoices:
        try:
            inv_no = inv.get('invoice_no', '')
            if inv_no.startswith('INV'):
                num = int(inv_no[3:])
                max_no = max(max_no, num)
        except:
            continue
    return f"INV{max_no + 1:05d}"

def add_invoice(supplier, total_amount, items_json):
    """Add new invoice for stock in"""
    invoice_no = get_next_invoice_no()
    
    with open(INVOICES_FILE, mode='a', encoding='utf-8', newline='') as fh:
        writer = csv.writer(fh)
        writer.writerow([
            invoice_no,
            datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            supplier,
            total_amount,
            items_json,
            session.get('user', 'system')
        ])
    
    return invoice_no

# ====================================
# STOCK MANAGEMENT
# ====================================

def log_stock_in(product_id, quantity, invoice_no=''):
    """Log stock in transaction"""
    if not os.path.exists(STOCK_IN_FILE):
        with open(STOCK_IN_FILE, mode='w', encoding='utf-8', newline='') as fh:
            writer = csv.writer(fh)
            writer.writerow(['id', 'product_id', 'quantity', 'date', 'invoice_no', 'user'])
    
    stock_logs = _read_csv_dict(STOCK_IN_FILE)
    max_id = 0
    for log in stock_logs:
        try:
            max_id = max(max_id, int(log.get('id', 0)))
        except:
            continue
    
    with open(STOCK_IN_FILE, mode='a', encoding='utf-8', newline='') as fh:
        writer = csv.writer(fh)
        writer.writerow([
            max_id + 1,
            product_id,
            quantity,
            datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            invoice_no,
            session.get('user', 'system')
        ])

def update_stock(product_id, quantity_change):
    """Update product stock quantity"""
    products = load_products()
    for p in products:
        if p['id'] == str(product_id):
            p['quantity'] = max(0, p['quantity'] + int(quantity_change))
            break
    save_products(products)

# ====================================
# SALES MANAGEMENT
# ====================================

def log_sale(product_id, quantity, total, bill_no=''):
    """Log a sale"""
    if not os.path.exists(SALES_FILE):
        with open(SALES_FILE, mode='w', encoding='utf-8', newline='') as fh:
            writer = csv.writer(fh)
            writer.writerow(['id', 'product_id', 'quantity', 'total', 'date', 'bill_no', 'user'])
    
    sales = _read_csv_dict(SALES_FILE)
    max_id = 0
    for sale in sales:
        try:
            max_id = max(max_id, int(sale.get('id', 0)))
        except:
            continue
    
    with open(SALES_FILE, mode='a', encoding='utf-8', newline='') as fh:
        writer = csv.writer(fh)
        writer.writerow([
            max_id + 1,
            product_id,
            quantity,
            total,
            datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            bill_no,
            session.get('user', 'system')
        ])

# ====================================
# ANALYTICS & REPORTING
# ====================================

def calculate_profit_loss():
    """Calculate comprehensive profit and loss"""
    # Total Revenue from Sales
    total_revenue = 0.0
    sales = _read_csv_dict(SALES_FILE)
    for sale in sales:
        try:
            total_revenue += float(sale.get('total', 0))
        except:
            pass
    
    # Total from Sell Bills
    sell_bills_revenue = 0.0
    bills = load_bills()
    for bill in bills:
        if bill.get('bill_type') == 'sell':
            try:
                sell_bills_revenue += float(bill.get('total_amount', 0))
            except:
                pass
    
    # Total Expenses
    total_expenses = 0.0
    expenses = load_expenses()
    for expense in expenses:
        try:
            total_expenses += float(expense.get('amount', 0))
        except:
            pass
    
    # Total Cost of Goods Sold (from buy bills)
    cogs = 0.0
    for bill in bills:
        if bill.get('bill_type') == 'buy':
            try:
                cogs += float(bill.get('total_amount', 0))
            except:
                pass
    
    # Calculate Gross and Net Profit
    gross_revenue = total_revenue + sell_bills_revenue
    gross_profit = gross_revenue - cogs
    net_profit = gross_profit - total_expenses
    
    return {
        'total_revenue': round(gross_revenue, 2),
        'sell_bills_revenue': round(sell_bills_revenue, 2),
        'direct_sales_revenue': round(total_revenue, 2),
        'cogs': round(cogs, 2),
        'total_expenses': round(total_expenses, 2),
        'gross_profit': round(gross_profit, 2),
        'net_profit': round(net_profit, 2)
    }

def get_dashboard_stats():
    """Get comprehensive dashboard statistics"""
    products = load_products()
    customers = load_customers()
    bills = load_bills()
    
    # Stock value
    total_stock_value = sum(p['quantity'] * p['cost'] for p in products)
    low_stock_count = sum(1 for p in products if p['quantity'] <= LOW_STOCK_THRESHOLD)
    
    # Customer stats
    total_credit = sum(c.get('total_credit', 0) for c in customers)
    total_debit = sum(c.get('total_debit', 0) for c in customers)
    
    # Recent bills
    recent_bills = sorted(bills, key=lambda x: x.get('date', ''), reverse=True)[:5]
    
    # Profit/Loss
    pl = calculate_profit_loss()
    
    return {
        'total_products': len(products),
        'low_stock_count': low_stock_count,
        'total_stock_value': round(total_stock_value, 2),
        'total_customers': len(customers),
        'total_credit': round(total_credit, 2),
        'total_debit': round(total_debit, 2),
        'net_outstanding': round(total_credit - total_debit, 2),
        'total_bills': len(bills),
        'recent_bills': recent_bills,
        'profit_loss': pl
    }

# ====================================
# ROUTES: AUTHENTICATION
# ====================================

@app.route('/')
def index():
    """Landing page"""
    if 'user' in session:
        return redirect(url_for('dashboard'))
    return render_template('index.html', lang=get_lang())

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Login page"""
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        
        role = authenticate_user(username, password)
        if role:
            session['user'] = username
            session['role'] = role
            flash(f'Welcome {username}!', 'success')
            next_url = request.args.get('next')
            return redirect(next_url or url_for('dashboard'))
        else:
            flash(MESSAGES[get_lang()]['invalid_credentials'], 'error')
    
    return render_template('login.html', lang=get_lang())

@app.route('/logout')
def logout():
    """Logout"""
    session.clear()
    flash('Logged out successfully.', 'success')
    return redirect(url_for('index'))

# ====================================
# ROUTES: DASHBOARD
# ====================================

@app.route('/dashboard')
@require_login
def dashboard():
    """Main dashboard"""
    stats = get_dashboard_stats()
    return render_template('dashboard.html', stats=stats, lang=get_lang())

# ====================================
# ROUTES: PRODUCTS
# ====================================

@app.route('/products')
@require_login
def products():
    """Product listing"""
    products_list = load_products()
    return render_template('products.html', products=products_list, lang=get_lang())

@app.route('/products/add', methods=['GET', 'POST'])
@require_login
def add_product_route():
    """Add product"""
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        price = request.form.get('price', 0)
        quantity = request.form.get('quantity', 0)
        cost = request.form.get('cost', 0)
        category = request.form.get('category', 'General').strip()
        
        try:
            append_product(name, price, quantity, cost, category)
            flash(MESSAGES[get_lang()]['product_added'], 'success')
            return redirect(url_for('products'))
        except Exception as e:
            flash(str(e), 'error')
    
    return render_template('add_product.html', lang=get_lang())

@app.route('/products/edit/<product_id>', methods=['GET', 'POST'])
@require_login
def edit_product(product_id):
    """Edit product"""
    products_list = load_products()
    product = None
    for p in products_list:
        if p['id'] == product_id:
            product = p
            break
    
    if not product:
        flash(MESSAGES[get_lang()]['product_not_found'], 'error')
        return redirect(url_for('products'))
    
    if request.method == 'POST':
        product['name'] = request.form.get('name', '').strip()
        product['price'] = float(request.form.get('price', 0))
        product['quantity'] = int(float(request.form.get('quantity', 0)))
        product['cost'] = float(request.form.get('cost', 0))
        product['category'] = request.form.get('category', 'General').strip()
        
        save_products(products_list)
        flash(MESSAGES[get_lang()]['product_updated'], 'success')
        return redirect(url_for('products'))
    
    return render_template('edit_product.html', product=product, lang=get_lang())

@app.route('/products/delete/<product_id>', methods=['POST'])
@require_login
def delete_product(product_id):
    """Delete product"""
    products_list = load_products()
    products_list = [p for p in products_list if p['id'] != product_id]
    save_products(products_list)
    flash(MESSAGES[get_lang()]['product_deleted'], 'success')
    return redirect(url_for('products'))

# ====================================
# ROUTES: CUSTOMERS
# ====================================

@app.route('/customers')
@require_login
def customers():
    """Customer listing with credit/debit"""
    customers_list = load_customers()
    return render_template('customers.html', customers=customers_list, lang=get_lang())

@app.route('/customers/add', methods=['GET', 'POST'])
@require_login
def add_customer_route():
    """Add customer"""
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        phone = request.form.get('phone', '').strip()
        email = request.form.get('email', '').strip()
        address = request.form.get('address', '').strip()
        company = request.form.get('company', '').strip()
        
        try:
            add_customer(name, phone, email, address, company)
            flash(MESSAGES[get_lang()]['customer_added'], 'success')
            return redirect(url_for('customers'))
        except Exception as e:
            flash(str(e), 'error')
    
    companies_list = load_companies()
    return render_template('add_customer.html', companies=companies_list, lang=get_lang())

@app.route('/customers/<customer_id>')
@require_login
def customer_detail(customer_id):
    """Customer detail with transactions"""
    customers_list = load_customers()
    customer = None
    for c in customers_list:
        if c['id'] == customer_id:
            customer = c
            break
    
    if not customer:
        flash('Customer not found', 'error')
        return redirect(url_for('customers'))
    
    # Get customer transactions
    all_transactions = _read_csv_dict(CUSTOMER_TRANSACTIONS_FILE)
    transactions = [t for t in all_transactions if t.get('customer_id') == customer_id]
    transactions.sort(key=lambda x: x.get('date', ''), reverse=True)
    
    # Get customer bills
    all_bills = load_bills()
    customer_bills = [b for b in all_bills if b.get('customer_id') == customer_id]
    
    return render_template('customer_detail.html', customer=customer, 
                         transactions=transactions, bills=customer_bills, lang=get_lang())

# ====================================
# ROUTES: BILLS
# ====================================

@app.route('/bills')
@require_login
def bills():
    """Bills listing"""
    bills_list = load_bills()
    bills_list.sort(key=lambda x: x.get('date', ''), reverse=True)
    return render_template('bills.html', bills=bills_list, lang=get_lang())

@app.route('/bills/add', methods=['GET', 'POST'])
@require_login
def add_bill_route():
    """Add bill (buy or sell)"""
    if request.method == 'POST':
        bill_type = request.form.get('bill_type', 'sell')
        customer_id = request.form.get('customer_id', '').strip()
        customer_name = request.form.get('customer_name', '').strip()
        customer_phone = request.form.get('customer_phone', '').strip()
        total_amount = float(request.form.get('total_amount', 0))
        net_amount = float(request.form.get('net_amount', 0))
        due_amount = float(request.form.get('due_amount', 0))
        payment_method = request.form.get('payment_method', 'cash')
        description = request.form.get('description', '').strip()
        items_json = request.form.get('items_json', '')
        
        # Handle file upload
        picture_path = ''
        if 'bill_picture' in request.files:
            file = request.files['bill_picture']
            if file and file.filename and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                filename = f"{timestamp}_{filename}"
                filepath = os.path.join(UPLOAD_DIR, filename)
                file.save(filepath)
                picture_path = filename
        
        try:
            bill_no = add_bill(bill_type, customer_id, customer_name, customer_phone, 
                             total_amount, net_amount, due_amount, payment_method, 
                             description, picture_path, items_json)
            
            # Update product stock if items provided
            if items_json:
                try:
                    items = json.loads(items_json)
                    for item in items:
                        product_id = item.get('product_id')
                        quantity = int(item.get('quantity', 0))
                        if bill_type == 'sell':
                            update_stock(product_id, -quantity)
                            log_sale(product_id, quantity, item.get('total', 0), bill_no)
                        elif bill_type == 'buy':
                            update_stock(product_id, quantity)
                            log_stock_in(product_id, quantity, bill_no)
                except:
                    pass
            
            flash(MESSAGES[get_lang()]['bill_added'], 'success')
            return redirect(url_for('bills'))
        except Exception as e:
            flash(str(e), 'error')
    
    customers_list = load_customers()
    products_list = load_products()
    return render_template('add_bill.html', customers=customers_list, 
                         products=products_list, lang=get_lang())

@app.route('/bills/<bill_no>')
@require_login
def bill_detail(bill_no):
    """Bill detail view"""
    bills_list = load_bills()
    bill = None
    for b in bills_list:
        if b.get('bill_no') == bill_no:
            bill = b
            break
    
    if not bill:
        flash('Bill not found', 'error')
        return redirect(url_for('bills'))
    
    # Parse items if available
    items = []
    if bill.get('items_json'):
        try:
            items = json.loads(bill.get('items_json', '[]'))
        except:
            pass
    
    # Get payments for this bill
    all_payments = load_payments()
    bill_payments = [p for p in all_payments if p.get('bill_no') == bill_no]
    
    return render_template('bill_detail.html', bill=bill, items=items, 
                         payments=bill_payments, lang=get_lang())

# ====================================
# ROUTES: EXPENSES
# ====================================

@app.route('/expenses')
@require_login
def expenses():
    """Expenses listing"""
    expenses_list = load_expenses()
    expenses_list.sort(key=lambda x: x.get('date', ''), reverse=True)
    
    # Calculate totals by category
    category_totals = {}
    for exp in expenses_list:
        cat = exp.get('category', 'Other')
        amt = float(exp.get('amount', 0))
        category_totals[cat] = category_totals.get(cat, 0) + amt
    
    return render_template('expenses.html', expenses=expenses_list, 
                         category_totals=category_totals, lang=get_lang())

@app.route('/expenses/add', methods=['GET', 'POST'])
@require_login
def add_expense_route():
    """Add expense"""
    if request.method == 'POST':
        category = request.form.get('category', 'Other').strip()
        amount = float(request.form.get('amount', 0))
        description = request.form.get('description', '').strip()
        paid_to = request.form.get('paid_to', '').strip()
        payment_method = request.form.get('payment_method', 'cash')
        phone_number = request.form.get('phone_number', '').strip()
        
        try:
            add_expense(category, amount, description, paid_to, payment_method, phone_number)
            flash(MESSAGES[get_lang()]['expense_added'], 'success')
            return redirect(url_for('expenses'))
        except Exception as e:
            flash(str(e), 'error')
    
    return render_template('add_expense.html', lang=get_lang())

# ====================================
# ROUTES: COMPANIES
# ====================================

@app.route('/companies')
@require_login
def companies():
    """Companies listing"""
    companies_list = load_companies()
    return render_template('companies.html', companies=companies_list, lang=get_lang())

@app.route('/companies/add', methods=['GET', 'POST'])
@require_login
def add_company_route():
    """Add company"""
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        phone = request.form.get('phone', '').strip()
        email = request.form.get('email', '').strip()
        address = request.form.get('address', '').strip()
        contact_person = request.form.get('contact_person', '').strip()
        
        try:
            add_company(name, phone, email, address, contact_person)
            flash(MESSAGES[get_lang()]['company_added'], 'success')
            return redirect(url_for('companies'))
        except Exception as e:
            flash(str(e), 'error')
    
    return render_template('add_company.html', lang=get_lang())

# ====================================
# ROUTES: STOCK IN & INVOICES
# ====================================

@app.route('/stock-in')
@require_login
def stock_in():
    """Stock in listing"""
    invoices_list = load_invoices()
    invoices_list.sort(key=lambda x: x.get('date', ''), reverse=True)
    return render_template('stock_in.html', invoices=invoices_list, lang=get_lang())

@app.route('/stock-in/add', methods=['GET', 'POST'])
@require_login
def add_stock_in():
    """Add stock in with invoice"""
    if request.method == 'POST':
        supplier = request.form.get('supplier', '').strip()
        items_json = request.form.get('items_json', '')
        total_amount = float(request.form.get('total_amount', 0))
        
        try:
            invoice_no = add_invoice(supplier, total_amount, items_json)
            
            # Update product stock
            if items_json:
                try:
                    items = json.loads(items_json)
                    for item in items:
                        product_id = item.get('product_id')
                        quantity = int(item.get('quantity', 0))
                        update_stock(product_id, quantity)
                        log_stock_in(product_id, quantity, invoice_no)
                except:
                    pass
            
            flash(MESSAGES[get_lang()]['stock_in_success'], 'success')
            return redirect(url_for('stock_in'))
        except Exception as e:
            flash(str(e), 'error')
    
    products_list = load_products()
    companies_list = load_companies()
    return render_template('add_stock_in.html', products=products_list, 
                         companies=companies_list, lang=get_lang())

# ====================================
# ROUTES: PAYMENTS
# ====================================

@app.route('/payments')
@require_login
def payments():
    """Payments listing"""
    payments_list = load_payments()
    payments_list.sort(key=lambda x: x.get('date', ''), reverse=True)
    return render_template('payments.html', payments=payments_list, lang=get_lang())

@app.route('/payments/add', methods=['GET', 'POST'])
@require_login
def add_payment_route():
    """Add payment"""
    if request.method == 'POST':
        bill_no = request.form.get('bill_no', '').strip()
        amount = float(request.form.get('amount', 0))
        payment_method = request.form.get('payment_method', 'cash')
        reference = request.form.get('reference', '').strip()
        customer_id = request.form.get('customer_id', '').strip()
        
        try:
            add_payment(bill_no, amount, payment_method, reference, customer_id)
            flash(MESSAGES[get_lang()]['payment_recorded'], 'success')
            return redirect(url_for('payments'))
        except Exception as e:
            flash(str(e), 'error')
    
    bills_list = load_bills()
    customers_list = load_customers()
    return render_template('add_payment.html', bills=bills_list, 
                         customers=customers_list, lang=get_lang())

# ====================================
# ROUTES: PROFIT & LOSS
# ====================================

@app.route('/profit-loss')
@require_login
def profit_loss():
    """Profit and Loss statement"""
    pl_data = calculate_profit_loss()
    
    # Get expense breakdown
    expenses_list = load_expenses()
    expense_categories = {}
    for exp in expenses_list:
        cat = exp.get('category', 'Other')
        amt = float(exp.get('amount', 0))
        expense_categories[cat] = expense_categories.get(cat, 0) + amt
    
    return render_template('profit_loss.html', pl=pl_data, 
                         expense_categories=expense_categories, lang=get_lang())

# ====================================
# ROUTES: REPORTS
# ====================================

@app.route('/reports')
@require_login
def reports():
    """Reports page"""
    stats = get_dashboard_stats()
    return render_template('reports.html', stats=stats, lang=get_lang())

# ====================================
# API ROUTES
# ====================================

@app.route('/api/products', methods=['GET'])
@require_login
def api_products():
    """API endpoint for products"""
    products_list = load_products()
    return jsonify(products_list)

@app.route('/api/customers', methods=['GET'])
@require_login
def api_customers():
    """API endpoint for customers"""
    customers_list = load_customers()
    return jsonify(customers_list)

@app.route('/api/dashboard-stats', methods=['GET'])
@require_login
def api_dashboard_stats():
    """API endpoint for dashboard stats"""
    stats = get_dashboard_stats()
    return jsonify(stats)

# ====================================
# FILE UPLOAD ROUTE
# ====================================

@app.route('/uploads/bill_pictures/<filename>')
@require_login
def uploaded_file(filename):
    """Serve uploaded bill pictures (safe)"""
    # Ensure filename is safe and allowed
    filename = secure_filename(filename)
    if not allowed_file(filename):
        abort(404)
    filepath = os.path.join(UPLOAD_DIR, filename)
    if not os.path.exists(filepath):
        abort(404)
    return send_from_directory(UPLOAD_DIR, filename)


@app.after_request
def set_security_headers(response):
    """Set common security headers"""
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'SAMEORIGIN'
    response.headers['Referrer-Policy'] = 'no-referrer-when-downgrade'
    response.headers['Content-Security-Policy'] = "default-src 'self' 'unsafe-inline' data: https://cdnjs.cloudflare.com https://code.jquery.com"
    return response

# ====================================
# APP RUNNER
# ====================================

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
