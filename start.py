#!/usr/bin/env python3
"""
Scout & Guide Shop POS System v2
Complete Flask application with all fixes
"""

import os
from flask import Flask, jsonify, render_template, request, session, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
from decimal import Decimal
import enum
import secrets

# ============================================================================
# APP SETUP
# ============================================================================

app = Flask(__name__,
            template_folder='app/templates',
            static_folder='app/static')

# No literal default. A baked-in key signs everyone's session cookies with a
# value printed in a public repo, which means anyone can forge one. Unset gets a
# random key and a loud warning instead: sessions do not survive a restart,
# which is annoying enough to get SECRET_KEY set and harmless if it is not.
_secret = os.environ.get('SECRET_KEY')

if not _secret:
    _secret = secrets.token_urlsafe(48)
    print('WARNING: SECRET_KEY is not set. Using a random one, so everybody is '
          'signed out whenever this restarts. Set SECRET_KEY to fix that.')

app.config['SECRET_KEY'] = _secret
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get(
    'DATABASE_URL', 
    # No credentials in here. This repository is public.
    'mysql+pymysql://root@localhost/scout_guide_shop'
)
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
CORS(app)

# ============================================================================
# ENUMS
# ============================================================================

class UserRole(enum.Enum):
    CASHIER = 'CASHIER'
    SUPERVISOR = 'SUPERVISOR'
    ADMIN = 'ADMIN'

class ShopSection(enum.Enum):
    SCOUTS = 'scouts'
    GUIDES = 'guides'
    SHARED = 'shared'

class TransactionStatus(enum.Enum):
    PENDING = 'pending'
    COMPLETED = 'completed'
    VOIDED = 'voided'
    REFUNDED = 'refunded'

class PaymentMethod(enum.Enum):
    CASH = 'cash'
    CARD = 'card'
    MIXED = 'mixed'

# ============================================================================
# MODELS
# ============================================================================

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    pin_hash = db.Column(db.String(255), nullable=True)
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    email = db.Column(db.String(120), nullable=True)
    role = db.Column(db.Enum(UserRole), default=UserRole.CASHIER, nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime, nullable=True)

    # Set on any account created by the seed or the setup script. Until it is
    # cleared, that account can sign in and do exactly one thing: choose new
    # credentials. This is what stops a published starting password from still
    # working on a till six months later.
    must_change_password = db.Column(db.Boolean, default=True, nullable=False)
    must_change_pin = db.Column(db.Boolean, default=True, nullable=False)

    # The one account that exists so somebody can always get in when the others
    # are locked out or forgotten. Its password is set deliberately, from the
    # environment, so it is never asked to change it.
    is_break_glass = db.Column(db.Boolean, default=False, nullable=False)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def check_pin(self, pin):
        if not self.pin_hash:
            return False
        return check_password_hash(self.pin_hash, str(pin))
    
    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"
    
    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'first_name': self.first_name,
            'last_name': self.last_name,
            'full_name': self.full_name,
            'email': self.email,
            'role': self.role.value if self.role else 'CASHIER',
            'is_active': self.is_active,
            'last_login': self.last_login.isoformat() if self.last_login else None
        }

class Category(db.Model):
    __tablename__ = 'categories'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=True)
    icon = db.Column(db.String(50), nullable=True)
    color = db.Column(db.String(7), default='#6B46C1')
    display_order = db.Column(db.Integer, default=0)
    is_badge_category = db.Column(db.Boolean, default=False)
    is_active = db.Column(db.Boolean, default=True)
    has_size = db.Column(db.Boolean, default=False)
    has_age = db.Column(db.Boolean, default=False)
    has_gender = db.Column(db.Boolean, default=False)
    has_type = db.Column(db.Boolean, default=False)
    has_color = db.Column(db.Boolean, default=False)
    
    subcategories = db.relationship('SubCategory', backref='category', lazy='dynamic')
    products = db.relationship('Product', backref='category', lazy='dynamic')
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'icon': self.icon,
            'color': self.color,
            'display_order': self.display_order,
            'is_badge_category': self.is_badge_category or False,
            'is_active': self.is_active,
            'has_size': self.has_size or False,
            'has_age': self.has_age or False,
            'has_gender': self.has_gender or False,
            'has_type': self.has_type or False,
            'has_color': self.has_color or False,
            'product_count': self.products.filter_by(is_active=True).count() if self.products else 0
        }

class SubCategory(db.Model):
    __tablename__ = 'subcategories'
    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(db.Integer, db.ForeignKey('categories.id'), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=True)
    display_order = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    
    products = db.relationship('Product', backref='subcategory', lazy='dynamic')
    
    def to_dict(self):
        return {
            'id': self.id,
            'category_id': self.category_id,
            'category_name': self.category.name if self.category else None,
            'name': self.name,
            'description': self.description,
            'display_order': self.display_order,
            'is_active': self.is_active
        }

class Product(db.Model):
    __tablename__ = 'products'
    id = db.Column(db.Integer, primary_key=True)
    sku = db.Column(db.String(50), unique=True, nullable=False)
    barcode = db.Column(db.String(50), nullable=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    category_id = db.Column(db.Integer, db.ForeignKey('categories.id'))
    subcategory_id = db.Column(db.Integer, db.ForeignKey('subcategories.id'))
    cost_price = db.Column(db.Numeric(10,2), default=0.00)
    price = db.Column(db.Numeric(10,2), nullable=False)
    tax_rate = db.Column(db.Numeric(5,2), default=20.00)
    image_url = db.Column(db.String(500), nullable=True)
    is_active = db.Column(db.Boolean, default=True)
    size = db.Column(db.String(20), nullable=True)
    age = db.Column(db.String(20), nullable=True)
    gender = db.Column(db.String(20), nullable=True)
    product_type = db.Column(db.String(20), nullable=True)
    color = db.Column(db.String(50), nullable=True)
    
    stock_items = db.relationship('StockItem', backref='product', lazy='dynamic')
    
    def to_dict(self):
        stock = {}
        for item in self.stock_items:
            stock[item.section.value] = item.quantity
        return {
            'id': self.id,
            'sku': self.sku,
            'barcode': self.barcode,
            'name': self.name,
            'description': self.description,
            'category_id': self.category_id,
            'category_name': self.category.name if self.category else None,
            'subcategory_id': self.subcategory_id,
            'subcategory_name': self.subcategory.name if self.subcategory else None,
            'cost_price': float(self.cost_price) if self.cost_price else 0,
            'price': float(self.price) if self.price else 0,
            'tax_rate': float(self.tax_rate) if self.tax_rate else 0,
            'image_url': self.image_url,
            'is_active': self.is_active,
            'size': self.size,
            'age': self.age,
            'gender': self.gender,
            'product_type': self.product_type,
            'color': self.color,
            'stock': stock
        }

class StockItem(db.Model):
    __tablename__ = 'stock_items'
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False)
    section = db.Column(db.Enum(ShopSection), nullable=False)
    quantity = db.Column(db.Integer, default=0)

class Transaction(db.Model):
    __tablename__ = 'transactions'
    id = db.Column(db.Integer, primary_key=True)
    transaction_number = db.Column(db.String(50), unique=True, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    section = db.Column(db.Enum(ShopSection), default=ShopSection.SCOUTS)
    subtotal = db.Column(db.Numeric(10,2), default=0.00)
    tax_amount = db.Column(db.Numeric(10,2), default=0.00)
    total_amount = db.Column(db.Numeric(10,2), nullable=False)
    payment_method = db.Column(db.Enum(PaymentMethod), default=PaymentMethod.CASH)
    cash_amount = db.Column(db.Numeric(10,2), default=0.00)
    card_amount = db.Column(db.Numeric(10,2), default=0.00)
    change_given = db.Column(db.Numeric(10,2), default=0.00)
    status = db.Column(db.Enum(TransactionStatus), default=TransactionStatus.PENDING)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', backref='transactions')
    items = db.relationship('TransactionItem', backref='transaction', lazy='dynamic')
    
    def to_dict(self):
        return {
            'id': self.id,
            'transaction_number': self.transaction_number,
            'user_id': self.user_id,
            'user': self.user.full_name if self.user else 'Unknown',
            'section': self.section.value if self.section else 'scouts',
            'subtotal': float(self.subtotal) if self.subtotal else 0,
            'tax_amount': float(self.tax_amount) if self.tax_amount else 0,
            'total_amount': float(self.total_amount) if self.total_amount else 0,
            'payment_method': self.payment_method.value if self.payment_method else 'cash',
            'cash_amount': float(self.cash_amount) if self.cash_amount else 0,
            'card_amount': float(self.card_amount) if self.card_amount else 0,
            'change_given': float(self.change_given) if self.change_given else 0,
            'status': self.status.value if self.status else 'pending',
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'item_count': self.items.count() if self.items else 0,
            'items': [i.to_dict() for i in self.items] if self.items else []
        }

class TransactionItem(db.Model):
    __tablename__ = 'transaction_items'
    id = db.Column(db.Integer, primary_key=True)
    transaction_id = db.Column(db.Integer, db.ForeignKey('transactions.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False)
    product_name = db.Column(db.String(200), nullable=False)
    product_sku = db.Column(db.String(50), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Numeric(10,2), nullable=False)
    tax_rate = db.Column(db.Numeric(5,2), default=0)
    line_total = db.Column(db.Numeric(10,2), nullable=False)
    
    def to_dict(self):
        return {
            'id': self.id,
            'product_id': self.product_id,
            'product_name': self.product_name,
            'product_sku': self.product_sku,
            'quantity': self.quantity,
            'unit_price': float(self.unit_price) if self.unit_price else 0,
            'tax_rate': float(self.tax_rate) if self.tax_rate else 0,
            'line_total': float(self.line_total) if self.line_total else 0
        }

class ShopSettings(db.Model):
    __tablename__ = 'shop_settings'
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(100), unique=True, nullable=False)
    value = db.Column(db.Text, nullable=True)

# ============================================================================
# ROUTES - ROOT
# ============================================================================

@app.route('/')
def index():
    return redirect(url_for('pos_login'))

@app.route('/health')
def health():
    return jsonify({'status': 'healthy'})

# ============================================================================
# ROUTES - POS
# ============================================================================

@app.route('/pos')
@app.route('/pos/')
def pos_index():
    if 'pos_user_id' not in session:
        return redirect(url_for('pos_login'))
    return render_template('pos/main.html')

@app.route('/pos/login', methods=['GET', 'POST'])
def pos_login():
    if request.method == 'POST':
        data = request.get_json() if request.is_json else request.form
        pin = data.get('pin', '')
        
        users = User.query.filter_by(is_active=True).all()
        for u in users:
            if u.check_pin(pin):
                if u.must_change_pin:
                    session['pending_user_id'] = u.id
                    if request.is_json:
                        return jsonify({'success': True,
                                        'redirect': url_for('change_pin')})
                    return redirect(url_for('change_pin'))

                session['pos_user_id'] = u.id
                session['pos_user_name'] = u.full_name
                session['pos_user_role'] = u.role.value if u.role else 'CASHIER'
                u.last_login = datetime.utcnow()
                db.session.commit()
                if request.is_json:
                    return jsonify({'success': True, 'redirect': url_for('pos_index')})
                return redirect(url_for('pos_index'))
        
        if request.is_json:
            return jsonify({'success': False, 'error': 'Invalid PIN'}), 401
        return render_template('pos/login.html', error='Invalid PIN')
    
    return render_template('pos/login.html')

@app.route('/pos/logout')
def pos_logout():
    session.pop('pos_user_id', None)
    session.pop('pos_user_name', None)
    session.pop('pos_user_role', None)
    return redirect(url_for('pos_login'))

# ============================================================================
# ROUTES - ADMIN
# ============================================================================

@app.route('/admin')
@app.route('/admin/')
def admin_index():
    if 'admin_user_id' not in session:
        return redirect(url_for('admin_login'))
    return render_template('admin/dashboard.html')

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        data = request.get_json() if request.is_json else request.form
        username = data.get('username', '')
        password = data.get('password', '')
        
        user = User.query.filter_by(username=username, is_active=True).first()
        if user and user.check_password(password):
            if user.role in [UserRole.ADMIN, UserRole.SUPERVISOR]:
                # A starting password gets you to the change form and nowhere
                # else. The session records who they are but is not yet a
                # signed-in session: admin_user_id stays unset, so every
                # admin page still bounces them back to the login.
                if user.must_change_password:
                    session['pending_user_id'] = user.id
                    if request.is_json:
                        return jsonify({'success': True,
                                        'redirect': url_for('change_password')})
                    return redirect(url_for('change_password'))

                session['admin_user_id'] = user.id
                session['admin_user_name'] = user.full_name
                session['admin_user_role'] = user.role.value if user.role else 'ADMIN'
                user.last_login = datetime.utcnow()
                db.session.commit()
                if request.is_json:
                    return jsonify({'success': True, 'redirect': url_for('admin_index')})
                return redirect(url_for('admin_index'))
        
        if request.is_json:
            return jsonify({'success': False, 'error': 'Invalid credentials'}), 401
        return render_template('admin/login.html', error='Invalid credentials')
    
    return render_template('admin/login.html')

MIN_PASSWORD_LENGTH = 12
PIN_LENGTH = 4


@app.route('/change-password', methods=['GET', 'POST'])
def change_password():
    """
    Choose a new password. The only page a starting password can reach.

    The account is identified from pending_user_id, which is set by a
    successful sign-in and nothing else, so this cannot be used to change
    somebody's password without knowing their current one.
    """
    user_id = session.get('pending_user_id')

    if not user_id:
        return redirect(url_for('admin_login'))

    user = User.query.get(user_id)

    if not user:
        session.pop('pending_user_id', None)
        return redirect(url_for('admin_login'))

    if request.method == 'POST':
        data = request.get_json() if request.is_json else request.form
        new = data.get('new_password', '')
        confirm = data.get('confirm_password', '')

        problem = None

        if new != confirm:
            problem = 'Those two passwords are not the same.'
        elif len(new) < MIN_PASSWORD_LENGTH:
            problem = f'Use at least {MIN_PASSWORD_LENGTH} characters.'
        elif user.check_password(new):
            # The whole point. The starting password must stop working.
            problem = 'That is the password you signed in with. Choose a different one.'

        if problem:
            if request.is_json:
                return jsonify({'success': False, 'error': problem}), 400
            return render_template('admin/change_password.html', error=problem)

        user.password_hash = generate_password_hash(new)
        user.must_change_password = False
        db.session.commit()

        session.pop('pending_user_id', None)
        session['admin_user_id'] = user.id
        session['admin_user_name'] = user.full_name
        session['admin_user_role'] = user.role.value if user.role else 'ADMIN'

        if request.is_json:
            return jsonify({'success': True, 'redirect': url_for('admin_index')})
        return redirect(url_for('admin_index'))

    return render_template('admin/change_password.html')


@app.route('/change-pin', methods=['GET', 'POST'])
def change_pin():
    """The same, for the PIN the till signs in with."""
    user_id = session.get('pending_user_id')

    if not user_id:
        return redirect(url_for('pos_login'))

    user = User.query.get(user_id)

    if not user:
        session.pop('pending_user_id', None)
        return redirect(url_for('pos_login'))

    if request.method == 'POST':
        data = request.get_json() if request.is_json else request.form
        new = str(data.get('new_pin', '')).strip()
        confirm = str(data.get('confirm_pin', '')).strip()

        problem = None

        if new != confirm:
            problem = 'Those two PINs are not the same.'
        elif not new.isdigit() or len(new) != PIN_LENGTH:
            problem = f'A PIN is {PIN_LENGTH} digits.'
        elif user.check_pin(new):
            problem = 'That is the PIN you signed in with. Choose a different one.'
        elif len(set(new)) == 1 or new in ('1234', '4321', '0123'):
            problem = 'That PIN is too easy to guess.'
        else:
            # PINs identify the user on their own here, so two people cannot
            # share one - the till would sign in whoever it matched first.
            taken = [u for u in User.query.filter_by(is_active=True).all()
                     if u.id != user.id and u.pin_hash and u.check_pin(new)]
            if taken:
                problem = 'Somebody else already uses that PIN.'

        if problem:
            if request.is_json:
                return jsonify({'success': False, 'error': problem}), 400
            return render_template('pos/change_pin.html', error=problem)

        user.pin_hash = generate_password_hash(new)
        user.must_change_pin = False
        db.session.commit()

        session.pop('pending_user_id', None)
        session['pos_user_id'] = user.id
        session['pos_user_name'] = user.full_name
        session['pos_user_role'] = user.role.value if user.role else 'CASHIER'

        if request.is_json:
            return jsonify({'success': True, 'redirect': url_for('pos_index')})
        return redirect(url_for('pos_index'))

    return render_template('pos/change_pin.html')


@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_user_id', None)
    session.pop('admin_user_name', None)
    session.pop('admin_user_role', None)
    return redirect(url_for('admin_login'))

@app.route('/admin/products')
def admin_products():
    if 'admin_user_id' not in session:
        return redirect(url_for('admin_login'))
    return render_template('admin/products.html')

@app.route('/admin/categories')
def admin_categories():
    if 'admin_user_id' not in session:
        return redirect(url_for('admin_login'))
    return render_template('admin/categories.html')

@app.route('/admin/stock')
def admin_stock():
    if 'admin_user_id' not in session:
        return redirect(url_for('admin_login'))
    return render_template('admin/stock.html')

@app.route('/admin/transactions')
def admin_transactions():
    if 'admin_user_id' not in session:
        return redirect(url_for('admin_login'))
    return render_template('admin/transactions.html')

@app.route('/admin/reports')
def admin_reports():
    if 'admin_user_id' not in session:
        return redirect(url_for('admin_login'))
    return render_template('admin/reports.html')

@app.route('/admin/users')
def admin_users():
    if 'admin_user_id' not in session:
        return redirect(url_for('admin_login'))
    return render_template('admin/users.html')

@app.route('/admin/settings')
def admin_settings():
    if 'admin_user_id' not in session:
        return redirect(url_for('admin_login'))
    return render_template('admin/settings.html')

# ============================================================================
# API ROUTES - Products
# ============================================================================

@app.route('/api/v1/products', methods=['GET'])
def api_products():
    try:
        category_id = request.args.get('category_id', type=int)
        search = request.args.get('search', '')
        
        query = Product.query.filter_by(is_active=True)
        
        if category_id:
            query = query.filter_by(category_id=category_id)
        if search:
            query = query.filter(
                db.or_(
                    Product.name.ilike(f'%{search}%'),
                    Product.sku.ilike(f'%{search}%'),
                    Product.barcode.ilike(f'%{search}%')
                )
            )
        
        products = query.order_by(Product.name).all()
        return jsonify({'products': [p.to_dict() for p in products]})
    except Exception as e:
        print(f"API Error: {e}")
        return jsonify({'error': str(e), 'products': []})

@app.route('/api/v1/products/<int:id>', methods=['GET'])
def api_product(id):
    try:
        product = Product.query.get_or_404(id)
        return jsonify(product.to_dict())
    except Exception as e:
        return jsonify({'error': str(e)}), 404

@app.route('/api/v1/products', methods=['POST'])
def api_create_product():
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': 'No data provided'}), 400
        
        product = Product(
            sku=data.get('sku'),
            barcode=data.get('barcode') if data.get('barcode') else None,
            name=data.get('name'),
            description=data.get('description'),
            category_id=int(data.get('category_id')) if data.get('category_id') else None,
            subcategory_id=int(data.get('subcategory_id')) if data.get('subcategory_id') else None,
            cost_price=float(data.get('cost_price', 0)) if data.get('cost_price') else 0,
            price=float(data.get('price', 0)),
            tax_rate=float(data.get('tax_rate', 20)),
            size=data.get('size'),
            age=data.get('age'),
            gender=data.get('gender'),
            product_type=data.get('product_type'),
            color=data.get('color'),
            is_active=True
        )
        db.session.add(product)
        db.session.flush()
        
        for section in ShopSection:
            stock = StockItem(product_id=product.id, section=section, quantity=0)
            db.session.add(stock)
        
        db.session.commit()
        return jsonify({'success': True, 'product': product.to_dict()})
    except Exception as e:
        db.session.rollback()
        print(f"Create product error: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/v1/products/<int:id>', methods=['PUT'])
def api_update_product(id):
    try:
        product = Product.query.get_or_404(id)
        data = request.get_json()
        
        if data.get('name'): product.name = data['name']
        if data.get('sku'): product.sku = data['sku']
        if 'barcode' in data: product.barcode = data['barcode'] if data['barcode'] else None
        if 'description' in data: product.description = data['description']
        if 'category_id' in data: product.category_id = int(data['category_id']) if data['category_id'] else None
        if 'subcategory_id' in data: product.subcategory_id = int(data['subcategory_id']) if data['subcategory_id'] else None
        if 'cost_price' in data: product.cost_price = float(data['cost_price']) if data['cost_price'] else 0
        if 'price' in data: product.price = float(data['price'])
        if 'tax_rate' in data: product.tax_rate = float(data['tax_rate']) if data['tax_rate'] else 20
        if 'size' in data: product.size = data['size']
        if 'age' in data: product.age = data['age']
        if 'gender' in data: product.gender = data['gender']
        if 'product_type' in data: product.product_type = data['product_type']
        if 'color' in data: product.color = data['color']
        if 'is_active' in data: product.is_active = data['is_active']
        
        db.session.commit()
        return jsonify({'success': True, 'product': product.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/v1/products/<int:id>', methods=['DELETE'])
def api_delete_product(id):
    try:
        product = Product.query.get_or_404(id)
        product.is_active = False
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/v1/products/barcode/<barcode>')
def api_product_by_barcode(barcode):
    product = Product.query.filter_by(barcode=barcode, is_active=True).first()
    if product:
        return jsonify(product.to_dict())
    return jsonify({'error': 'Product not found'}), 404

# ============================================================================
# API ROUTES - Categories
# ============================================================================

@app.route('/api/v1/categories', methods=['GET'])
def api_categories():
    try:
        categories = Category.query.filter_by(is_active=True).order_by(Category.display_order).all()
        return jsonify({'categories': [c.to_dict() for c in categories]})
    except Exception as e:
        print(f"Categories API Error: {e}")
        return jsonify({'error': str(e), 'categories': []})

@app.route('/api/v1/categories/<int:id>', methods=['GET'])
def api_category(id):
    try:
        category = Category.query.get_or_404(id)
        return jsonify(category.to_dict())
    except Exception as e:
        return jsonify({'error': str(e)}), 404

@app.route('/api/v1/categories', methods=['POST'])
def api_create_category():
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': 'No data provided'}), 400
        
        category = Category(
            name=data.get('name', 'New Category'),
            description=data.get('description'),
            icon=data.get('icon'),
            color=data.get('color', '#6B46C1'),
            display_order=int(data.get('display_order', 0)),
            is_badge_category=bool(data.get('is_badge_category', False)),
            has_size=bool(data.get('has_size', False)),
            has_age=bool(data.get('has_age', False)),
            has_gender=bool(data.get('has_gender', False)),
            has_type=bool(data.get('has_type', False)),
            has_color=bool(data.get('has_color', False)),
            is_active=True
        )
        db.session.add(category)
        db.session.commit()
        return jsonify({'success': True, 'category': category.to_dict()})
    except Exception as e:
        db.session.rollback()
        print(f"Create category error: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/v1/categories/<int:id>', methods=['PUT'])
def api_update_category(id):
    try:
        category = Category.query.get_or_404(id)
        data = request.get_json()
        
        if data.get('name'): category.name = data['name']
        if 'description' in data: category.description = data['description']
        if 'icon' in data: category.icon = data['icon']
        if 'color' in data: category.color = data['color']
        if 'display_order' in data: category.display_order = int(data['display_order'])
        if 'is_badge_category' in data: category.is_badge_category = bool(data['is_badge_category'])
        if 'has_size' in data: category.has_size = bool(data['has_size'])
        if 'has_age' in data: category.has_age = bool(data['has_age'])
        if 'has_gender' in data: category.has_gender = bool(data['has_gender'])
        if 'has_type' in data: category.has_type = bool(data['has_type'])
        if 'has_color' in data: category.has_color = bool(data['has_color'])
        
        db.session.commit()
        return jsonify({'success': True, 'category': category.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/v1/categories/<int:id>', methods=['DELETE'])
def api_delete_category(id):
    try:
        category = Category.query.get_or_404(id)
        category.is_active = False
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/v1/subcategories', methods=['GET'])
def api_subcategories():
    try:
        category_id = request.args.get('category_id', type=int)
        query = SubCategory.query.filter_by(is_active=True)
        if category_id:
            query = query.filter_by(category_id=category_id)
        subcategories = query.order_by(SubCategory.display_order).all()
        return jsonify({'subcategories': [s.to_dict() for s in subcategories]})
    except Exception as e:
        return jsonify({'error': str(e), 'subcategories': []})

@app.route('/api/v1/subcategories', methods=['POST'])
def api_create_subcategory():
    try:
        data = request.get_json()
        subcategory = SubCategory(
            category_id=int(data['category_id']),
            name=data['name'],
            description=data.get('description'),
            display_order=int(data.get('display_order', 0))
        )
        db.session.add(subcategory)
        db.session.commit()
        return jsonify({'success': True, 'subcategory': subcategory.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

# ============================================================================
# API ROUTES - Stock
# ============================================================================

@app.route('/api/v1/stock', methods=['GET'])
def api_stock():
    try:
        section = request.args.get('section', 'scouts')
        low_stock_only = request.args.get('low_stock', 'false').lower() == 'true'
        
        try:
            section_enum = ShopSection(section)
        except ValueError:
            section_enum = ShopSection.SCOUTS
        
        query = db.session.query(Product, StockItem).join(
            StockItem, Product.id == StockItem.product_id
        ).filter(
            Product.is_active == True,
            StockItem.section == section_enum
        )
        
        if low_stock_only:
            query = query.filter(StockItem.quantity <= 5)
        
        results = query.order_by(StockItem.quantity.asc()).all()
        
        stock_list = []
        for product, stock_item in results:
            stock_list.append({
                'product_id': product.id,
                'sku': product.sku,
                'name': product.name,
                'category': product.category.name if product.category else None,
                'section': stock_item.section.value,
                'quantity': stock_item.quantity,
                'low_stock': stock_item.quantity <= 5
            })
        
        return jsonify({'stock': stock_list})
    except Exception as e:
        print(f"Stock API Error: {e}")
        return jsonify({'error': str(e), 'stock': []})

@app.route('/api/v1/stock/<int:product_id>', methods=['PUT'])
def api_update_stock(product_id):
    try:
        data = request.get_json()
        section = data.get('section', 'scouts')
        quantity = data.get('quantity')
        adjustment = data.get('adjustment')
        
        try:
            section_enum = ShopSection(section)
        except ValueError:
            section_enum = ShopSection.SCOUTS
        
        stock = StockItem.query.filter_by(
            product_id=product_id,
            section=section_enum
        ).first()
        
        if not stock:
            stock = StockItem(product_id=product_id, section=section_enum, quantity=0)
            db.session.add(stock)
        
        if adjustment is not None:
            stock.quantity += int(adjustment)
        elif quantity is not None:
            stock.quantity = int(quantity)
        
        if stock.quantity < 0:
            stock.quantity = 0
        
        db.session.commit()
        return jsonify({'success': True, 'quantity': stock.quantity})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/v1/stock/low', methods=['GET'])
def api_low_stock():
    try:
        results = db.session.query(Product, StockItem).join(
            StockItem, Product.id == StockItem.product_id
        ).filter(
            Product.is_active == True,
            StockItem.quantity <= 5
        ).order_by(StockItem.quantity.asc()).all()
        
        items = [{
            'product_id': p.id,
            'sku': p.sku,
            'name': p.name,
            'section': s.section.value,
            'quantity': s.quantity
        } for p, s in results]
        
        return jsonify({'items': items, 'count': len(items)})
    except Exception as e:
        return jsonify({'error': str(e), 'items': [], 'count': 0})

# ============================================================================
# API ROUTES - Users
# ============================================================================

@app.route('/api/v1/users', methods=['GET'])
def api_users():
    try:
        users = User.query.all()
        return jsonify({'users': [u.to_dict() for u in users]})
    except Exception as e:
        return jsonify({'error': str(e), 'users': []})

@app.route('/api/v1/users/<int:id>', methods=['GET'])
def api_user(id):
    try:
        user = User.query.get_or_404(id)
        return jsonify(user.to_dict())
    except Exception as e:
        return jsonify({'error': str(e)}), 404

@app.route('/api/v1/users', methods=['POST'])
def api_create_user():
    try:
        data = request.get_json()
        
        user = User(
            username=data['username'],
            first_name=data['first_name'],
            last_name=data['last_name'],
            email=data.get('email'),
            role=UserRole(data.get('role', 'CASHIER')),
            is_active=True
        )
        user.password_hash = generate_password_hash(data['password'])
        if data.get('pin'):
            user.pin_hash = generate_password_hash(str(data['pin']))
        
        db.session.add(user)
        db.session.commit()
        return jsonify({'success': True, 'user': user.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/v1/users/<int:id>', methods=['PUT'])
def api_update_user(id):
    try:
        user = User.query.get_or_404(id)
        data = request.get_json()
        
        if data.get('first_name'): user.first_name = data['first_name']
        if data.get('last_name'): user.last_name = data['last_name']
        if 'email' in data: user.email = data['email']
        if data.get('role'): user.role = UserRole(data['role'])
        if 'is_active' in data: user.is_active = bool(data['is_active'])
        
        if data.get('password'):
            user.password_hash = generate_password_hash(data['password'])
        if data.get('pin'):
            user.pin_hash = generate_password_hash(str(data['pin']))
        
        db.session.commit()
        return jsonify({'success': True, 'user': user.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/v1/users/<int:id>', methods=['DELETE'])
def api_delete_user(id):
    try:
        user = User.query.get_or_404(id)
        user.is_active = False
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

# ============================================================================
# API ROUTES - Transactions
# ============================================================================

@app.route('/api/v1/transactions', methods=['GET'])
def api_transactions():
    try:
        limit = request.args.get('limit', 100, type=int)
        status = request.args.get('status')
        
        query = Transaction.query
        
        if status:
            try:
                query = query.filter_by(status=TransactionStatus(status))
            except ValueError:
                pass
        
        transactions = query.order_by(Transaction.created_at.desc()).limit(limit).all()
        return jsonify({'transactions': [t.to_dict() for t in transactions]})
    except Exception as e:
        return jsonify({'error': str(e), 'transactions': []})

@app.route('/api/v1/transactions/<int:id>', methods=['GET'])
def api_transaction(id):
    try:
        transaction = Transaction.query.get_or_404(id)
        return jsonify(transaction.to_dict())
    except Exception as e:
        return jsonify({'error': str(e)}), 404

@app.route('/api/v1/pos/sale', methods=['POST'])
def api_pos_sale():
    if 'pos_user_id' not in session:
        return jsonify({'success': False, 'error': 'Not authenticated'}), 401
    
    try:
        data = request.get_json()
        items = data.get('items', [])
        payment_method = data.get('payment_method', 'cash')
        cash_amount = Decimal(str(data.get('cash_amount', 0)))
        card_amount = Decimal(str(data.get('card_amount', 0)))
        section = data.get('section', 'scouts')
        
        subtotal = Decimal('0')
        tax_total = Decimal('0')
        
        for item in items:
            product = Product.query.get(item['product_id'])
            if product:
                line_total = product.price * item['quantity']
                subtotal += line_total
                if product.tax_rate:
                    tax_total += line_total * (product.tax_rate / 100)
        
        total = subtotal
        change = max(Decimal('0'), cash_amount - total) if payment_method == 'cash' else Decimal('0')
        
        txn = Transaction(
            transaction_number=f"TXN-{datetime.now().strftime('%Y%m%d%H%M%S')}",
            user_id=session['pos_user_id'],
            section=ShopSection(section),
            subtotal=subtotal,
            tax_amount=tax_total,
            total_amount=total,
            payment_method=PaymentMethod(payment_method),
            cash_amount=cash_amount,
            card_amount=card_amount,
            change_given=change,
            status=TransactionStatus.COMPLETED
        )
        db.session.add(txn)
        db.session.flush()
        
        for item in items:
            product = Product.query.get(item['product_id'])
            if product:
                txn_item = TransactionItem(
                    transaction_id=txn.id,
                    product_id=product.id,
                    product_name=product.name,
                    product_sku=product.sku,
                    quantity=item['quantity'],
                    unit_price=product.price,
                    tax_rate=product.tax_rate or 0,
                    line_total=product.price * item['quantity']
                )
                db.session.add(txn_item)
                
                stock = StockItem.query.filter_by(
                    product_id=product.id,
                    section=ShopSection(section)
                ).first()
                if stock:
                    stock.quantity -= item['quantity']
                    if stock.quantity < 0:
                        stock.quantity = 0
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'transaction': txn.to_dict(),
            'change': float(change)
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/v1/transactions/<int:id>/void', methods=['POST'])
def api_void_transaction(id):
    try:
        transaction = Transaction.query.get_or_404(id)
        
        if transaction.status != TransactionStatus.COMPLETED:
            return jsonify({'success': False, 'error': 'Can only void completed transactions'}), 400
        
        for item in transaction.items:
            stock = StockItem.query.filter_by(
                product_id=item.product_id,
                section=transaction.section
            ).first()
            if stock:
                stock.quantity += item.quantity
        
        transaction.status = TransactionStatus.VOIDED
        db.session.commit()
        
        return jsonify({'success': True, 'transaction': transaction.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

# ============================================================================
# API ROUTES - Dashboard Stats
# ============================================================================

@app.route('/api/v1/dashboard/stats', methods=['GET'])
def api_dashboard_stats():
    try:
        today = datetime.now().date()
        
        today_transactions = Transaction.query.filter(
            db.func.date(Transaction.created_at) == today,
            Transaction.status == TransactionStatus.COMPLETED
        ).all()
        
        today_sales = sum(float(t.total_amount or 0) for t in today_transactions)
        today_count = len(today_transactions)
        total_products = Product.query.filter_by(is_active=True).count()
        low_stock = db.session.query(StockItem).filter(StockItem.quantity <= 5).count()
        
        return jsonify({
            'today_sales': today_sales,
            'today_transactions': today_count,
            'total_products': total_products,
            'low_stock_count': low_stock
        })
    except Exception as e:
        print(f"Dashboard stats error: {e}")
        return jsonify({
            'today_sales': 0,
            'today_transactions': 0,
            'total_products': 0,
            'low_stock_count': 0
        })

@app.route('/api/v1/dashboard/recent-transactions', methods=['GET'])
def api_recent_transactions():
    try:
        transactions = Transaction.query.filter_by(
            status=TransactionStatus.COMPLETED
        ).order_by(Transaction.created_at.desc()).limit(10).all()
        
        return jsonify({'transactions': [t.to_dict() for t in transactions]})
    except Exception as e:
        return jsonify({'transactions': []})

# ============================================================================
# API ROUTES - Settings
# ============================================================================

@app.route('/api/v1/settings', methods=['GET'])
def api_get_settings():
    try:
        settings = {}
        for s in ShopSettings.query.all():
            settings[s.key] = s.value
        return jsonify({'settings': settings})
    except Exception as e:
        return jsonify({'settings': {}})

@app.route('/api/v1/settings', methods=['POST'])
def api_save_settings():
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': 'No data provided'}), 400
        
        for key, value in data.items():
            setting = ShopSettings.query.filter_by(key=key).first()
            if setting:
                setting.value = str(value) if value is not None else ''
            else:
                setting = ShopSettings(key=key, value=str(value) if value is not None else '')
                db.session.add(setting)
        
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        print(f"Settings save error: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

# ============================================================================
# API ROUTES - Hardware
# ============================================================================

@app.route('/api/v1/hardware/drawer/open', methods=['POST'])
def api_open_drawer():
    return jsonify({
        'success': True,
        'message': 'Drawer open command sent',
        'note': 'USB drawers may require additional drivers'
    })

@app.route('/api/v1/hardware/info', methods=['GET'])
def api_hardware_info():
    return jsonify({
        'cash_drawers': {
            'supported': ['RJ11/RJ12 (via receipt printer)', 'USB HID drawers'],
            'usb_brands': ['APG Vasario USB', 'MMF Cash Drawer', 'Star Micronics SMD2', 'MUNBYN'],
            'notes': 'USB drawers use HID protocol and may need drivers'
        }
    })

# ============================================================================
# RUN
# ============================================================================

def ensure_columns():
    """
    Add the columns this version needs to a database made by an older one.

    Existing accounts are marked as needing a change, because a database that
    predates this code was seeded with the published starting passwords.
    """
    from sqlalchemy import inspect, text

    inspector = inspect(db.engine)

    if 'users' not in inspector.get_table_names():
        return

    existing = {c['name'] for c in inspector.get_columns('users')}

    additions = {
        'must_change_password': 'BOOLEAN NOT NULL DEFAULT TRUE',
        'must_change_pin':      'BOOLEAN NOT NULL DEFAULT TRUE',
        'is_break_glass':       'BOOLEAN NOT NULL DEFAULT FALSE',
    }

    with db.engine.begin() as conn:
        for name, spec in additions.items():
            if name not in existing:
                conn.execute(text(f'ALTER TABLE users ADD COLUMN {name} {spec}'))
                print(f'  added users.{name}')


def ensure_break_glass():
    """
    The account that exists so somebody can always get in.

    Its password comes from SCOUTPOS_BREAKGLASS_PASSWORD, set deliberately at
    deploy time and kept in a password manager - not here, and not in the
    database in any readable form. It is the one account never asked to change
    its password, because nobody chose it by accident.

    Unset means no such account is created. It is never given a default, which
    would defeat the entire point of the rest of this file.
    """
    password = os.environ.get('SCOUTPOS_BREAKGLASS_PASSWORD')
    username = os.environ.get('SCOUTPOS_BREAKGLASS_USERNAME', 'breakglass')

    user = User.query.filter_by(username=username).first()

    if not password:
        if user:
            print(f'NOTE: the {username} account exists but '
                  'SCOUTPOS_BREAKGLASS_PASSWORD is not set, so it was left alone.')
        return

    if len(password) < MIN_PASSWORD_LENGTH:
        print(f'WARNING: SCOUTPOS_BREAKGLASS_PASSWORD is shorter than '
              f'{MIN_PASSWORD_LENGTH} characters. Not creating the account.')
        return

    if not user:
        user = User(username=username, first_name='Break', last_name='Glass',
                    role=UserRole.ADMIN, is_active=True)
        db.session.add(user)
        print(f'  created the {username} account')

    # Re-applied on every start, so changing the variable changes the password.
    # That is how it gets rotated: set the new one and restart.
    user.password_hash = generate_password_hash(password)
    user.must_change_password = False
    user.is_break_glass = True
    user.is_active = True

    # No PIN. This account is for the admin side, not the till.
    user.pin_hash = None
    user.must_change_pin = False

    db.session.commit()


if __name__ == '__main__':
    print("=" * 50)
    print("Scout & Guide Shop POS")
    print("=" * 50)
    print("POS:   http://localhost:5000/pos")
    print("Admin: http://localhost:5000/admin")
    print("=" * 50)
    print("Users: admin, supervisor, cashier")
    print("Run set_passwords.py to set their passwords and PINs.")
    print("=" * 50)
    
    with app.app_context():
        ensure_columns()
        ensure_break_glass()

    app.run(debug=True, host='0.0.0.0', port=5000)
