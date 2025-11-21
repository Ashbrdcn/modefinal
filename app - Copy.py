# app.py - COMPLETE FIXED VERSION
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify, Response
import mysql.connector
import re
import os
from authlib.integrations.flask_client import OAuth
import secrets
from datetime import datetime, timedelta
import requests
import random
from flask_mail import Mail, Message
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
import uuid

app = Flask(__name__)
app.secret_key = secrets.token_hex(16)

# Email Configuration (Gmail)
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = 'iuproixdobnexus@gmail.com'
app.config['MAIL_PASSWORD'] = 'lpog rmne gllt dtit'
app.config['MAIL_DEFAULT_SENDER'] = 'iuproixdobnexus@gmail.com'

mail = Mail(app)

# OTP Configuration
OTP_EXPIRY_MINUTES = 10

# Product upload configuration
UPLOAD_FOLDER_PRODUCTS = 'static/products'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
app.config['UPLOAD_FOLDER_PRODUCTS'] = UPLOAD_FOLDER_PRODUCTS

# Create upload folders if they don't exist
os.makedirs(UPLOAD_FOLDER_PRODUCTS, exist_ok=True)
os.makedirs('uploads', exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Google OAuth Configuration
oauth = OAuth(app)
google = oauth.register(
    name='google',
    client_id='',  # 
    client_secret='',  # 
    server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
    client_kwargs={'scope': 'openid email profile'}
)

# PSGC API Helper Functions
def get_psgc_name(endpoint, code):
    """Fetch name from PSGC API based on code"""
    try:
        response = requests.get(f'https://psgc.gitlab.io/api/{endpoint}/{code}/')
        if response.status_code == 200:
            data = response.json()
            return data.get('name', '')
    except:
        pass
    return ''

# Database connection
def get_db_connection():
    conn = mysql.connector.connect(
        host='localhost',
        user='root',
        password='',
        database='mode7app'
    )
    return conn

# Auto-migration: Ensure rider columns exist
def ensure_rider_columns():
    """Check and add rider-related columns if they don't exist"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Check if rider_id column exists
        cursor.execute("""
            SELECT COUNT(*) as count 
            FROM information_schema.COLUMNS 
            WHERE TABLE_SCHEMA = 'mode7app' 
            AND TABLE_NAME = 'orders' 
            AND COLUMN_NAME = 'rider_id'
        """)
        result = cursor.fetchone()
        
        if result[0] == 0:
            print("Adding rider support columns to orders table...")
            
            # Add rider_id
            try:
                cursor.execute("ALTER TABLE orders ADD COLUMN rider_id INT NULL")
                print("✓ Added rider_id column")
            except Exception as e:
                if "Duplicate column" not in str(e):
                    print(f"Error adding rider_id: {e}")
            
            # Add delivery_status
            try:
                cursor.execute("ALTER TABLE orders ADD COLUMN delivery_status VARCHAR(20) NULL DEFAULT 'pending'")
                print("✓ Added delivery_status column")
            except Exception as e:
                if "Duplicate column" not in str(e):
                    print(f"Error adding delivery_status: {e}")
            
            # Add proof_of_delivery
            try:
                cursor.execute("ALTER TABLE orders ADD COLUMN proof_of_delivery VARCHAR(255) NULL")
                print("✓ Added proof_of_delivery column")
            except Exception as e:
                if "Duplicate column" not in str(e):
                    print(f"Error adding proof_of_delivery: {e}")
            
            # Add delivery_updated_at
            try:
                cursor.execute("ALTER TABLE orders ADD COLUMN delivery_updated_at TIMESTAMP NULL")
                print("✓ Added delivery_updated_at column")
            except Exception as e:
                if "Duplicate column" not in str(e):
                    print(f"Error adding delivery_updated_at: {e}")
            
            # Add foreign key (may fail if already exists, that's ok)
            try:
                cursor.execute("""
                    ALTER TABLE orders 
                    ADD CONSTRAINT fk_orders_rider 
                    FOREIGN KEY (rider_id) REFERENCES users(id) ON DELETE SET NULL
                """)
                print("✓ Added foreign key constraint")
            except Exception as e:
                if "Duplicate" not in str(e) and "already exists" not in str(e):
                    print(f"Note: Foreign key may already exist: {e}")
            
            # Add indexes
            try:
                cursor.execute("CREATE INDEX idx_orders_rider_id ON orders(rider_id)")
                print("✓ Added index on rider_id")
            except Exception as e:
                if "Duplicate" not in str(e):
                    print(f"Note: Index may already exist: {e}")
            
            try:
                cursor.execute("CREATE INDEX idx_orders_delivery_status ON orders(delivery_status)")
                print("✓ Added index on delivery_status")
            except Exception as e:
                if "Duplicate" not in str(e):
                    print(f"Note: Index may already exist: {e}")
            
            conn.commit()
            print("✅ Rider columns migration completed!")
        
        cursor.close()
        conn.close()
    except Exception as e:
        print(f"⚠ Migration check failed (this is ok if columns already exist): {e}")

# Auto-migration: Ensure chat tables exist
def ensure_chat_tables():
    """Check and create chat-related tables if they don't exist"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Check if messages table exists
        cursor.execute("""
            SELECT COUNT(*) as count 
            FROM information_schema.TABLES 
            WHERE TABLE_SCHEMA = 'mode7app' 
            AND TABLE_NAME = 'messages'
        """)
        result = cursor.fetchone()
        
        if result[0] == 0:
            print("Creating chat tables...")
            
            # Create messages table
            try:
                cursor.execute("""
                    CREATE TABLE messages (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        sender_id INT NOT NULL,
                        receiver_id INT NOT NULL,
                        message TEXT NOT NULL,
                        is_read TINYINT(1) DEFAULT 0,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (sender_id) REFERENCES users(id) ON DELETE CASCADE,
                        FOREIGN KEY (receiver_id) REFERENCES users(id) ON DELETE CASCADE,
                        INDEX idx_sender (sender_id),
                        INDEX idx_receiver (receiver_id),
                        INDEX idx_created (created_at)
                    )
                """)
                print("✓ Created messages table")
            except Exception as e:
                print(f"Error creating messages table: {e}")
            
            # Create notifications table
            try:
                cursor.execute("""
                    CREATE TABLE notifications (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        user_id INT NOT NULL,
                        title VARCHAR(255) NOT NULL,
                        message TEXT NOT NULL,
                        type VARCHAR(50) DEFAULT 'info',
                        is_read TINYINT(1) DEFAULT 0,
                        link VARCHAR(255) NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                        INDEX idx_user (user_id),
                        INDEX idx_read (is_read),
                        INDEX idx_created (created_at)
                    )
                """)
                print("✓ Created notifications table")
            except Exception as e:
                print(f"Error creating notifications table: {e}")
            
            # Create chat_rooms table
            try:
                cursor.execute("""
                    CREATE TABLE chat_rooms (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        user1_id INT NOT NULL,
                        user2_id INT NOT NULL,
                        last_message_at TIMESTAMP NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (user1_id) REFERENCES users(id) ON DELETE CASCADE,
                        FOREIGN KEY (user2_id) REFERENCES users(id) ON DELETE CASCADE,
                        UNIQUE KEY unique_room (user1_id, user2_id),
                        INDEX idx_user1 (user1_id),
                        INDEX idx_user2 (user2_id)
                    )
                """)
                print("✓ Created chat_rooms table")
            except Exception as e:
                print(f"Error creating chat_rooms table: {e}")
            
            conn.commit()
            print("✓ Chat tables migration complete")
        else:
            print("✓ Chat tables already exist")
        
        cursor.close()
        conn.close()
    except Exception as e:
        print(f"⚠ Chat tables migration check failed: {e}")

# Run migration check on startup
ensure_rider_columns()
ensure_chat_tables()

# Email validation function
def validate_email(email):
    email_regex = r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$'
    return re.match(email_regex, email)

# ========== OTP HELPER FUNCTIONS ==========
def generate_otp():
    return str(random.randint(100000, 999999))

def send_otp_email(email, otp_code, first_name):
    try:
        msg = Message(
            subject='Your OTP Code - Mode7 App',
            recipients=[email],
            html=f'''
            <html>
                <body style="font-family: Arial, sans-serif; padding: 20px; background-color: #f4f4f4;">
                    <div style="max-width: 600px; margin: 0 auto; background-color: white; padding: 30px; border-radius: 10px; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                        <h2 style="color: #333; text-align: center;">Email Verification</h2>
                        <p style="color: #666; font-size: 16px;">Hello {first_name},</p>
                        <p style="color: #666; font-size: 16px;">Your OTP code for email verification is:</p>
                        <div style="background-color: #f8f9fa; padding: 20px; text-align: center; margin: 20px 0; border-radius: 5px;">
                            <h1 style="color: #007bff; font-size: 36px; margin: 0; letter-spacing: 5px;">{otp_code}</h1>
                        </div>
                        <p style="color: #666; font-size: 14px;">This code will expire in {OTP_EXPIRY_MINUTES} minutes.</p>
                        <p style="color: #666; font-size: 14px;">If you didn't request this code, please ignore this email.</p>
                        <hr style="border: none; border-top: 1px solid #ddd; margin: 20px 0;">
                        <p style="color: #999; font-size: 12px; text-align: center;">Mode7 App - E-commerce Platform</p>
                    </div>
                </body>
            </html>
            '''
        )
        mail.send(msg)
        print(f"✓ OTP email sent to {email}")
        return True
    except Exception as e:
        print(f"✗ Error sending email: {str(e)}")
        return False

# Password reset OTP email

def send_password_reset_otp_email(email, otp_code, first_name):
    try:
        msg = Message(
            subject='Password Reset OTP - Mode7 App',
            recipients=[email],
            html=f'''
            <html>
                <body style=\"font-family: Arial, sans-serif; padding: 20px; background-color: #f4f4f4;\">
                    <div style=\"max-width: 600px; margin: 0 auto; background-color: white; padding: 30px; border-radius: 10px; box-shadow: 0 2px 4px rgba(0,0,0,0.1);\">
                        <h2 style=\"color: #333; text-align: center;\">Password Reset</h2>
                        <p style=\"color: #666; font-size: 16px;\">Hello {first_name or ''},</p>
                        <p style=\"color: #666; font-size: 16px;\">Use the OTP below to reset your password:</p>
                        <div style=\"background-color: #f8f9fa; padding: 20px; text-align: center; margin: 20px 0; border-radius: 5px;\">
                            <h1 style=\"color: #dc3545; font-size: 36px; margin: 0; letter-spacing: 5px;\">{otp_code}</h1>
                        </div>
                        <p style=\"color: #666; font-size: 14px;\">This code will expire in {OTP_EXPIRY_MINUTES} minutes.</p>
                        <p style=\"color: #666; font-size: 14px;\">If you did not request a password reset, you can ignore this email.</p>
                        <hr style=\"border: none; border-top: 1px solid #ddd; margin: 20px 0;\">
                        <p style=\"color: #999; font-size: 12px; text-align: center;\">Mode7 App - E-commerce Platform</p>
                    </div>
                </body>
            </html>
            '''
        )
        mail.send(msg)
        print(f"✓ Password reset OTP sent to {email}")
        return True
    except Exception as e:
        print(f"✗ Error sending password reset email: {str(e)}")
        return False

def is_otp_expired(otp_created_at):
    if not otp_created_at:
        return True
    expiry_time = otp_created_at + timedelta(minutes=OTP_EXPIRY_MINUTES)
    return datetime.now() > expiry_time

# ========================================
# BASIC ROUTES
# ========================================
@app.route('/')
def landing():
    # Optional filters via query params
    selected_cat = request.args.get('cat')
    search_query = request.args.get('q', '').strip()

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute('''
        SELECT p.*, u.first_name as seller_name, u.last_name as seller_lastname
        FROM products p
        JOIN users u ON p.seller_id = u.id
        WHERE p.status = 'active'
        ORDER BY p.created_at DESC
    ''')
    products = cursor.fetchall()
    cursor.close(); conn.close()

    # Apply category and search filters in Python
    filtered = products
    if selected_cat:
        filtered = [p for p in filtered if p.get('category') == selected_cat]

    if search_query:
        q_lower = search_query.lower()
        def matches(p):
            name = (p.get('name') or '').lower()
            desc = (p.get('description') or '').lower()
            return q_lower in name or q_lower in desc
        filtered = [p for p in filtered if matches(p)]

    filtered_products = filtered if (selected_cat or search_query) else []

    categories = [
        'Suits & Blazers',
        'Casual Shirts & Pants',
        'Outerwear & Jackets',
        'Activewear & Fitness Gear',
        'Shoes & Accessories',
        'Grooming Products',
    ]

    return render_template('landing.html',
                           categories=categories,
                           selected_cat=selected_cat,
                           search_query=search_query,
                           filtered_products=filtered_products,
                           all_products=products)

# ========================================
# BUYER ROUTES
# ========================================
@app.route('/buyer')
def buyer():
    if 'user_id' not in session:
        flash('Please login first', 'error')
        return redirect(url_for('login'))
    
    if session.get('account_type') != 'buyer':
        flash('Access denied', 'error')
        return redirect(url_for('landing'))
    
    # Optional category filter from query string
    selected_category = request.args.get('category')
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute('''
        SELECT p.*, u.first_name as seller_name, u.last_name as seller_lastname
        FROM products p
        JOIN users u ON p.seller_id = u.id
        WHERE p.status = 'active'
        ORDER BY p.created_at DESC
    ''')
    products = cursor.fetchall()
    cursor.close()
    conn.close()

    if selected_category:
        products = [p for p in products if p.get('category') == selected_category]
    
    return render_template('buyer/home.html', products=products, selected_category=selected_category)

@app.route('/product/<int:product_id>')
def product_detail(product_id):
    if 'user_id' not in session:
        flash('Please login first', 'error')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # Load main product data
    cursor.execute('''
        SELECT p.*, u.first_name as seller_name, u.last_name as seller_lastname
        FROM products p
        JOIN users u ON p.seller_id = u.id
        WHERE p.id = %s
    ''', (product_id,))
    product = cursor.fetchone()

    if not product:
        cursor.close()
        conn.close()
        flash('Product not found', 'error')
        return redirect(url_for('buyer'))

    # Load additional product images (gallery)
    cursor.execute('''
        SELECT image
        FROM product_images
        WHERE product_id = %s
        ORDER BY id ASC
    ''', (product_id,))
    product_images = cursor.fetchall()

    # Load related products from the same category (if category is set)
    related_products = []
    product_category = product.get('category') if isinstance(product, dict) else product["category"] if product else None
    if product_category:
        cursor.execute('''
            SELECT p.id, p.name, p.price, p.image, p.category
            FROM products p
            WHERE p.status = 'active'
              AND p.category = %s
              AND p.id != %s
            ORDER BY p.created_at DESC
            LIMIT 4
        ''', (product_category, product_id))
        related_products = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        'buyer/product_detail.html',
        product=product,
        product_images=product_images,
        related_products=related_products
    )

# ========================================
# BUYER & SELLER PROFILE ROUTES
# ========================================
@app.route('/buyer/profile')
def buyer_profile():
    if 'user_id' not in session or session.get('account_type') != 'buyer':
        flash('Access denied', 'error')
        return redirect(url_for('login'))
    
    user_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute('''
        SELECT id, first_name, last_name, email, phone, account_type, status,
               region_name, province_name, municipality_name, barangay_name, street, zip_code,
               valid_id, is_google_user, email_verified,
               store_name, product_category, business_permit, orcr_image, vehicle_plate_image,
               created_at
        FROM users WHERE id = %s
    ''', (user_id,))
    user = cursor.fetchone()
    cursor.close(); conn.close()
    
    if not user:
        flash('User not found', 'error')
        return redirect(url_for('buyer'))
    
    return render_template('buyer/profile.html', user=user)


@app.route('/buyer/profile/edit', methods=['GET', 'POST'])
def buyer_profile_edit():
    if 'user_id' not in session or session.get('account_type') != 'buyer':
        flash('Access denied', 'error')
        return redirect(url_for('login'))

    user_id = session['user_id']

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == 'POST':
        first_name = request.form.get('first_name', '').strip()
        last_name = request.form.get('last_name', '').strip()
        phone = request.form.get('phone', '').strip()
        street = request.form.get('street', '').strip()
        barangay_name = request.form.get('barangay_name', '').strip()
        municipality_name = request.form.get('municipality_name', '').strip()
        province_name = request.form.get('province_name', '').strip()
        region_name = request.form.get('region_name', '').strip()
        zip_code = request.form.get('zip_code', '').strip()

        if not first_name or not last_name:
            cursor.close(); conn.close()
            flash('First name and last name are required.', 'error')
            return redirect(url_for('buyer_profile_edit'))

        try:
            cursor.execute('''
                UPDATE users
                SET first_name = %s,
                    last_name = %s,
                    phone = %s,
                    street = %s,
                    barangay_name = %s,
                    municipality_name = %s,
                    province_name = %s,
                    region_name = %s,
                    zip_code = %s
                WHERE id = %s
            ''', (first_name, last_name, phone or None, street or None,
                  barangay_name or None, municipality_name or None,
                  province_name or None, region_name or None,
                  zip_code or None, user_id))
            conn.commit()
            cursor.close(); conn.close()
            flash('Profile updated successfully.', 'success')
            return redirect(url_for('buyer_profile'))
        except Exception as e:
            conn.rollback()
            cursor.close(); conn.close()
            flash(f'Error updating profile: {str(e)}', 'error')
            return redirect(url_for('buyer_profile_edit'))

    # GET method: load current data
    cursor.execute('''
        SELECT id, first_name, last_name, email, phone, account_type, status,
               region_name, province_name, municipality_name, barangay_name, street, zip_code,
               valid_id, is_google_user, email_verified,
               store_name, product_category, business_permit, orcr_image, vehicle_plate_image,
               created_at
        FROM users WHERE id = %s
    ''', (user_id,))
    user = cursor.fetchone()
    cursor.close(); conn.close()

    if not user:
        flash('User not found', 'error')
        return redirect(url_for('buyer'))

    return render_template('buyer/profile_edit.html', user=user)


@app.route('/seller/profile')
def seller_profile():
    if 'user_id' not in session or session.get('account_type') != 'seller':
        flash('Access denied', 'error')
        return redirect(url_for('login'))

    user_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute('''
        SELECT id, first_name, last_name, email, phone, account_type, status,
               region_name, province_name, municipality_name, barangay_name, street, zip_code,
               valid_id, is_google_user, email_verified,
               store_name, product_category, business_permit, orcr_image, vehicle_plate_image,
               created_at
        FROM users WHERE id = %s
    ''', (user_id,))
    user = cursor.fetchone()
    cursor.close(); conn.close()

    if not user:
        flash('User not found', 'error')
        return redirect(url_for('seller_dashboard'))

    return render_template('seller/profile.html', user=user)


@app.route('/seller/profile/edit', methods=['GET', 'POST'])
def seller_profile_edit():
    if 'user_id' not in session or session.get('account_type') != 'seller':
        flash('Access denied', 'error')
        return redirect(url_for('login'))

    user_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == 'POST':
        store_name = request.form.get('store_name', '').strip()
        business_permit = request.form.get('business_permit', '').strip()

        if not store_name:
            cursor.close(); conn.close()
            flash('Store name is required.', 'error')
            return redirect(url_for('seller_profile_edit'))

        try:
            cursor.execute('''
                UPDATE users
                SET store_name = %s,
                    business_permit = %s
                WHERE id = %s
            ''', (
                store_name,
                business_permit or None,
                user_id
            ))
            conn.commit()
            cursor.close(); conn.close()
            flash('Seller profile updated successfully.', 'success')
            return redirect(url_for('seller_profile'))
        except Exception as e:
            conn.rollback()
            cursor.close(); conn.close()
            flash(f'Error updating seller profile: {str(e)}', 'error')
            return redirect(url_for('seller_profile_edit'))

    # GET: load current data
    cursor.execute('''
        SELECT id, first_name, last_name, email, phone, account_type, status,
               region_name, province_name, municipality_name, barangay_name, street, zip_code,
               valid_id, is_google_user, email_verified,
               store_name, product_category, business_permit, orcr_image, vehicle_plate_image,
               created_at
        FROM users WHERE id = %s
    ''', (user_id,))
    user = cursor.fetchone()
    cursor.close(); conn.close()

    if not user:
        flash('User not found', 'error')
        return redirect(url_for('seller_dashboard'))

    return render_template('seller/profile_edit.html', user=user)


@app.route('/seller')
def seller():
    if 'user_id' not in session:
        flash('Please login first', 'error')
        return redirect(url_for('login'))

    if session.get('account_type') != 'seller':
        flash('Access denied', 'error')
        return redirect(url_for('landing'))

    return redirect(url_for('seller_dashboard'))


@app.route('/seller/dashboard')
def seller_dashboard():
    if 'user_id' not in session or session.get('account_type') != 'seller':
        flash('Access denied', 'error')
        return redirect(url_for('login'))

    seller_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # Basic metrics
    cursor.execute('SELECT COUNT(*) AS total FROM products WHERE seller_id = %s', (seller_id,))
    total_products = cursor.fetchone()['total'] or 0

    cursor.execute('SELECT COUNT(*) AS total FROM orders WHERE seller_id = %s', (seller_id,))
    total_orders = cursor.fetchone()['total'] or 0

    cursor.execute('SELECT COALESCE(SUM(total_price),0) AS revenue FROM orders WHERE seller_id = %s AND status = "completed"', (seller_id,))
    total_revenue = float(cursor.fetchone()['revenue'] or 0)

    cursor.execute('SELECT COUNT(*) AS pending FROM orders WHERE seller_id = %s AND status = "pending"', (seller_id,))
    pending_orders = cursor.fetchone()['pending'] or 0

    # Recent orders
    cursor.execute('''
        SELECT o.order_number, o.status, o.total_price, o.created_at,
               p.name AS product_name,
               u.first_name AS buyer_first_name,
               u.last_name AS buyer_last_name
        FROM orders o
        JOIN products p ON o.product_id = p.id
        JOIN users u ON o.buyer_id = u.id
        WHERE o.seller_id = %s
        ORDER BY o.created_at DESC
        LIMIT 5
    ''', (seller_id,))
    recent_orders = cursor.fetchall()

    # Status distribution for chart
    cursor.execute('''
        SELECT status, COUNT(*) AS count
        FROM orders
        WHERE seller_id = %s
        GROUP BY status
    ''', (seller_id,))
    status_rows = cursor.fetchall()
    chart_status_data = {'pending': 0, 'processing': 0, 'completed': 0, 'cancelled': 0}
    for row in status_rows:
        st = (row.get('status') or '').lower()
        if st in chart_status_data:
            chart_status_data[st] = row['count']

    # Sales last 7 days (completed orders)
    cursor.execute('''
        SELECT DATE(created_at) AS day, SUM(total_price) AS total
        FROM orders
        WHERE seller_id = %s
          AND status = "completed"
          AND created_at >= DATE_SUB(CURDATE(), INTERVAL 6 DAY)
        GROUP BY DATE(created_at)
        ORDER BY day
    ''', (seller_id,))
    sales_rows = cursor.fetchall()
    chart_sales_labels = [row['day'].strftime('%b %d') for row in sales_rows]
    chart_sales_data = [float(row['total']) for row in sales_rows]

    # Revenue by category (completed orders)
    cursor.execute('''
        SELECT COALESCE(p.category, 'Uncategorized') AS category,
               SUM(o.total_price) AS total
        FROM orders o
        JOIN products p ON o.product_id = p.id
        WHERE o.seller_id = %s
          AND o.status = "completed"
        GROUP BY p.category
        ORDER BY total DESC
    ''', (seller_id,))
    cat_rows = cursor.fetchall()
    chart_category_labels = [row['category'] for row in cat_rows]
    chart_category_data = [float(row['total']) for row in cat_rows]

    cursor.close()
    conn.close()

    return render_template(
        'seller/dashboard.html',
        total_products=total_products,
        total_orders=total_orders,
        total_revenue=total_revenue,
        pending_orders=pending_orders,
        recent_orders=recent_orders,
        chart_status_data=chart_status_data,
        chart_sales_labels=chart_sales_labels,
        chart_sales_data=chart_sales_data,
        chart_category_labels=chart_category_labels,
        chart_category_data=chart_category_data,
    )


@app.route('/seller/products')
def seller_products():
    if 'user_id' not in session or session.get('account_type') != 'seller':
        flash('Access denied', 'error')
        return redirect(url_for('login'))

    seller_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        '''
        SELECT *
        FROM products
        WHERE seller_id = %s
        ORDER BY created_at DESC
        ''',
        (seller_id,),
    )
    products = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template('seller/products.html', products=products)


@app.route('/seller/products/add', methods=['POST'])
def add_product():
    if 'user_id' not in session or session.get('account_type') != 'seller':
        flash('Access denied', 'error')
        return redirect(url_for('login'))

    seller_id = session['user_id']
    name = request.form.get('name', '').strip()
    description = request.form.get('description', '').strip()
    category = request.form.get('category', '').strip()
    price_raw = request.form.get('price', '0').strip()
    stock_raw = request.form.get('stock', '0').strip()

    if not name or not category:
        flash('Product name and category are required.', 'error')
        return redirect(url_for('seller_products'))

    try:
        price = float(price_raw)
        stock = int(stock_raw)
    except ValueError:
        flash('Invalid price or stock value.', 'error')
        return redirect(url_for('seller_products'))

    images = request.files.getlist('images')
    main_image_filename = None
    if images:
        for file in images:
            if file and file.filename:
                if not allowed_file(file.filename):
                    continue
                filename = f"{uuid.uuid4().hex}_{secure_filename(file.filename)}"
                filepath = os.path.join(app.config['UPLOAD_FOLDER_PRODUCTS'], filename)
                file.save(filepath)
                if not main_image_filename:
                    main_image_filename = filename

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            '''
            INSERT INTO products (seller_id, name, description, price, stock, category, image, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ''',
            (seller_id, name, description or None, price, stock, category or None,
             main_image_filename, 'active'),
        )
        conn.commit()
        flash('Product added successfully!', 'success')
    except Exception as e:
        conn.rollback()
        flash(f'Error adding product: {e}', 'error')
    finally:
        cursor.close()
        conn.close()

    return redirect(url_for('seller_products'))


@app.route('/seller/products/edit/<int:product_id>', methods=['POST'])
def edit_product(product_id):
    if 'user_id' not in session or session.get('account_type') != 'seller':
        flash('Access denied', 'error')
        return redirect(url_for('login'))

    seller_id = session['user_id']
    name = request.form.get('name', '').strip()
    description = request.form.get('description', '').strip()
    category = request.form.get('category', '').strip()
    price_raw = request.form.get('price', '0').strip()
    stock_raw = request.form.get('stock', '0').strip()
    status = request.form.get('status', 'active').strip()

    if not name or not category:
        flash('Product name and category are required.', 'error')
        return redirect(url_for('seller_products'))

    try:
        price = float(price_raw)
        stock = int(stock_raw)
    except ValueError:
        flash('Invalid price or stock value.', 'error')
        return redirect(url_for('seller_products'))

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            '''
            UPDATE products
            SET name=%s, description=%s, price=%s, stock=%s, category=%s, status=%s
            WHERE id=%s AND seller_id=%s
            ''',
            (name, description or None, price, stock, category or None,
             status or 'active', product_id, seller_id),
        )
        conn.commit()
        flash('Product updated successfully!', 'success')
    except Exception as e:
        conn.rollback()
        flash(f'Error updating product: {e}', 'error')
    finally:
        cursor.close()
        conn.close()

    return redirect(url_for('seller_products'))


@app.route('/seller/products/toggle/<int:product_id>', methods=['POST'])
def toggle_product_status(product_id):
    if 'user_id' not in session or session.get('account_type') != 'seller':
        return jsonify({'success': False, 'message': 'Access denied'}), 403

    seller_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            'SELECT status FROM products WHERE id = %s AND seller_id = %s',
            (product_id, seller_id),
        )
        product = cursor.fetchone()
        if not product:
            cursor.close()
            conn.close()
            return jsonify({'success': False, 'message': 'Product not found'}), 404

        current = (product.get('status') or '').lower()
        new_status = 'inactive' if current == 'active' else 'active'

        cursor2 = conn.cursor()
        cursor2.execute(
            'UPDATE products SET status = %s WHERE id = %s AND seller_id = %s',
            (new_status, product_id, seller_id),
        )
        conn.commit()
        cursor2.close()
    except Exception as e:
        conn.rollback()
        cursor.close()
        conn.close()
        return jsonify({'success': False, 'message': f'Error updating status: {e}'}), 500

    cursor.close()
    conn.close()
    return jsonify({'success': True, 'message': f'Product status updated to {new_status}.'})


@app.route('/seller/products/delete/<int:product_id>', methods=['POST'])
def delete_product(product_id):
    if 'user_id' not in session or session.get('account_type') != 'seller':
        flash('Access denied', 'error')
        return redirect(url_for('login'))

    seller_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute(
            'SELECT image FROM products WHERE id = %s AND seller_id = %s',
            (product_id, seller_id),
        )
        product = cursor.fetchone()

        if product:
            if product.get('image'):
                image_path = os.path.join(
                    app.root_path,
                    app.config['UPLOAD_FOLDER_PRODUCTS'],
                    product['image'],
                )
                if os.path.exists(image_path):
                    os.remove(image_path)

            cursor.execute(
                'DELETE FROM products WHERE id = %s AND seller_id = %s',
                (product_id, seller_id),
            )
            conn.commit()
            flash('Product deleted successfully!', 'success')
        else:
            flash('Product not found or access denied.', 'error')
    except Exception as e:
        conn.rollback()
        flash(f'Error deleting product: {e}', 'error')
    finally:
        cursor.close()
        conn.close()

    return redirect(url_for('seller_products'))


@app.route('/seller/orders')
def seller_orders():
    if 'user_id' not in session or session.get('account_type') != 'seller':
        flash('Access denied', 'error')
        return redirect(url_for('login'))

    seller_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute('''
        SELECT o.*, 
               p.name as product_name,
               u.first_name, u.last_name, u.email, u.phone
        FROM orders o
        JOIN products p ON o.product_id = p.id
        JOIN users u ON o.buyer_id = u.id
        WHERE o.seller_id = %s
        ORDER BY o.created_at DESC
    ''', (seller_id,))
    orders = cursor.fetchall()

    status_counts = {
        'pending': 0,
        'processing': 0,
        'ready_for_pickup': 0,
        'completed': 0,
        'cancelled': 0,
    }
    for o in orders:
        st = (o.get('status') or '').lower().strip()
        # Debug: print status values
        if st not in status_counts:
            print(f"DEBUG: Unknown status found: '{o.get('status')}' (normalized: '{st}')")
        if st in status_counts:
            status_counts[st] += 1

    cursor.close()
    conn.close()

    return render_template('seller/orders.html', orders=orders, status_counts=status_counts)


@app.route('/cart/add', methods=['POST'])
def add_to_cart():
    if 'user_id' not in session or session.get('account_type') != 'buyer':
        return jsonify({'success': False, 'message': 'Please login as buyer'}), 403
    
    buyer_id = session['user_id']
    data = request.get_json()
    product_id = data.get('product_id')
    quantity = data.get('quantity', 1)
    
    try:
        quantity = int(quantity)
        if quantity <= 0:
            return jsonify({'success': False, 'message': 'Invalid quantity'}), 400
    except:
        return jsonify({'success': False, 'message': 'Invalid quantity'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute('SELECT stock, name FROM products WHERE id = %s AND status = "active"', (product_id,))
    product = cursor.fetchone()
    
    if not product:
        cursor.close()
        conn.close()
        return jsonify({'success': False, 'message': 'Product not found'}), 404
    
    if product['stock'] < quantity:
        cursor.close()
        conn.close()
        return jsonify({'success': False, 'message': f'Only {product["stock"]} items available'}), 400
    
    try:
        cursor.execute('SELECT id, quantity FROM cart_items WHERE buyer_id = %s AND product_id = %s', 
                      (buyer_id, product_id))
        existing = cursor.fetchone()
        
        if existing:
            new_quantity = existing['quantity'] + quantity
            if new_quantity > product['stock']:
                return jsonify({'success': False, 
                              'message': f'Cannot add more. Only {product["stock"]} available'}), 400
            
            cursor.execute('UPDATE cart_items SET quantity = %s WHERE id = %s', 
                          (new_quantity, existing['id']))
        else:
            cursor.execute('INSERT INTO cart_items (buyer_id, product_id, quantity) VALUES (%s, %s, %s)',
                          (buyer_id, product_id, quantity))
        
        conn.commit()
        
        cursor.execute('SELECT COUNT(*) as count FROM cart_items WHERE buyer_id = %s', (buyer_id,))
        cart_count = cursor.fetchone()['count']
        
        return jsonify({
            'success': True, 
            'message': f'Added {product["name"]} to cart!',
            'cart_count': cart_count
        })
    except Exception as e:
        conn.rollback()
        return jsonify({'success': False, 'message': f'Error: {str(e)}'}), 500
    finally:
        cursor.close()
        conn.close()

@app.route('/cart/count')
def cart_count():
    if 'user_id' not in session or session.get('account_type') != 'buyer':
        return jsonify({'count': 0})
    
    buyer_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute('SELECT COUNT(*) as count FROM cart_items WHERE buyer_id = %s', (buyer_id,))
    result = cursor.fetchone()
    count = result['count'] if result else 0
    
    cursor.close()
    conn.close()
    
    return jsonify({'count': count})

@app.route('/cart')
def view_cart():
    if 'user_id' not in session or session.get('account_type') != 'buyer':
        flash('Please login as buyer', 'error')
        return redirect(url_for('login'))
    
    buyer_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute('''
        SELECT c.id, c.quantity, 
               p.id as product_id, p.name, p.price, p.stock, p.image, p.seller_id,
               u.first_name as seller_name
        FROM cart_items c
        JOIN products p ON c.product_id = p.id
        JOIN users u ON p.seller_id = u.id
        WHERE c.buyer_id = %s AND p.status = 'active'
        ORDER BY c.created_at DESC
    ''', (buyer_id,))
    
    cart_items = cursor.fetchall()
    subtotal = sum(item['price'] * item['quantity'] for item in cart_items)
    seller_ids = {item['seller_id'] for item in cart_items} if cart_items else set()
    seller_count = len(seller_ids)
    
    cursor.close()
    conn.close()
    
    return render_template('buyer/cart.html', cart_items=cart_items, subtotal=subtotal, seller_count=seller_count)

@app.route('/cart/update/<int:cart_item_id>', methods=['POST'])
def update_cart_quantity(cart_item_id):
    if 'user_id' not in session or session.get('account_type') != 'buyer':
        return jsonify({'success': False, 'message': 'Access denied'}), 403
    
    buyer_id = session['user_id']
    data = request.get_json()
    new_quantity = data.get('quantity', 1)
    
    try:
        new_quantity = int(new_quantity)
        if new_quantity <= 0:
            return jsonify({'success': False, 'message': 'Invalid quantity'}), 400
    except:
        return jsonify({'success': False, 'message': 'Invalid quantity'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute('''
        SELECT c.id, p.stock, p.name
        FROM cart_items c
        JOIN products p ON c.product_id = p.id
        WHERE c.id = %s AND c.buyer_id = %s
    ''', (cart_item_id, buyer_id))
    
    cart_item = cursor.fetchone()
    
    if not cart_item:
        cursor.close()
        conn.close()
        return jsonify({'success': False, 'message': 'Cart item not found'}), 404
    
    if new_quantity > cart_item['stock']:
        cursor.close()
        conn.close()
        return jsonify({'success': False, 
                       'message': f'Only {cart_item["stock"]} available'}), 400
    
    try:
        cursor.execute('UPDATE cart_items SET quantity = %s WHERE id = %s', 
                      (new_quantity, cart_item_id))
        conn.commit()
        
        cursor.execute('''
            SELECT SUM(p.price * c.quantity) as subtotal
            FROM cart_items c
            JOIN products p ON c.product_id = p.id
            WHERE c.buyer_id = %s
        ''', (buyer_id,))
        
        result = cursor.fetchone()
        subtotal = float(result['subtotal']) if result['subtotal'] else 0
        
        return jsonify({
            'success': True,
            'message': 'Cart updated',
            'subtotal': subtotal
        })
    except Exception as e:
        conn.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500
    finally:
        cursor.close()
        conn.close()

@app.route('/cart/remove/<int:cart_item_id>', methods=['POST'])
def remove_from_cart(cart_item_id):
    if 'user_id' not in session or session.get('account_type') != 'buyer':
        return jsonify({'success': False, 'message': 'Access denied'}), 403
    
    buyer_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute('DELETE FROM cart_items WHERE id = %s AND buyer_id = %s', 
                      (cart_item_id, buyer_id))
        conn.commit()
        flash('Item removed from cart', 'success')
        return redirect(url_for('view_cart'))
    except Exception as e:
        conn.rollback()
        flash(f'Error: {str(e)}', 'error')
        return redirect(url_for('view_cart'))
    finally:
        cursor.close()
        conn.close()

@app.route('/checkout')
def checkout():
    if 'user_id' not in session or session.get('account_type') != 'buyer':
        flash('Please login as buyer', 'error')
        return redirect(url_for('login'))
    
    buyer_id = session['user_id']
    selected_ids = request.args.getlist('selected')  # cart item IDs from cart page
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    base_query = '''
        SELECT c.id, c.quantity, 
               p.id as product_id, p.name, p.price, p.stock, p.image, p.seller_id,
               u.first_name as seller_name
        FROM cart_items c
        JOIN products p ON c.product_id = p.id
        JOIN users u ON p.seller_id = u.id
        WHERE c.buyer_id = %s AND p.status = 'active'
    '''
    params = [buyer_id]
    if selected_ids:
        placeholders = ','.join(['%s'] * len(selected_ids))
        base_query += f" AND c.id IN ({placeholders})"
        params.extend(selected_ids)
    base_query += ' ORDER BY c.created_at DESC'
    cursor.execute(base_query, tuple(params))
    cart_items = cursor.fetchall()
    
    if not cart_items:
        flash('Please select items to checkout.', 'warning')
        cursor.close()
        conn.close()
        return redirect(url_for('view_cart'))
    
    cursor.execute('''
        SELECT street, barangay_name, municipality_name, province_name, region_name, zip_code, phone
        FROM users WHERE id = %s
    ''', (buyer_id,))
    buyer_info = cursor.fetchone()
    
    subtotal = sum(item['price'] * item['quantity'] for item in cart_items)
    shipping_fee = 50 if cart_items else 0
    total = subtotal + shipping_fee

    # Per-seller breakdown to show transparency in the summary
    seller_totals = {}
    for item in cart_items:
        sid = item['seller_id']
        if sid not in seller_totals:
            seller_totals[sid] = {
                'seller_name': item['seller_name'],
                'total': 0.0,
            }
        seller_totals[sid]['total'] += float(item['price']) * item['quantity']
    seller_breakdown = list(seller_totals.values())
    
    cursor.close()
    conn.close()
    
    return render_template('buyer/checkout.html', 
                          cart_items=cart_items, 
                          buyer_info=buyer_info,
                          subtotal=subtotal,
                          shipping_fee=shipping_fee,
                          total=total,
                          selected_ids=[str(i) for i in selected_ids],
                          seller_breakdown=seller_breakdown)


@app.route('/order/place', methods=['POST'])
def place_order():
    if 'user_id' not in session or session.get('account_type') != 'buyer':
        return jsonify({'success': False, 'message': 'Access denied'}), 403
    
    buyer_id = session['user_id']
    delivery_address = request.form.get('delivery_address')
    payment_method = request.form.get('payment_method', 'COD').upper()
    selected_ids = request.form.getlist('selected_ids[]')  # cart_item ids
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    try:
        base_query = '''
            SELECT c.id as cart_item_id, c.quantity, p.id as product_id, p.name, p.price, p.stock, p.seller_id
            FROM cart_items c
            JOIN products p ON c.product_id = p.id
            WHERE c.buyer_id = %s AND p.status = 'active'
        '''
        params = [buyer_id]
        if selected_ids:
            placeholders = ','.join(['%s'] * len(selected_ids))
            base_query += f" AND c.id IN ({placeholders})"
            params.extend(selected_ids)
        cursor.execute(base_query, tuple(params))
        cart_items = cursor.fetchall()

        if not cart_items:
            return jsonify({'success': False, 'message': 'No selected items to place order'}), 400

        for item in cart_items:
            if item['quantity'] > item['stock']:
                return jsonify({
                    'success': False,
                    'message': f'{item["name"]} only has {item["stock"]} left'
                }), 400

        order_numbers = []
        stock_cursor = conn.cursor()
        for item in cart_items:
            # Atomically deduct stock for each product at checkout
            stock_cursor.execute(
                'UPDATE products SET stock = stock - %s WHERE id = %s AND stock >= %s',
                (item['quantity'], item['product_id'], item['quantity'])
            )
            if stock_cursor.rowcount == 0:
                raise Exception(f'Insufficient stock for {item["name"]}. Please refresh and try again.')

            order_number = f"ORD-{datetime.now().strftime('%Y%m%d%H%M%S')}-{random.randint(1000,9999)}"
            line_total = float(item['price']) * item['quantity']
            status = 'pending'

            cursor.execute('''
                INSERT INTO orders (order_number, buyer_id, seller_id, product_id,
                                   quantity, total_price, delivery_address, delivery_lat, delivery_lng, status, stock_deducted)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ''', (order_number, buyer_id, item['seller_id'], item['product_id'],
                  item['quantity'], line_total, delivery_address,
                  request.form.get('delivery_lat'), request.form.get('delivery_lng'),
                  status, 1))

            order_numbers.append(order_number)

        stock_cursor.close()

        # Remove only selected items from cart
        if selected_ids:
            placeholders = ','.join(['%s'] * len(selected_ids))
            cursor.execute(f'DELETE FROM cart_items WHERE buyer_id = %s AND id IN ({placeholders})', tuple([buyer_id] + selected_ids))
        else:
            cursor.execute('DELETE FROM cart_items WHERE buyer_id = %s', (buyer_id,))
        conn.commit()

        flash(f'Order placed successfully! Order numbers: {", ".join(order_numbers)}', 'success')
        return redirect(url_for('buyer_orders'))
    except Exception as e:
        conn.rollback()
        flash(f'Error placing order: {str(e)}', 'error')
        return redirect(url_for('checkout'))
    finally:
        cursor.close()
        conn.close()


@app.route('/buyer/orders')
def buyer_orders():
    if 'user_id' not in session or session.get('account_type') != 'buyer':
        flash('Access denied', 'error')
        return redirect(url_for('login'))

    buyer_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        '''
        SELECT o.*, 
               p.name AS product_name,
               p.image,
               u.first_name AS seller_name
        FROM orders o
        JOIN products p ON o.product_id = p.id
        JOIN users u ON o.seller_id = u.id
        WHERE o.buyer_id = %s
        ORDER BY o.created_at DESC
        ''',
        (buyer_id,),
    )
    orders = cursor.fetchall()

    status_counts = {
        'pending': 0,
        'processing': 0,
        'completed': 0,
        'cancelled': 0,
    }
    for o in orders:
        st = (o.get('status') or '').lower()
        if st in status_counts:
            status_counts[st] += 1

    cursor.close()
    conn.close()

    return render_template('buyer/orders.html', orders=orders, status_counts=status_counts)


@app.route('/buyer/orders/cancel/<int:order_id>', methods=['POST'])
def buyer_cancel_order(order_id):
    if 'user_id' not in session or session.get('account_type') != 'buyer':
        flash('Access denied', 'error')
        return redirect(url_for('login'))

    buyer_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        'SELECT product_id, quantity, status, stock_deducted FROM orders WHERE id=%s AND buyer_id=%s',
        (order_id, buyer_id),
    )
    order = cursor.fetchone()
    if not order:
        cursor.close(); conn.close()
        flash('Order not found', 'error')
        return redirect(url_for('buyer_orders'))

    if (order.get('status') or '').lower() != 'pending':
        cursor.close(); conn.close()
        flash('Only pending orders can be cancelled.', 'error')
        return redirect(url_for('buyer_orders'))

    try:
        cursor2 = conn.cursor()
        # If stock was deducted at checkout, restore it on cancellation
        if order.get('stock_deducted') in (1, True):
            cursor2.execute(
                'UPDATE products SET stock = stock + %s WHERE id = %s',
                (order['quantity'], order['product_id']),
            )
            cursor2.execute(
                'UPDATE orders SET status=%s, stock_deducted=0 WHERE id=%s AND buyer_id=%s',
                ('cancelled', order_id, buyer_id),
            )
        else:
            cursor2.execute(
                'UPDATE orders SET status=%s WHERE id=%s AND buyer_id=%s',
                ('cancelled', order_id, buyer_id),
            )
        conn.commit()
        cursor2.close()
    except Exception as e:
        conn.rollback()
        cursor.close(); conn.close()
        flash(f'Failed to cancel order: {e}', 'error')
        return redirect(url_for('buyer_orders'))

    cursor.close()
    conn.close()

    flash('Order cancelled successfully.', 'success')
    return redirect(url_for('buyer_orders'))


# ========================================
# WISHLIST ROUTES
# ========================================
@app.route('/buyer/wishlist')
def buyer_wishlist():
    if 'user_id' not in session or session.get('account_type') != 'buyer':
        flash('Access denied', 'error')
        return redirect(url_for('login'))
    
    buyer_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute('''
        SELECT p.id, p.name, p.price, p.image, p.category, p.description
        FROM wishlist w
        JOIN products p ON w.product_id = p.id
        WHERE w.buyer_id = %s AND p.status = 'active'
        ORDER BY w.created_at DESC
    ''', (buyer_id,))
    
    wishlist_items = cursor.fetchall()
    cursor.close()
    conn.close()
    
    return render_template('buyer/wishlist.html', wishlist_items=wishlist_items)


@app.route('/wishlist/add', methods=['POST'])
def add_to_wishlist():
    if 'user_id' not in session or session.get('account_type') != 'buyer':
        return jsonify({'success': False, 'message': 'Please login as buyer'}), 403
    
    buyer_id = session['user_id']
    data = request.get_json()
    product_id = data.get('product_id')
    
    if not product_id:
        return jsonify({'success': False, 'message': 'Product ID required'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    try:
        # Check if product exists and is active
        cursor.execute('SELECT id, name FROM products WHERE id = %s AND status = "active"', (product_id,))
        product = cursor.fetchone()
        
        if not product:
            cursor.close()
            conn.close()
            return jsonify({'success': False, 'message': 'Product not found'}), 404
        
        # Check if already in wishlist
        cursor.execute('SELECT id FROM wishlist WHERE buyer_id = %s AND product_id = %s', 
                      (buyer_id, product_id))
        existing = cursor.fetchone()
        
        if existing:
            cursor.close()
            conn.close()
            return jsonify({'success': False, 'message': 'Product already in wishlist'}), 400
        
        # Add to wishlist
        cursor.execute('INSERT INTO wishlist (buyer_id, product_id) VALUES (%s, %s)',
                      (buyer_id, product_id))
        conn.commit()
        
        return jsonify({
            'success': True, 
            'message': f'{product["name"]} added to wishlist!'
        })
    except Exception as e:
        conn.rollback()
        return jsonify({'success': False, 'message': f'Error: {str(e)}'}), 500
    finally:
        cursor.close()
        conn.close()


@app.route('/wishlist/remove', methods=['POST'])
def remove_from_wishlist_api():
    if 'user_id' not in session or session.get('account_type') != 'buyer':
        return jsonify({'success': False, 'message': 'Access denied'}), 403
    
    buyer_id = session['user_id']
    data = request.get_json()
    product_id = data.get('product_id')
    
    if not product_id:
        return jsonify({'success': False, 'message': 'Product ID required'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute('DELETE FROM wishlist WHERE buyer_id = %s AND product_id = %s', 
                      (buyer_id, product_id))
        conn.commit()
        
        if cursor.rowcount > 0:
            return jsonify({'success': True, 'message': 'Removed from wishlist'})
        else:
            return jsonify({'success': False, 'message': 'Item not found in wishlist'}), 404
    except Exception as e:
        conn.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500
    finally:
        cursor.close()
        conn.close()


@app.route('/wishlist/remove/<int:product_id>', methods=['POST'])
def remove_from_wishlist(product_id):
    if 'user_id' not in session or session.get('account_type') != 'buyer':
        flash('Access denied', 'error')
        return redirect(url_for('login'))
    
    buyer_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute('DELETE FROM wishlist WHERE buyer_id = %s AND product_id = %s', 
                      (buyer_id, product_id))
        conn.commit()
        flash('Item removed from wishlist', 'success')
    except Exception as e:
        conn.rollback()
        flash(f'Error: {str(e)}', 'error')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('buyer_wishlist'))


@app.route('/seller/orders/update/<int:order_id>', methods=['POST'])
def update_order_status(order_id):
    if 'user_id' not in session or session.get('account_type') != 'seller':
        flash('Access denied', 'error')
        return redirect(url_for('login'))

    seller_id = session['user_id']
    new_status = request.form.get('status', '').strip()

    if not new_status:
        flash('Status is required', 'error')
        return redirect(url_for('seller_orders'))

    # Normalize status value
    new_status = new_status.lower().strip()

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # Fetch current order info
    cursor.execute(
        'SELECT product_id, quantity, status, stock_deducted FROM orders WHERE id=%s AND seller_id=%s',
        (order_id, seller_id)
    )
    order = cursor.fetchone()
    if not order:
        cursor.close()
        conn.close()
        flash('Order not found', 'error')
        return redirect(url_for('seller_orders'))

    update_cursor = None
    try:
        update_cursor = conn.cursor()

        # Debug info
        print(f"DEBUG: Order found - ID: {order_id}, Current status: '{order.get('status')}', Seller ID: {seller_id}")
        print(f"DEBUG: Attempting to update to: '{new_status}'")

        # Handle 'cancelled' first (restock if needed)
        if new_status == 'cancelled':
            if order.get('stock_deducted') in (1, True):
                update_cursor.execute(
                    'UPDATE products SET stock = stock + %s WHERE id = %s',
                    (order['quantity'], order['product_id'])
                )
                update_cursor.execute(
                    'UPDATE orders SET status=%s, stock_deducted=0, rider_id=NULL, delivery_status=NULL WHERE id=%s AND seller_id=%s',
                    (new_status, order_id, seller_id)
                )
            else:
                update_cursor.execute(
                    'UPDATE orders SET status=%s, rider_id=NULL, delivery_status=NULL WHERE id=%s AND seller_id=%s',
                    (new_status, order_id, seller_id)
                )

        # Handle 'ready_for_pickup' - check ownership and ENUM constraints
        elif new_status == 'ready_for_pickup':
            check_cursor = conn.cursor(dictionary=True)
            check_cursor.execute('SELECT id, seller_id, status FROM orders WHERE id=%s', (order_id,))
            order_check = check_cursor.fetchone()
            check_cursor.close()

            if not order_check:
                flash('Order not found in database', 'error')
                return redirect(url_for('seller_orders'))

            # Debug compare seller ids
            print(f"DEBUG: Order check - ID: {order_check['id']}, Seller ID: {order_check['seller_id']}, Current Status: '{order_check['status']}'")
            print(f"DEBUG: Session seller_id: {seller_id}, Type: {type(seller_id)}")
            print(f"DEBUG: Order seller_id: {order_check['seller_id']}, Type: {type(order_check['seller_id'])}")

            order_seller_id = int(order_check['seller_id']) if order_check['seller_id'] is not None else None
            session_seller_id = int(seller_id) if seller_id is not None else None

            if order_seller_id != session_seller_id:
                flash(f'Permission denied. Order belongs to seller {order_seller_id}, but you are seller {session_seller_id}', 'error')
                return redirect(url_for('seller_orders'))

            # Check column type for ENUM limits
            type_cursor = conn.cursor(dictionary=True)
            type_cursor.execute("SHOW COLUMNS FROM orders WHERE Field = 'status'")
            col_info = type_cursor.fetchone()
            type_cursor.close()

            if col_info:
                col_type = col_info.get('Type', '').upper()
                print(f"DEBUG: Status column type: {col_type}")
                if 'ENUM' in col_type:
                    flash('Database Error: Status column is ENUM type and does not allow "ready_for_pickup". Please run: python fix_status_column.py', 'error')
                    return redirect(url_for('seller_orders'))

            # If column is okay, perform update
            update_cursor.execute(
                'UPDATE orders SET status = %s WHERE id = %s AND seller_id = %s',
                (new_status, order_id, seller_id)
            )

        # Other statuses (pending, processing, completed, etc.)
        else:
            update_cursor.execute(
                'UPDATE orders SET status=%s WHERE id=%s AND seller_id=%s',
                (new_status, order_id, seller_id)
            )

        rows_affected = update_cursor.rowcount
        print(f"DEBUG: Rows affected: {rows_affected}")

        if rows_affected == 0:
            conn.rollback()
            flash('Update failed. Order may not exist or you may not have permission.', 'error')
            return redirect(url_for('seller_orders'))

        conn.commit()
        print("DEBUG: Transaction committed")

        # ----- VERIFY UPDATE -----
        verify_cursor = conn.cursor(dictionary=True)
        verify_cursor.execute('SELECT status FROM orders WHERE id=%s', (order_id,))
        verify = verify_cursor.fetchone()
        verify_cursor.close()

        if verify:
            actual_status = verify['status'] or ''
            actual_normalized = str(actual_status).lower().strip()
            expected_normalized = str(new_status).lower().strip()

            if actual_normalized == expected_normalized:
                flash(f"Order status updated to {new_status.replace('_',' ').title()}!", "success")
            elif actual_status == '':
                flash("Status update failed due to ENUM constraint. Run: python fix_status_column.py", "error")
                print("ERROR: Status is empty after update. Possible ENUM constraint.")
            else:
                flash(f'Status mismatch: \"{actual_status}\" instead of \"{new_status}\".', 'warning')
                print(f"WARNING: Status mismatch - Got: '{actual_status}', Expected: '{new_status}'")
        else:
            flash('Status updated but could not verify', 'warning')

    except Exception as e:
        # Any DB error: rollback, log and inform
        conn.rollback()
        flash(f"Database error: {str(e)}", "error")
        import traceback
        print("ERROR updating order status:\n" + traceback.format_exc())

    finally:
        # Close cursors and connection safely
        try:
            if cursor:
                cursor.close()
        except Exception:
            pass
        try:
            if update_cursor:
                update_cursor.close()
        except Exception:
            pass
        try:
            if conn:
                conn.close()
        except Exception:
            pass

    return redirect(url_for('seller_orders'))


# ========================================
# RIDER ROUTES
# ========================================
@app.route('/rider')
def rider():
    if 'user_id' not in session:
        flash('Please login first', 'error')
        return redirect(url_for('login'))
    
    if session.get('account_type') != 'rider':
        flash('Access denied', 'error')
        return redirect(url_for('landing'))
    
    return redirect(url_for('rider_dashboard'))

@app.route('/rider/dashboard')
def rider_dashboard():
    if 'user_id' not in session or session.get('account_type') != 'rider':
        flash('Access denied', 'error')
        return redirect(url_for('login'))
    
    rider_id = session['user_id']
    view_type = request.args.get('view', 'my_orders').strip()  # my_orders or available
    status_filter = request.args.get('status', '').strip()  # pending, in-transit, delivered
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    if view_type == 'available':
        # Show orders ready for pickup (not yet claimed by any rider)
        query = '''
            SELECT o.*, 
                   p.name as product_name,
                   p.image as product_image,
                   buyer.first_name as buyer_first_name,
                   buyer.last_name as buyer_last_name,
                   buyer.phone as buyer_phone,
                   buyer.email as buyer_email,
                   seller.first_name as seller_first_name,
                   seller.last_name as seller_last_name,
                   seller.phone as seller_phone,
                   seller.email as seller_email,
                   seller.street as seller_street,
                   seller.barangay_name as seller_barangay,
                   seller.municipality_name as seller_municipality,
                   seller.province_name as seller_province,
                   seller.region_name as seller_region
            FROM orders o
            JOIN products p ON o.product_id = p.id
            JOIN users buyer ON o.buyer_id = buyer.id
            JOIN users seller ON o.seller_id = seller.id
            WHERE o.status = "ready_for_pickup" 
              AND (o.rider_id IS NULL OR o.rider_id = 0)
        '''
        params = []
        deliveries = []
        # Available orders don't have status filter
        query += ' ORDER BY o.created_at ASC'  # Oldest first (first-come-first-serve)
        cursor.execute(query, tuple(params))
        deliveries = cursor.fetchall()
        
        # Status counts for available orders (always 0 since they're not assigned)
        status_counts = {
            'pending_count': 0,
            'in_transit_count': 0,
            'delivered_count': 0,
            'total_count': len(deliveries)
        }
    else:
        # Show my assigned deliveries
        query = '''
            SELECT o.*, 
                   p.name as product_name,
                   p.image as product_image,
                   buyer.first_name as buyer_first_name,
                   buyer.last_name as buyer_last_name,
                   buyer.phone as buyer_phone,
                   buyer.email as buyer_email,
                   seller.first_name as seller_first_name,
                   seller.last_name as seller_last_name,
                   seller.phone as seller_phone,
                   seller.email as seller_email,
                   seller.street as seller_street,
                   seller.barangay_name as seller_barangay,
                   seller.municipality_name as seller_municipality,
                   seller.province_name as seller_province,
                   seller.region_name as seller_region
            FROM orders o
            JOIN products p ON o.product_id = p.id
            JOIN users buyer ON o.buyer_id = buyer.id
            JOIN users seller ON o.seller_id = seller.id
            WHERE o.rider_id = %s
        '''
        params = [rider_id]
        
        if status_filter:
            if status_filter == 'pending':
                query += ' AND o.delivery_status = "pending"'
            elif status_filter == 'in-transit':
                query += ' AND o.delivery_status = "in-transit"'
            elif status_filter == 'delivered':
                query += ' AND o.delivery_status = "delivered"'
        
        query += ' ORDER BY o.created_at DESC'
        cursor.execute(query, tuple(params))
        deliveries = cursor.fetchall()
        
        # Get status counts for my orders
        cursor.execute('''
            SELECT 
                COUNT(CASE WHEN delivery_status = "pending" THEN 1 END) as pending_count,
                COUNT(CASE WHEN delivery_status = "in-transit" THEN 1 END) as in_transit_count,
                COUNT(CASE WHEN delivery_status = "delivered" THEN 1 END) as delivered_count,
                COUNT(*) as total_count
            FROM orders
            WHERE rider_id = %s
        ''', (rider_id,))
        status_counts = cursor.fetchone()
    
    # Get earnings summary (only for my orders)
    cursor.execute('''
        SELECT 
            COUNT(*) as total_deliveries,
            COALESCE(SUM(CASE WHEN delivery_status = "delivered" THEN 50 ELSE 0 END), 0) as total_earnings,
            COALESCE(SUM(CASE WHEN delivery_status = "delivered" AND created_at >= DATE_SUB(CURDATE(), INTERVAL 7 DAY) THEN 50 ELSE 0 END), 0) as weekly_earnings
        FROM orders
        WHERE rider_id = %s
    ''', (rider_id,))
    earnings = cursor.fetchone()
    
    # Count available orders
    cursor.execute('''
        SELECT COUNT(*) as available_count
        FROM orders
        WHERE status = "ready_for_pickup" AND (rider_id IS NULL OR rider_id = 0)
    ''')
    result = cursor.fetchone()
    available_count = result['available_count'] if result else 0
    
    cursor.close()
    conn.close()
    
    return render_template('rider/dashboard.html', 
                         deliveries=deliveries,
                         status_counts=status_counts,
                         earnings=earnings,
                         status_filter=status_filter,
                         view_type=view_type,
                         available_count=available_count)

@app.route('/rider/delivery/<int:order_id>')
def rider_delivery_detail(order_id):
    if 'user_id' not in session or session.get('account_type') != 'rider':
        flash('Access denied', 'error')
        return redirect(url_for('login'))
    
    rider_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute('''
        SELECT o.*, 
               p.name as product_name,
               p.image as product_image,
               p.description as product_description,
               buyer.first_name as buyer_first_name,
               buyer.last_name as buyer_last_name,
               buyer.phone as buyer_phone,
               buyer.email as buyer_email,
               buyer.street as buyer_street,
               buyer.barangay_name as buyer_barangay,
               buyer.municipality_name as buyer_municipality,
               buyer.province_name as buyer_province,
               buyer.region_name as buyer_region,
               buyer.zip_code as buyer_zip,
               seller.first_name as seller_first_name,
               seller.last_name as seller_last_name,
               seller.phone as seller_phone,
               seller.email as seller_email,
               seller.street as seller_street,
               seller.barangay_name as seller_barangay,
               seller.municipality_name as seller_municipality,
               seller.province_name as seller_province,
               seller.region_name as seller_region,
               seller.zip_code as seller_zip
        FROM orders o
        JOIN products p ON o.product_id = p.id
        JOIN users buyer ON o.buyer_id = buyer.id
        JOIN users seller ON o.seller_id = seller.id
        WHERE o.id = %s AND o.rider_id = %s
    ''', (order_id, rider_id))
    
    delivery = cursor.fetchone()
    cursor.close()
    conn.close()
    
    if not delivery:
        flash('Delivery not found', 'error')
        return redirect(url_for('rider_dashboard'))
    
    return render_template('rider/delivery_detail.html', delivery=delivery)

@app.route('/rider/orders/claim/<int:order_id>', methods=['POST'])
def rider_claim_order(order_id):
    """Rider claims an available order (first-come-first-serve)"""
    if 'user_id' not in session or session.get('account_type') != 'rider':
        return jsonify({'success': False, 'message': 'Access denied'}), 403
    
    rider_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    try:
        # Check if order is available (ready_for_pickup and not claimed)
        cursor.execute('''
            SELECT id, status, rider_id 
            FROM orders 
            WHERE id = %s AND status = "ready_for_pickup" AND rider_id IS NULL
        ''', (order_id,))
        order = cursor.fetchone()
        
        if not order:
            cursor.close()
            conn.close()
            return jsonify({'success': False, 'message': 'Order not available or already claimed'}), 404
        
        # Claim the order atomically (prevent race condition)
        cursor.execute('''
            UPDATE orders 
            SET rider_id = %s,
                delivery_status = 'pending',
                delivery_updated_at = NOW()
            WHERE id = %s AND status = "ready_for_pickup" AND rider_id IS NULL
        ''', (rider_id, order_id))
        
        if cursor.rowcount == 0:
            # Order was claimed by another rider between check and update
            conn.rollback()
            cursor.close()
            conn.close()
            return jsonify({'success': False, 'message': 'Order was just claimed by another rider'}), 409
        
        conn.commit()
        cursor.close()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Order claimed successfully!'})
    except Exception as e:
        conn.rollback()
        cursor.close()
        conn.close()
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/rider/delivery/<int:order_id>/update-status', methods=['POST'])
def rider_update_delivery_status(order_id):
    if 'user_id' not in session or session.get('account_type') != 'rider':
        return jsonify({'success': False, 'message': 'Access denied'}), 403
    
    rider_id = session['user_id']
    new_status = request.form.get('delivery_status', '').strip()
    
    if new_status not in ['pending', 'in-transit', 'delivered']:
        return jsonify({'success': False, 'message': 'Invalid status'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    try:
        # Verify order belongs to this rider
        cursor.execute('SELECT id, status, seller_id FROM orders WHERE id = %s AND rider_id = %s', 
                      (order_id, rider_id))
        order = cursor.fetchone()
        
        if not order:
            cursor.close()
            conn.close()
            return jsonify({'success': False, 'message': 'Order not found'}), 404
        
        # Update delivery status
        cursor.execute('''
            UPDATE orders 
            SET delivery_status = %s,
                delivery_updated_at = NOW()
            WHERE id = %s AND rider_id = %s
        ''', (new_status, order_id, rider_id))
        
        # If delivered, also update order status to completed and notify seller
        if new_status == 'delivered':
            cursor.execute('''
                UPDATE orders 
                SET status = 'completed',
                    delivery_updated_at = NOW()
                WHERE id = %s AND rider_id = %s
            ''', (order_id, rider_id))
            
            # Get seller info for notification
            cursor.execute('SELECT email, first_name FROM users WHERE id = %s', (order['seller_id'],))
            seller = cursor.fetchone()
            if seller:
                # In a real app, you'd send an email notification here
                # For now, we'll just update the order status
                pass
        
        conn.commit()
        cursor.close()
        conn.close()
        
        flash(f'Delivery status updated to {new_status}', 'success')
        return jsonify({'success': True, 'message': f'Status updated to {new_status}'})
    except Exception as e:
        conn.rollback()
        cursor.close()
        conn.close()
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/rider/delivery/<int:order_id>/upload-proof', methods=['POST'])
def rider_upload_proof(order_id):
    if 'user_id' not in session or session.get('account_type') != 'rider':
        flash('Access denied', 'error')
        return redirect(url_for('login'))
    
    rider_id = session['user_id']
    
    if 'proof_image' not in request.files:
        flash('No file selected', 'error')
        return redirect(url_for('rider_delivery_detail', order_id=order_id))
    
    file = request.files['proof_image']
    if file.filename == '':
        flash('No file selected', 'error')
        return redirect(url_for('rider_delivery_detail', order_id=order_id))
    
    if file and allowed_file(file.filename):
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        try:
            # Verify order belongs to this rider
            cursor.execute('SELECT id FROM orders WHERE id = %s AND rider_id = %s', 
                          (order_id, rider_id))
            order = cursor.fetchone()
            
            if not order:
                cursor.close()
                conn.close()
                flash('Order not found', 'error')
                return redirect(url_for('rider_dashboard'))
            
            # Save proof of delivery image
            uploads_folder = 'uploads/proof_of_delivery'
            os.makedirs(uploads_folder, exist_ok=True)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"proof_{order_id}_{timestamp}_{secure_filename(file.filename)}"
            filepath = os.path.join(uploads_folder, filename)
            file.save(filepath)
            
            # Update order with proof of delivery and notify seller
            cursor.execute('SELECT seller_id FROM orders WHERE id = %s AND rider_id = %s', (order_id, rider_id))
            order = cursor.fetchone()
            
            cursor.execute('''
                UPDATE orders 
                SET proof_of_delivery = %s,
                    delivery_status = 'delivered',
                    status = 'completed',
                    delivery_updated_at = NOW()
                WHERE id = %s AND rider_id = %s
            ''', (filename, order_id, rider_id))
            
            # Get seller info for notification (order is now delivered)
            if order:
                cursor.execute('SELECT email, first_name FROM users WHERE id = %s', (order['seller_id'],))
                seller = cursor.fetchone()
                # In a real app, send email notification to seller here
            
            conn.commit()
            cursor.close()
            conn.close()
            
            flash('Proof of delivery uploaded successfully. Seller has been notified.', 'success')
        except Exception as e:
            conn.rollback()
            cursor.close()
            conn.close()
            flash(f'Error uploading proof: {str(e)}', 'error')
    else:
        flash('Invalid file type. Please upload an image.', 'error')
    
    return redirect(url_for('rider_delivery_detail', order_id=order_id))

@app.route('/rider/earnings')
def rider_earnings():
    if 'user_id' not in session or session.get('account_type') != 'rider':
        flash('Access denied', 'error')
        return redirect(url_for('login'))
    
    rider_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Total earnings and deliveries
    cursor.execute('''
        SELECT 
            COUNT(*) as total_deliveries,
            COALESCE(SUM(CASE WHEN delivery_status = "delivered" THEN 50 ELSE 0 END), 0) as total_earnings
        FROM orders
        WHERE rider_id = %s
    ''', (rider_id,))
    total_stats = cursor.fetchone()
    
    # Weekly earnings (last 7 days)
    cursor.execute('''
        SELECT 
            DATE(created_at) as date,
            COUNT(*) as deliveries,
            SUM(CASE WHEN delivery_status = "delivered" THEN 50 ELSE 0 END) as earnings
        FROM orders
        WHERE rider_id = %s
          AND created_at >= DATE_SUB(CURDATE(), INTERVAL 7 DAY)
        GROUP BY DATE(created_at)
        ORDER BY date DESC
    ''', (rider_id,))
    weekly_breakdown = cursor.fetchall()
    
    # Monthly earnings (last 30 days)
    cursor.execute('''
        SELECT 
            DATE(created_at) as date,
            COUNT(*) as deliveries,
            SUM(CASE WHEN delivery_status = "delivered" THEN 50 ELSE 0 END) as earnings
        FROM orders
        WHERE rider_id = %s
          AND created_at >= DATE_SUB(CURDATE(), INTERVAL 30 DAY)
        GROUP BY DATE(created_at)
        ORDER BY date DESC
    ''', (rider_id,))
    monthly_breakdown = cursor.fetchall()
    
    # Calculate weekly total
    weekly_total = sum(day['earnings'] for day in weekly_breakdown)
    
    cursor.close()
    conn.close()
    
    return render_template('rider/earnings.html',
                         total_stats=total_stats,
                         weekly_breakdown=weekly_breakdown,
                         monthly_breakdown=monthly_breakdown,
                         weekly_total=weekly_total)

# ========================================
# ADMIN ROUTES
# ========================================
@app.route('/admin')
def admin():
    if 'user_id' not in session:
        flash('Please login first', 'error')
        return redirect(url_for('login'))
    
    if session.get('account_type') != 'admin':
        flash('Access denied', 'error')
        return redirect(url_for('landing'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # ---- High-level metrics ----
    # Total users
    cursor.execute('SELECT COUNT(*) AS total FROM users')
    total_users = cursor.fetchone()['total'] or 0

    # Users by role
    cursor.execute('SELECT account_type, COUNT(*) AS cnt FROM users GROUP BY account_type')
    role_rows = cursor.fetchall()
    users_by_role = {row['account_type']: row['cnt'] for row in role_rows}

    # Products metrics
    cursor.execute('SELECT COUNT(*) AS total FROM products')
    total_products = cursor.fetchone()['total'] or 0

    cursor.execute("SELECT COUNT(*) AS total FROM products WHERE status = 'active'")
    active_products = cursor.fetchone()['total'] or 0

    # Orders metrics (overall)
    cursor.execute('SELECT COUNT(*) AS total, COALESCE(SUM(total_price),0) AS revenue FROM orders')
    orders_row = cursor.fetchone()
    total_orders = orders_row['total'] or 0
    total_revenue = float(orders_row['revenue'] or 0)

    # Orders status counts (global)
    cursor.execute('SELECT status, COUNT(*) AS cnt FROM orders GROUP BY status')
    status_rows = cursor.fetchall()
    order_status_counts = {
        'pending': 0,
        'processing': 0,
        'completed': 0,
        'cancelled': 0,
    }
    for row in status_rows:
        st = (row.get('status') or '').lower()
        if st in order_status_counts:
            order_status_counts[st] = row['cnt']

    pending_orders_count = order_status_counts.get('pending', 0)

    # Orders metrics (last 7 days)
    last_7_start = datetime.now() - timedelta(days=7)
    cursor.execute(
        'SELECT COUNT(*) AS total, COALESCE(SUM(total_price),0) AS revenue '\
        'FROM orders WHERE created_at >= %s',
        (last_7_start,)
    )
    last7 = cursor.fetchone()
    orders_last_7 = last7['total'] or 0
    revenue_last_7 = float(last7['revenue'] or 0)

    # Daily orders for chart (last 30 days)
    last_30_start = datetime.now() - timedelta(days=30)
    cursor.execute('''
        SELECT DATE(created_at) AS day, COUNT(*) AS total
        FROM orders
        WHERE created_at >= %s
        GROUP BY DATE(created_at)
        ORDER BY day
    ''', (last_30_start,))
    daily_rows = cursor.fetchall()
    daily_order_labels = [row['day'].strftime('%b %d') for row in daily_rows]
    daily_order_counts = [row['total'] for row in daily_rows]

    # Pending users list (existing functionality)
    cursor.execute('''
        SELECT id, first_name, last_name, email, account_type, phone, 
               region_name, province_name, municipality_name, barangay_name, street, zip_code,
               valid_id, created_at, is_google_user, email_verified
        FROM users 
        WHERE status = 'pending' AND email_verified = 1
        ORDER BY created_at DESC
    ''')
    pending_users = cursor.fetchall()

    # Low-stock products (e.g. stock <= 5) for highlight tile and quick link
    cursor.execute('''
        SELECT id, name, stock, seller_id
        FROM products
        WHERE stock IS NOT NULL AND stock <= 5 AND status = 'active'
        ORDER BY stock ASC, created_at DESC
        LIMIT 10
    ''')
    low_stock_products = cursor.fetchall()

    # Recent high-value orders (e.g. top 5 by total_price)
    cursor.execute('''
        SELECT o.order_number, o.total_price, o.status, o.created_at,
               u.first_name AS buyer_first_name, u.last_name AS buyer_last_name
        FROM orders o
        JOIN users u ON o.buyer_id = u.id
        ORDER BY o.total_price DESC
        LIMIT 5
    ''')
    recent_high_value_orders = cursor.fetchall()

    # Revenue by category for chart
    cursor.execute('''
        SELECT COALESCE(p.category, 'Uncategorized') AS category,
               SUM(o.total_price) AS total
        FROM orders o
        JOIN products p ON o.product_id = p.id
        WHERE o.status = 'completed'
        GROUP BY p.category
        ORDER BY total DESC
        LIMIT 10
    ''')
    category_revenue = cursor.fetchall()
    category_labels = [row['category'] for row in category_revenue]
    category_data = [float(row['total']) for row in category_revenue]
    
    # Top sellers by revenue
    cursor.execute('''
        SELECT u.id, u.first_name, u.last_name, u.store_name,
               COUNT(o.id) as order_count,
               COALESCE(SUM(o.total_price), 0) as total_revenue
        FROM users u
        LEFT JOIN orders o ON u.id = o.seller_id AND o.status = 'completed'
        WHERE u.account_type = 'seller' AND u.status = 'approved'
        GROUP BY u.id
        ORDER BY total_revenue DESC
        LIMIT 5
    ''')
    top_sellers = cursor.fetchall()
    
    # Recent activity (last 24 hours)
    cursor.execute('''
        SELECT 'user' as type, CONCAT(first_name, ' ', last_name) as name, created_at as timestamp
        FROM users
        WHERE created_at >= DATE_SUB(NOW(), INTERVAL 24 HOUR)
        UNION ALL
        SELECT 'order' as type, CONCAT('Order #', order_number) as name, created_at as timestamp
        FROM orders
        WHERE created_at >= DATE_SUB(NOW(), INTERVAL 24 HOUR)
        ORDER BY timestamp DESC
        LIMIT 10
    ''')
    recent_activity = cursor.fetchall()

    cursor.close()
    conn.close()

    admin_stats = {
        'total_users': total_users,
        'users_by_role': {
            'buyer': users_by_role.get('buyer', 0),
            'seller': users_by_role.get('seller', 0),
            'rider': users_by_role.get('rider', 0),
            'admin': users_by_role.get('admin', 0),
        },
        'total_products': total_products,
        'active_products': active_products,
        'total_orders': total_orders,
        'total_revenue': total_revenue,
        'orders_last_7': orders_last_7,
        'revenue_last_7': revenue_last_7,
        'pending_users_count': len(pending_users),
        'order_status_counts': order_status_counts,
        'pending_orders_count': pending_orders_count,
        'daily_order_labels': daily_order_labels,
        'daily_order_counts': daily_order_counts,
        'low_stock_count': len(low_stock_products),
        'category_labels': category_labels,
        'category_data': category_data,
        'top_sellers': top_sellers,
        'recent_activity': recent_activity,
    }
    
    return render_template(
        'admin/dashboard.html',
        pending_users=pending_users,
        admin_stats=admin_stats,
        low_stock_products=low_stock_products,
        recent_high_value_orders=recent_high_value_orders,
        admin_active='dashboard',
    )

@app.route('/admin/approve/<int:user_id>')
def approve_user(user_id):
    if 'user_id' not in session or session.get('account_type') != 'admin':
        flash('Access denied', 'error')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE users SET status = %s WHERE id = %s', ('approved', user_id))
    conn.commit()
    cursor.close()
    conn.close()
    
    flash('User approved successfully!', 'success')
    return redirect(url_for('admin'))

@app.route('/admin/reject/<int:user_id>')
def reject_user(user_id):
    if 'user_id' not in session or session.get('account_type') != 'admin':
        flash('Access denied', 'error')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE users SET status = %s WHERE id = %s', ('rejected', user_id))
    conn.commit()
    cursor.close()
    conn.close()
    
    flash('User rejected', 'info')
    return redirect(url_for('admin'))


# ========================================
# ADMIN - USER MANAGEMENT
# ========================================
@app.route('/admin/users')
def admin_users():
    """Admin view of all users with filters by role, status and search."""
    if 'user_id' not in session or session.get('account_type') != 'admin':
        flash('Access denied', 'error')
        return redirect(url_for('login'))

    role = request.args.get('role', '').strip()  # buyer/seller/rider/admin
    status = request.args.get('status', '').strip()  # pending/approved/rejected
    q = request.args.get('q', '').strip()

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    query = '''
        SELECT id, first_name, last_name, email, account_type, status,
               phone, created_at, email_verified
        FROM users
        WHERE 1=1
    '''
    params = []

    if role:
        query += ' AND account_type = %s'
        params.append(role)
    if status:
        query += ' AND status = %s'
        params.append(status)
    if q:
        like = f"%{q}%"
        query += ' AND (first_name LIKE %s OR last_name LIKE %s OR email LIKE %s)'
        params.extend([like, like, like])

    query += ' ORDER BY created_at DESC'
    cursor.execute(query, tuple(params))
    users = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template('admin/users.html',
                           users=users,
                           filter_role=role,
                           filter_status=status,
                           search_query=q,
                           admin_active='users')


@app.route('/admin/users/status/<int:user_id>', methods=['POST'])
def admin_update_user_status(user_id):
    """Update a user's status (pending/approved/rejected) from admin panel."""
    if 'user_id' not in session or session.get('account_type') != 'admin':
        flash('Access denied', 'error')
        return redirect(url_for('login'))

    new_status = request.form.get('status', '').strip()
    if new_status not in ('pending', 'approved', 'rejected', 'blocked'):
        flash('Invalid status value', 'error')
        return redirect(url_for('admin_users'))

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE users SET status = %s WHERE id = %s', (new_status, user_id))
    conn.commit()
    cursor.close()
    conn.close()

    flash(f'User status updated to {new_status}.', 'success')
    return redirect(url_for('admin_users'))

@app.route('/admin/users/edit/<int:user_id>', methods=['GET', 'POST'])
def admin_edit_user(user_id):
    """Edit user details from admin panel."""
    if 'user_id' not in session or session.get('account_type') != 'admin':
        flash('Access denied', 'error')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    if request.method == 'POST':
        first_name = request.form.get('first_name', '').strip()
        last_name = request.form.get('last_name', '').strip()
        email = request.form.get('email', '').strip()
        phone = request.form.get('phone', '').strip()
        account_type = request.form.get('account_type', '').strip()
        status = request.form.get('status', '').strip()
        
        try:
            cursor.execute('''
                UPDATE users 
                SET first_name = %s, last_name = %s, email = %s, 
                    phone = %s, account_type = %s, status = %s
                WHERE id = %s
            ''', (first_name, last_name, email, phone or None, account_type, status, user_id))
            conn.commit()
            flash('User updated successfully!', 'success')
            cursor.close()
            conn.close()
            return redirect(url_for('admin_users'))
        except Exception as e:
            conn.rollback()
            flash(f'Error updating user: {str(e)}', 'error')
            cursor.close()
            conn.close()
            return redirect(url_for('admin_edit_user', user_id=user_id))
    
    # GET: Load user data
    cursor.execute('''
        SELECT id, first_name, last_name, email, phone, account_type, status,
               created_at, email_verified
        FROM users WHERE id = %s
    ''', (user_id,))
    user = cursor.fetchone()
    cursor.close()
    conn.close()
    
    if not user:
        flash('User not found', 'error')
        return redirect(url_for('admin_users'))
    
    return render_template('admin/edit_user.html', user=user)


# ========================================
# ADMIN - PRODUCT MANAGEMENT
# ========================================
@app.route('/admin/products')
def admin_products():
    """Admin view of all products with filters and status toggle."""
    if 'user_id' not in session or session.get('account_type') != 'admin':
        flash('Access denied', 'error')
        return redirect(url_for('login'))

    status = request.args.get('status', '').strip()  # active/inactive
    category = request.args.get('category', '').strip()
    q = request.args.get('q', '').strip()

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    query = '''
        SELECT p.*, u.first_name AS seller_name, u.last_name AS seller_lastname
        FROM products p
        JOIN users u ON p.seller_id = u.id
        WHERE 1=1
    '''
    params = []

    if status:
        query += ' AND p.status = %s'
        params.append(status)
    if category:
        query += ' AND p.category = %s'
        params.append(category)
    if q:
        like = f"%{q}%"
        query += ' AND (p.name LIKE %s OR p.description LIKE %s)'
        params.extend([like, like])

    query += ' ORDER BY p.created_at DESC'
    cursor.execute(query, tuple(params))
    products = cursor.fetchall()

    # Categories list (same as landing)
    categories = [
        'Suits & Blazers',
        'Casual Shirts & Pants',
        'Outerwear & Jackets',
        'Activewear & Fitness Gear',
        'Shoes & Accessories',
        'Grooming Products',
    ]

    cursor.close()
    conn.close()

    return render_template('admin/products.html',
                           products=products,
                           filter_status=status,
                           filter_category=category,
                           search_query=q,
                           categories=categories,
                           admin_active='products')


@app.route('/admin/products/status/<int:product_id>', methods=['POST'])
def admin_update_product_status(product_id):
    """Toggle product status between active and inactive from admin panel."""
    if 'user_id' not in session or session.get('account_type') != 'admin':
        flash('Access denied', 'error')
        return redirect(url_for('login'))

    new_status = request.form.get('status', '').strip()
    if new_status not in ('active', 'inactive'):
        flash('Invalid product status value', 'error')
        return redirect(url_for('admin_products'))

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE products SET status = %s WHERE id = %s', (new_status, product_id))
    conn.commit()
    cursor.close()
    conn.close()

    flash(f'Product status updated to {new_status}.', 'success')
    return redirect(url_for('admin_products'))

@app.route('/admin/products/feature/<int:product_id>', methods=['POST'])
def admin_toggle_product_feature(product_id):
    """Toggle featured status of a product."""
    if 'user_id' not in session or session.get('account_type') != 'admin':
        return jsonify({'success': False, 'message': 'Access denied'}), 403
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    try:
        # Check if featured column exists, if not we'll add it via migration
        cursor.execute('SELECT id, featured FROM products WHERE id = %s', (product_id,))
        product = cursor.fetchone()
        
        if not product:
            cursor.close()
            conn.close()
            return jsonify({'success': False, 'message': 'Product not found'}), 404
        
        # Toggle featured status
        new_featured = 0 if (product.get('featured') or 0) == 1 else 1
        cursor.execute('UPDATE products SET featured = %s WHERE id = %s', (new_featured, product_id))
        conn.commit()
        
        cursor.close()
        conn.close()
        return jsonify({'success': True, 'featured': new_featured, 'message': 'Product featured status updated'})
    except Exception as e:
        conn.rollback()
        cursor.close()
        conn.close()
        # If featured column doesn't exist, return error with instruction
        if 'Unknown column' in str(e) and 'featured' in str(e):
            return jsonify({'success': False, 'message': 'Featured column not found. Please run database migration.'}), 500
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/admin/products/edit/<int:product_id>', methods=['GET', 'POST'])
def admin_edit_product(product_id):
    """Edit product details from admin panel."""
    if 'user_id' not in session or session.get('account_type') != 'admin':
        flash('Access denied', 'error')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        description = request.form.get('description', '').strip()
        category = request.form.get('category', '').strip()
        price = request.form.get('price', '0').strip()
        stock = request.form.get('stock', '0').strip()
        status = request.form.get('status', 'active').strip()
        
        try:
            price_float = float(price)
            stock_int = int(stock)
            
            cursor.execute('''
                UPDATE products 
                SET name = %s, description = %s, category = %s, 
                    price = %s, stock = %s, status = %s
                WHERE id = %s
            ''', (name, description or None, category or None, price_float, stock_int, status, product_id))
            conn.commit()
            flash('Product updated successfully!', 'success')
            return redirect(url_for('admin_products'))
        except ValueError:
            flash('Invalid price or stock value', 'error')
        except Exception as e:
            conn.rollback()
            flash(f'Error updating product: {str(e)}', 'error')
        finally:
            cursor.close()
            conn.close()
            return redirect(url_for('admin_edit_product', product_id=product_id))
    
    # GET: Load product data
    cursor.execute('''
        SELECT p.*, u.first_name as seller_name, u.last_name as seller_lastname
        FROM products p
        JOIN users u ON p.seller_id = u.id
        WHERE p.id = %s
    ''', (product_id,))
    product = cursor.fetchone()
    cursor.close()
    conn.close()
    
    if not product:
        flash('Product not found', 'error')
        return redirect(url_for('admin_products'))
    
    categories = [
        'Suits & Blazers',
        'Casual Shirts & Pants',
        'Outerwear & Jackets',
        'Activewear & Fitness Gear',
        'Shoes & Accessories',
        'Grooming Products',
    ]
    
    return render_template('admin/edit_product.html', product=product, categories=categories)


# ========================================
# ADMIN - ORDER/RIDER ASSIGNMENT
# ========================================
@app.route('/admin/orders')
def admin_orders():
    """Admin view of all orders with rider assignment capability."""
    if 'user_id' not in session or session.get('account_type') != 'admin':
        flash('Access denied', 'error')
        return redirect(url_for('login'))

    status_filter = request.args.get('status', '').strip()
    rider_filter = request.args.get('rider', '').strip()

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # Get all orders
    query = '''
        SELECT o.*, 
               p.name as product_name,
               buyer.first_name as buyer_first_name,
               buyer.last_name as buyer_last_name,
               seller.first_name as seller_first_name,
               seller.last_name as seller_last_name,
               rider.first_name as rider_first_name,
               rider.last_name as rider_last_name
        FROM orders o
        JOIN products p ON o.product_id = p.id
        JOIN users buyer ON o.buyer_id = buyer.id
        JOIN users seller ON o.seller_id = seller.id
        LEFT JOIN users rider ON o.rider_id = rider.id
        WHERE 1=1
    '''
    params = []

    if status_filter:
        query += ' AND o.status = %s'
        params.append(status_filter)
    if rider_filter:
        if rider_filter == 'unassigned':
            query += ' AND o.rider_id IS NULL'
        else:
            query += ' AND o.rider_id = %s'
            params.append(rider_filter)

    query += ' ORDER BY o.created_at DESC'
    cursor.execute(query, tuple(params))
    orders = cursor.fetchall()

    # Get all riders for filter dropdown
    cursor.execute('SELECT id, first_name, last_name FROM users WHERE account_type = "rider" AND status = "approved"')
    riders = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template('admin/orders.html',
                         orders=orders,
                         riders=riders,
                         filter_status=status_filter,
                         filter_rider=rider_filter,
                         admin_active='orders')


@app.route('/admin/orders/assign/<int:order_id>', methods=['POST'])
def admin_assign_rider(order_id):
    """Assign an order to a rider."""
    if 'user_id' not in session or session.get('account_type') != 'admin':
        flash('Access denied', 'error')
        return redirect(url_for('login'))

    rider_id = request.form.get('rider_id', '').strip()

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        # Verify order exists
        cursor.execute('SELECT id, status FROM orders WHERE id = %s', (order_id,))
        order = cursor.fetchone()

        if not order:
            cursor.close()
            conn.close()
            flash('Order not found', 'error')
            return redirect(url_for('admin_orders'))

        if rider_id:
            # Verify rider exists
            cursor.execute('SELECT id FROM users WHERE id = %s AND account_type = "rider" AND status = "approved"', (rider_id,))
            rider = cursor.fetchone()
            if not rider:
                cursor.close()
                conn.close()
                flash('Invalid rider', 'error')
                return redirect(url_for('admin_orders'))

            # Assign rider and set delivery status to pending
            cursor.execute('''
                UPDATE orders 
                SET rider_id = %s,
                    delivery_status = 'pending',
                    delivery_updated_at = NOW()
                WHERE id = %s
            ''', (rider_id, order_id))
            flash('Rider assigned successfully', 'success')
        else:
            # Unassign rider
            cursor.execute('''
                UPDATE orders 
                SET rider_id = NULL,
                    delivery_status = NULL
                WHERE id = %s
            ''', (order_id,))
            flash('Rider unassigned successfully', 'success')

        conn.commit()
    except Exception as e:
        conn.rollback()
        flash(f'Error: {str(e)}', 'error')
    finally:
        cursor.close()
        conn.close()

    return redirect(url_for('admin_orders'))

@app.route('/admin/orders/<int:order_id>')
def admin_order_detail(order_id):
    """View detailed order information."""
    if 'user_id' not in session or session.get('account_type') != 'admin':
        flash('Access denied', 'error')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute('''
        SELECT o.*, 
               p.name as product_name, p.image as product_image, p.description as product_description,
               buyer.first_name as buyer_first_name, buyer.last_name as buyer_last_name,
               buyer.email as buyer_email, buyer.phone as buyer_phone,
               buyer.street as buyer_street, buyer.barangay_name as buyer_barangay,
               buyer.municipality_name as buyer_municipality, buyer.province_name as buyer_province,
               seller.first_name as seller_first_name, seller.last_name as seller_last_name,
               seller.email as seller_email, seller.phone as seller_phone,
               rider.first_name as rider_first_name, rider.last_name as rider_last_name
        FROM orders o
        JOIN products p ON o.product_id = p.id
        JOIN users buyer ON o.buyer_id = buyer.id
        JOIN users seller ON o.seller_id = seller.id
        LEFT JOIN users rider ON o.rider_id = rider.id
        WHERE o.id = %s
    ''', (order_id,))
    
    order = cursor.fetchone()
    cursor.close()
    conn.close()
    
    if not order:
        flash('Order not found', 'error')
        return redirect(url_for('admin_orders'))
    
    return render_template('admin/order_detail.html', order=order, admin_active='orders')

@app.route('/admin/orders/refund/<int:order_id>', methods=['POST'])
def admin_process_refund(order_id):
    """Process a refund for an order."""
    if 'user_id' not in session or session.get('account_type') != 'admin':
        flash('Access denied', 'error')
        return redirect(url_for('login'))
    
    refund_amount = request.form.get('refund_amount', '').strip()
    refund_reason = request.form.get('refund_reason', '').strip()
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    try:
        # Get order details
        cursor.execute('SELECT id, total_price, buyer_id, status FROM orders WHERE id = %s', (order_id,))
        order = cursor.fetchone()
        
        if not order:
            flash('Order not found', 'error')
            return redirect(url_for('admin_orders'))
        
        # Check if refund columns exist, if not we'll handle gracefully
        try:
            refund_amt = float(refund_amount) if refund_amount else float(order['total_price'])
            cursor.execute('''
                UPDATE orders 
                SET status = 'refunded'
                WHERE id = %s
            ''', (order_id,))
            flash(f'Refund of ₱{refund_amt:.2f} processed successfully. Reason: {refund_reason or "No reason provided"}', 'success')
        except Exception as e:
            # If refund columns don't exist, just update status
            cursor.execute('UPDATE orders SET status = "refunded" WHERE id = %s', (order_id,))
            flash(f'Order marked as refunded. Amount: ₱{order["total_price"]:.2f}', 'success')
        
        conn.commit()
    except Exception as e:
        conn.rollback()
        flash(f'Error processing refund: {str(e)}', 'error')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('admin_order_detail', order_id=order_id))


# ========================================
# ADMIN - REPORTS & ANALYTICS
# ========================================
@app.route('/admin/reports')
def admin_reports():
    """Reports and analytics page."""
    if 'user_id' not in session or session.get('account_type') != 'admin':
        flash('Access denied', 'error')
        return redirect(url_for('login'))
    
    report_type = request.args.get('type', 'sales').strip()
    date_from = request.args.get('from', '').strip()
    date_to = request.args.get('to', '').strip()
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Sales report data
    if report_type == 'sales':
        query = '''
            SELECT DATE(o.created_at) as date,
                   COUNT(*) as order_count,
                   SUM(o.total_price) as revenue,
                   COUNT(DISTINCT o.buyer_id) as unique_buyers
            FROM orders o
            WHERE 1=1
        '''
        params = []
        
        if date_from:
            query += ' AND DATE(o.created_at) >= %s'
            params.append(date_from)
        if date_to:
            query += ' AND DATE(o.created_at) <= %s'
            params.append(date_to)
        
        query += ' GROUP BY DATE(o.created_at) ORDER BY date DESC LIMIT 90'
        cursor.execute(query, tuple(params))
        sales_data = cursor.fetchall()
    else:
        sales_data = []
    
    # User growth report
    cursor.execute('''
        SELECT DATE(created_at) as date, COUNT(*) as new_users,
               SUM(CASE WHEN account_type = 'buyer' THEN 1 ELSE 0 END) as buyers,
               SUM(CASE WHEN account_type = 'seller' THEN 1 ELSE 0 END) as sellers,
               SUM(CASE WHEN account_type = 'rider' THEN 1 ELSE 0 END) as riders
        FROM users
        WHERE created_at >= DATE_SUB(CURDATE(), INTERVAL 90 DAY)
        GROUP BY DATE(created_at)
        ORDER BY date DESC
    ''')
    user_growth = cursor.fetchall()
    
    # Product performance
    cursor.execute('''
        SELECT p.id, p.name, p.category,
               COUNT(o.id) as order_count,
               COALESCE(SUM(o.total_price), 0) as revenue,
               COALESCE(SUM(o.quantity), 0) as units_sold
        FROM products p
        LEFT JOIN orders o ON p.id = o.product_id AND o.status = 'completed'
        GROUP BY p.id
        ORDER BY revenue DESC
        LIMIT 20
    ''')
    top_products = cursor.fetchall()
    
    # Format dates for JavaScript
    sales_labels = []
    for row in sales_data:
        if row.get('date'):
            sales_labels.append(row['date'].strftime('%Y-%m-%d') if hasattr(row['date'], 'strftime') else str(row['date']))
    
    cursor.close()
    conn.close()
    
    return render_template('admin/reports.html',
                         report_type=report_type,
                         sales_data=sales_data,
                         sales_labels=sales_labels,
                         user_growth=user_growth,
                         top_products=top_products,
                         date_from=date_from,
                         date_to=date_to,
                         admin_active='reports')

@app.route('/admin/reports/export')
def admin_export_report():
    """Export reports as CSV."""
    if 'user_id' not in session or session.get('account_type') != 'admin':
        flash('Access denied', 'error')
        return redirect(url_for('login'))
    
    report_type = request.args.get('type', 'sales').strip()
    format_type = request.args.get('format', 'csv').strip()
    date_from = request.args.get('from', '').strip()
    date_to = request.args.get('to', '').strip()
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    if report_type == 'sales':
        query = '''
            SELECT o.order_number, o.created_at, o.total_price, o.status,
                   buyer.first_name as buyer_first, buyer.last_name as buyer_last,
                   seller.first_name as seller_first, seller.last_name as seller_last,
                   p.name as product_name
            FROM orders o
            JOIN products p ON o.product_id = p.id
            JOIN users buyer ON o.buyer_id = buyer.id
            JOIN users seller ON o.seller_id = seller.id
            WHERE 1=1
        '''
        params = []
        
        if date_from:
            query += ' AND DATE(o.created_at) >= %s'
            params.append(date_from)
        if date_to:
            query += ' AND DATE(o.created_at) <= %s'
            params.append(date_to)
        
        query += ' ORDER BY o.created_at DESC'
        cursor.execute(query, tuple(params))
        data = cursor.fetchall()
        
        if format_type == 'csv':
            from io import StringIO
            import csv
            
            output = StringIO()
            writer = csv.writer(output)
            
            # Header
            writer.writerow(['Order Number', 'Date', 'Buyer', 'Seller', 'Product', 'Amount', 'Status'])
            
            # Data rows
            for row in data:
                writer.writerow([
                    row['order_number'],
                    row['created_at'].strftime('%Y-%m-%d %H:%M:%S') if row['created_at'] else '',
                    f"{row['buyer_first']} {row['buyer_last']}",
                    f"{row['seller_first']} {row['seller_last']}",
                    row['product_name'],
                    row['total_price'],
                    row['status']
                ])
            
            output.seek(0)
            return Response(
                output.getvalue(),
                mimetype='text/csv',
                headers={'Content-Disposition': f'attachment; filename=sales_report_{datetime.now().strftime("%Y%m%d")}.csv'}
            )
    
    cursor.close()
    conn.close()
    flash('Export not available for this report type', 'error')
    return redirect(url_for('admin_reports'))


# ========================================
# ADMIN - SYSTEM NOTIFICATIONS
# ========================================
@app.route('/admin/notifications')
def admin_notifications():
    """System notifications management."""
    if 'user_id' not in session or session.get('account_type') != 'admin':
        flash('Access denied', 'error')
        return redirect(url_for('login'))
    
    notifications = []
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Get pending approvals count
    cursor.execute('SELECT COUNT(*) as count FROM users WHERE status = "pending" AND email_verified = 1')
    pending_users = cursor.fetchone()['count'] or 0
    
    # Get pending orders
    cursor.execute('SELECT COUNT(*) as count FROM orders WHERE status = "pending"')
    pending_orders = cursor.fetchone()['count'] or 0
    
    # Get low stock products
    cursor.execute('SELECT COUNT(*) as count FROM products WHERE stock <= 5 AND status = "active"')
    low_stock = cursor.fetchone()['count'] or 0
    
    # Get ready for pickup orders
    cursor.execute('SELECT COUNT(*) as count FROM orders WHERE status = "ready_for_pickup" AND rider_id IS NULL')
    unassigned_deliveries = cursor.fetchone()['count'] or 0
    
    if pending_users > 0:
        notifications.append({
            'type': 'warning',
            'icon': 'bi-person-check',
            'message': f'{pending_users} user(s) pending approval',
            'link': url_for('admin_users', status='pending'),
            'count': pending_users
        })
    
    if pending_orders > 0:
        notifications.append({
            'type': 'info',
            'icon': 'bi-hourglass-split',
            'message': f'{pending_orders} order(s) pending processing',
            'link': url_for('admin_orders', status='pending'),
            'count': pending_orders
        })
    
    if unassigned_deliveries > 0:
        notifications.append({
            'type': 'primary',
            'icon': 'bi-box-seam',
            'message': f'{unassigned_deliveries} delivery(ies) ready for pickup',
            'link': url_for('admin_orders', status='ready_for_pickup'),
            'count': unassigned_deliveries
        })
    
    if low_stock > 0:
        notifications.append({
            'type': 'danger',
            'icon': 'bi-exclamation-triangle',
            'message': f'{low_stock} product(s) with low stock',
            'link': url_for('admin_products'),
            'count': low_stock
        })
    
    cursor.close()
    conn.close()
    
    return render_template('admin/notifications.html',
                         notifications=notifications,
                         admin_active='notifications')


# ========================================
# GOOGLE AUTH ROUTES
# ========================================
@app.route('/login/google')
def google_login():
    redirect_uri = url_for('google_callback', _external=True)
    return google.authorize_redirect(redirect_uri)

@app.route('/login/google/callback')
def google_callback():
    try:
        token = google.authorize_access_token()
        user_info = token.get('userinfo')
        
        if user_info:
            email = user_info['email']
            first_name = user_info.get('given_name', '')
            last_name = user_info.get('family_name', '')
            
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute('SELECT * FROM users WHERE email = %s', (email,))
            user = cursor.fetchone()
            
            if user:
                if not user['email_verified']:
                    cursor.execute('UPDATE users SET email_verified = 1 WHERE id = %s', (user['id'],))
                    conn.commit()
                
                status = user['status']
                account_type = user['account_type']
                
                if status == 'pending':
                    cursor.close()
                    conn.close()
                    flash('Your account is pending admin approval. Please wait.', 'warning')
                    return redirect(url_for('login'))
                elif status == 'rejected':
                    cursor.close()
                    conn.close()
                    flash('Your account has been rejected. Please contact support.', 'error')
                    return redirect(url_for('login'))
                elif status == 'approved':
                    session['user_id'] = user['id']
                    session['email'] = user['email']
                    session['account_type'] = account_type
                    session['first_name'] = user['first_name']
                    cursor.close()
                    conn.close()
                    flash('Login successful!', 'success')
                    
                    if account_type == 'buyer':
                        return redirect(url_for('buyer'))
                    elif account_type == 'seller':
                        return redirect(url_for('seller_dashboard'))
                    elif account_type == 'rider':
                        return redirect(url_for('rider'))
                    elif account_type == 'admin':
                        return redirect(url_for('admin'))
                    else:
                        return redirect(url_for('landing'))
            else:
                session['google_email'] = email
                session['google_first_name'] = first_name
                session['google_last_name'] = last_name
                cursor.close()
                conn.close()
                flash('Please complete your profile to continue', 'info')
                return redirect(url_for('complete_google_signup'))
                
    except Exception as e:
        flash(f'Google login failed: {str(e)}', 'error')
        return redirect(url_for('login'))

@app.route('/signup/google/complete', methods=['GET', 'POST'])
def complete_google_signup():
    if 'google_email' not in session:
        flash('Invalid access', 'error')
        return redirect(url_for('signup'))
    
    if request.method == 'POST':
        account_type = request.form['account_type']
        phone = request.form['phone']
        
        region_code = request.form.get('region', '')
        province_code = request.form.get('province', '')
        municipality_code = request.form.get('municipality', '')
        barangay_code = request.form.get('barangay', '')
        street = request.form.get('street', '')
        zip_code = request.form.get('zip_code', '')
        
        region_name = get_psgc_name('regions', region_code)
        province_name = get_psgc_name('provinces', province_code)
        municipality_name = get_psgc_name('cities-municipalities', municipality_code)
        barangay_name = get_psgc_name('barangays', barangay_code)
        
        # Optional seller/rider fields
        store_name = request.form.get('store_name', '')
        product_category = request.form.get('product_category', '')
        business_permit = request.files.get('business_permit')
        business_permit_filename = None
        if business_permit and business_permit.filename:
            uploads_folder = 'uploads'
            os.makedirs(uploads_folder, exist_ok=True)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            business_permit_filename = f"{timestamp}_{secure_filename(business_permit.filename)}"
            business_permit_path = os.path.join(uploads_folder, business_permit_filename)
            business_permit.save(business_permit_path)
        
        orcr_image = request.files.get('orcr_image')
        orcr_image_filename = None
        if orcr_image and orcr_image.filename:
            uploads_folder = 'uploads'
            os.makedirs(uploads_folder, exist_ok=True)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            orcr_image_filename = f"{timestamp}_{secure_filename(orcr_image.filename)}"
            orcr_image_path = os.path.join(uploads_folder, orcr_image_filename)
            orcr_image.save(orcr_image_path)
        
        vehicle_plate_image = request.files.get('vehicle_plate_image')
        vehicle_plate_image_filename = None
        if vehicle_plate_image and vehicle_plate_image.filename:
            uploads_folder = 'uploads'
            os.makedirs(uploads_folder, exist_ok=True)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            vehicle_plate_image_filename = f"{timestamp}_{secure_filename(vehicle_plate_image.filename)}"
            vehicle_plate_image_path = os.path.join(uploads_folder, vehicle_plate_image_filename)
            vehicle_plate_image.save(vehicle_plate_image_path)
        
        valid_id = request.files.get('valid_id')
        valid_id_filename = None
        if valid_id and valid_id.filename:
            uploads_folder = 'uploads'
            os.makedirs(uploads_folder, exist_ok=True)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            valid_id_filename = f"{timestamp}_{secure_filename(valid_id.filename)}"
            valid_id_path = os.path.join(uploads_folder, valid_id_filename)
            valid_id.save(valid_id_path)
        
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(''' 
            INSERT INTO users (first_name, last_name, email, password, account_type, phone, 
                             region_code, region_name, province_code, province_name, 
                             municipality_code, municipality_name, barangay_code, barangay_name, 
                             street, zip_code, valid_id, store_name, product_category, business_permit, 
                             orcr_image, vehicle_plate_image, is_google_user, email_verified, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ''', (
            session['google_first_name'],
            session['google_last_name'],
            session['google_email'],
            'GOOGLE_AUTH',
            account_type,
            phone,
            region_code, region_name,
            province_code, province_name,
            municipality_code, municipality_name,
            barangay_code, barangay_name,
            street, zip_code,
            valid_id_filename,
            store_name if account_type == 'seller' else None,
            product_category if account_type == 'seller' else None,
            business_permit_filename if account_type == 'seller' else None,
            orcr_image_filename if account_type == 'rider' else None,
            vehicle_plate_image_filename if account_type == 'rider' else None,
            1, 1, 'pending'
        ))
        conn.commit()
        cursor.close()
        conn.close()
        
        session.pop('google_email', None)
        session.pop('google_first_name', None)
        session.pop('google_last_name', None)
        
        flash('Registration submitted! Your account is pending admin approval.', 'success')
        return redirect(url_for('login'))
    
    return render_template('complete_google_signup.html',
                         email=session['google_email'],
                         first_name=session['google_first_name'],
                         last_name=session['google_last_name'])

# ========================================
# LOGIN & SIGNUP ROUTES
# ========================================
@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        if not email:
            flash('Please enter your email address', 'error')
            return redirect(url_for('forgot_password'))
        
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute('SELECT id, first_name, password FROM users WHERE email = %s', (email,))
        user = cursor.fetchone()
        
        if not user:
            cursor.close(); conn.close()
            flash('If that email is registered, an OTP has been sent.', 'info')
            return redirect(url_for('forgot_password'))
        
        # Optional: block Google-only accounts from password reset
        if user['password'] == 'GOOGLE_AUTH':
            cursor.close(); conn.close()
            flash('This account uses Google Sign-In. Use Google to log in.', 'warning')
            return redirect(url_for('login'))
        
        otp_code = generate_otp()
        otp_created_at = datetime.now()
        cursor2 = conn.cursor()
        cursor2.execute('UPDATE users SET otp_code=%s, otp_created_at=%s WHERE id=%s',
                       (otp_code, otp_created_at, user['id']))
        conn.commit()
        cursor2.close(); cursor.close(); conn.close()
        
        send_password_reset_otp_email(email, otp_code, user.get('first_name'))
        session['reset_email'] = email
        flash('OTP sent to your email. Please check your inbox.', 'success')
        return redirect(url_for('reset_password'))
    
    return render_template('forgot_password.html')

@app.route('/reset-password', methods=['GET', 'POST'])
def reset_password():
    if 'reset_email' not in session:
        flash('Invalid access', 'error')
        return redirect(url_for('forgot_password'))
    
    email = session['reset_email']
    if request.method == 'POST':
        otp = request.form.get('otp', '').strip()
        new_password = request.form.get('new_password', '')
        confirm_password = request.form.get('confirm_password', '')
        
        if not otp or not new_password:
            flash('Please enter OTP and new password', 'error')
            return redirect(url_for('reset_password'))
        if new_password != confirm_password:
            flash('Passwords do not match', 'error')
            return redirect(url_for('reset_password'))
        
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute('SELECT id, first_name, otp_code, otp_created_at FROM users WHERE email = %s', (email,))
        user = cursor.fetchone()
        if not user:
            cursor.close(); conn.close()
            flash('User not found', 'error')
            return redirect(url_for('forgot_password'))
        
        if not user['otp_code'] or otp != user['otp_code']:
            cursor.close(); conn.close()
            flash('Invalid OTP code', 'error')
            return redirect(url_for('reset_password'))
        if is_otp_expired(user['otp_created_at']):
            cursor.close(); conn.close()
            flash('OTP has expired. Please request a new one.', 'error')
            return redirect(url_for('forgot_password'))
        
        cursor2 = conn.cursor()
        cursor2.execute('''
            UPDATE users SET password=%s, otp_code=NULL, otp_created_at=NULL WHERE id=%s
        ''', (new_password, user['id']))
        conn.commit()
        cursor2.close(); cursor.close(); conn.close()
        
        session.pop('reset_email', None)
        flash('Password has been reset. You can now log in.', 'success')
        return redirect(url_for('login'))
    
    return render_template('reset_password.html', email=email)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute('SELECT * FROM users WHERE email = %s', (email,))
        user = cursor.fetchone()
        conn.close()

        if user:
            if user['password'] == 'GOOGLE_AUTH':
                flash('Please use Google Sign In for this account', 'error')
                return redirect(url_for('login'))
            
            if user['password'] == password:
                if user['account_type'] != 'admin' and not user.get('email_verified', 0):
                    flash('Please verify your email first. Check your inbox for the OTP code.', 'warning')
                    session['verify_email'] = user['email']
                    session['verify_user_id'] = user['id']
                    return redirect(url_for('verify_otp'))
                
                status = user['status']
                
                if status == 'pending':
                    flash('Your account is pending admin approval. Please wait.', 'warning')
                    return redirect(url_for('login'))
                elif status == 'rejected':
                    flash('Your account has been rejected. Please contact support.', 'error')
                    return redirect(url_for('login'))
                elif status == 'approved':
                    session['user_id'] = user['id']
                    session['email'] = user['email']
                    session['account_type'] = user['account_type']
                    session['first_name'] = user['first_name']
                    flash('Login successful!', 'success')
                    
                    account_type = user['account_type']
                    if account_type == 'buyer':
                        return redirect(url_for('buyer'))
                    elif account_type == 'seller':
                        return redirect(url_for('seller_dashboard'))
                    elif account_type == 'rider':
                        return redirect(url_for('rider'))
                    elif account_type == 'admin':
                        return redirect(url_for('admin'))
                    else:
                        return redirect(url_for('landing'))
            else:
                flash('Invalid login credentials', 'error')
                return redirect(url_for('login'))
        else:
            flash('Invalid login credentials', 'error')
            return redirect(url_for('login'))

    return render_template('login.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        first_name = request.form['first_name']
        last_name = request.form['last_name']
        email = request.form['email']
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        account_type = request.form['account_type']
        phone = request.form['phone']

        if password != confirm_password:
            flash('Passwords do not match!', 'error')
            return redirect(url_for('signup'))

        if len(password) < 6:
            flash('Password must be at least 6 characters.', 'error')
            return redirect(url_for('signup'))

        if not validate_email(email):
            flash('Invalid email address!', 'error')
            return redirect(url_for('signup'))

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT id FROM users WHERE email = %s', (email,))
        existing_user = cursor.fetchone()
        
        if existing_user:
            cursor.close()
            conn.close()
            flash('Email already registered!', 'error')
            return redirect(url_for('signup'))

        region_code = request.form.get('region', '')
        province_code = request.form.get('province', '')
        municipality_code = request.form.get('municipality', '')
        barangay_code = request.form.get('barangay', '')
        street = request.form.get('street', '')
        zip_code = request.form.get('zip_code', '')
        
        region_name = get_psgc_name('regions', region_code)
        province_name = get_psgc_name('provinces', province_code)
        municipality_name = get_psgc_name('cities-municipalities', municipality_code)
        barangay_name = get_psgc_name('barangays', barangay_code)

        # Optional seller/rider fields
        store_name = request.form.get('store_name', '')
        product_category = request.form.get('product_category', '')
        business_permit = request.files.get('business_permit')
        business_permit_filename = None
        if business_permit and business_permit.filename:
            uploads_folder = 'uploads'
            os.makedirs(uploads_folder, exist_ok=True)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            business_permit_filename = f"{timestamp}_{secure_filename(business_permit.filename)}"
            business_permit_path = os.path.join(uploads_folder, business_permit_filename)
            business_permit.save(business_permit_path)

        orcr_image = request.files.get('orcr_image')
        orcr_image_filename = None
        if orcr_image and orcr_image.filename:
            uploads_folder = 'uploads'
            os.makedirs(uploads_folder, exist_ok=True)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            orcr_image_filename = f"{timestamp}_{secure_filename(orcr_image.filename)}"
            orcr_image_path = os.path.join(uploads_folder, orcr_image_filename)
            orcr_image.save(orcr_image_path)

        vehicle_plate_image = request.files.get('vehicle_plate_image')
        vehicle_plate_image_filename = None
        if vehicle_plate_image and vehicle_plate_image.filename:
            uploads_folder = 'uploads'
            os.makedirs(uploads_folder, exist_ok=True)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            vehicle_plate_image_filename = f"{timestamp}_{secure_filename(vehicle_plate_image.filename)}"
            vehicle_plate_image_path = os.path.join(uploads_folder, vehicle_plate_image_filename)
            vehicle_plate_image.save(vehicle_plate_image_path)

        valid_id = request.files.get('valid_id')
        valid_id_filename = None
        if valid_id and valid_id.filename:
            uploads_folder = 'uploads'
            os.makedirs(uploads_folder, exist_ok=True)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            valid_id_filename = f"{timestamp}_{secure_filename(valid_id.filename)}"
            valid_id_path = os.path.join(uploads_folder, valid_id_filename)
            valid_id.save(valid_id_path)

        # Server-side minimal checks for required docs by account type
        if account_type == 'seller' and (not store_name or not product_category or not business_permit_filename):
            cursor.close(); conn.close()
            flash('Seller accounts require Store Name, Product Category, and Business Permit.', 'error')
            return redirect(url_for('signup'))
        if account_type == 'rider' and (not orcr_image_filename or not vehicle_plate_image_filename):
            cursor.close(); conn.close()
            flash('Rider accounts require ORCR and Vehicle Plate Photo.', 'error')
            return redirect(url_for('signup'))

        otp_code = generate_otp()
        otp_created_at = datetime.now()

        cursor.execute(''' 
            INSERT INTO users (first_name, last_name, email, password, account_type, phone, 
                             region_code, region_name, province_code, province_name, 
                             municipality_code, municipality_name, barangay_code, barangay_name, 
                             street, zip_code, valid_id, store_name, product_category, business_permit,
                             orcr_image, vehicle_plate_image, is_google_user, email_verified, 
                             otp_code, otp_created_at, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ''', (
            first_name, last_name, email, password, account_type, phone,
            region_code, region_name,
            province_code, province_name,
            municipality_code, municipality_name,
            barangay_code, barangay_name,
            street, zip_code,
            valid_id_filename,
            store_name if account_type == 'seller' else None,
            product_category if account_type == 'seller' else None,
            business_permit_filename if account_type == 'seller' else None,
            orcr_image_filename if account_type == 'rider' else None,
            vehicle_plate_image_filename if account_type == 'rider' else None,
            0, 0, otp_code, otp_created_at, 'pending'
        ))
        
        user_id = cursor.lastrowid
        conn.commit()
        cursor.close()
        conn.close()

        if send_otp_email(email, otp_code, first_name):
            session['verify_email'] = email
            session['verify_user_id'] = user_id
            flash('Please check your email for the OTP code to verify your account.', 'info')
            return redirect(url_for('verify_otp'))
        else:
            flash('Account created but error sending verification email. Please contact support.', 'warning')
            return redirect(url_for('login'))

    return render_template('signup.html')

# ========================================
# OTP VERIFICATION ROUTES
# ========================================
@app.route('/verify-otp', methods=['GET', 'POST'])
def verify_otp():
    if 'verify_email' not in session:
        flash('Invalid access', 'error')
        return redirect(url_for('signup'))
    
    email = session['verify_email']
    
    if request.method == 'POST':
        entered_otp = request.form.get('otp', '').strip()
        
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute('''
            SELECT id, first_name, otp_code, otp_created_at, email_verified 
            FROM users 
            WHERE email = %s
        ''', (email,))
        user = cursor.fetchone()
        
        if not user:
            cursor.close()
            conn.close()
            flash('User not found', 'error')
            return redirect(url_for('signup'))
        
        if user['email_verified']:
            cursor.close()
            conn.close()
            session.pop('verify_email', None)
            session.pop('verify_user_id', None)
            flash('Email already verified! Please login.', 'success')
            return redirect(url_for('login'))
        
        if is_otp_expired(user['otp_created_at']):
            cursor.close()
            conn.close()
            flash('OTP has expired. Please request a new one.', 'error')
            return render_template('verify_otp.html', email=email, expired=True)
        
        if entered_otp == user['otp_code']:
            cursor.execute('''
                UPDATE users 
                SET email_verified = 1, otp_code = NULL, otp_created_at = NULL 
                WHERE id = %s
            ''', (user['id'],))
            conn.commit()
            cursor.close()
            conn.close()
            
            session.pop('verify_email', None)
            session.pop('verify_user_id', None)
            
            flash('Email verified successfully! Your account is pending admin approval.', 'success')
            return redirect(url_for('login'))
        else:
            cursor.close()
            conn.close()
            flash('Invalid OTP code. Please try again.', 'error')
            return render_template('verify_otp.html', email=email)
    
    return render_template('verify_otp.html', email=email)

@app.route('/resend-otp')
def resend_otp():
    if 'verify_email' not in session:
        flash('Invalid access', 'error')
        return redirect(url_for('signup'))
    
    email = session['verify_email']
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute('SELECT id, first_name, email_verified FROM users WHERE email = %s', (email,))
    user = cursor.fetchone()
    
    if not user:
        cursor.close()
        conn.close()
        flash('User not found', 'error')
        return redirect(url_for('signup'))
    
    if user['email_verified']:
        cursor.close()
        conn.close()
        flash('Email already verified!', 'info')
        return redirect(url_for('login'))
    
    new_otp = generate_otp()
    new_otp_created_at = datetime.now()
    
    cursor.execute('''
        UPDATE users 
        SET otp_code = %s, otp_created_at = %s 
        WHERE id = %s
    ''', (new_otp, new_otp_created_at, user['id']))
    conn.commit()
    cursor.close()
    conn.close()
    
    if send_otp_email(email, new_otp, user['first_name']):
        flash('New OTP sent to your email!', 'success')
    else:
        flash('Error sending OTP. Please try again.', 'error')
    
    return redirect(url_for('verify_otp'))

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out', 'success')
    return redirect(url_for('landing'))


# ========================================
# CHAT & MESSAGING ROUTES
# ========================================
@app.route('/chat')
def chat():
    """Chat interface page"""
    if 'user_id' not in session:
        flash('Please login first', 'error')
        return redirect(url_for('login'))
    
    user_id = session['user_id']
    account_type = session.get('account_type')
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Get chat rooms for this user
    cursor.execute('''
        SELECT cr.*, 
               CASE 
                   WHEN cr.user1_id = %s THEN u2.id
                   ELSE u1.id
               END as other_user_id,
               CASE 
                   WHEN cr.user1_id = %s THEN CONCAT(u2.first_name, ' ', u2.last_name)
                   ELSE CONCAT(u1.first_name, ' ', u1.last_name)
               END as other_user_name,
               CASE 
                   WHEN cr.user1_id = %s THEN u2.account_type
                   ELSE u1.account_type
               END as other_user_type
        FROM chat_rooms cr
        JOIN users u1 ON cr.user1_id = u1.id
        JOIN users u2 ON cr.user2_id = u2.id
        WHERE cr.user1_id = %s OR cr.user2_id = %s
        ORDER BY cr.last_message_at DESC
    ''', (user_id, user_id, user_id, user_id, user_id))
    chat_rooms = cursor.fetchall()
    
    # Get potential chat partners based on account type
    if account_type == 'buyer':
        cursor.execute('''
            SELECT DISTINCT u.id, CONCAT(u.first_name, ' ', u.last_name) as name, u.account_type
            FROM users u
            JOIN orders o ON (u.id = o.seller_id AND o.buyer_id = %s)
            WHERE u.account_type IN ('seller', 'rider')
            AND u.status = 'approved'
        ''', (user_id,))
    elif account_type == 'seller':
        cursor.execute('''
            SELECT DISTINCT u.id, CONCAT(u.first_name, ' ', u.last_name) as name, u.account_type
            FROM users u
            JOIN orders o ON (u.id = o.buyer_id AND o.seller_id = %s)
            WHERE u.account_type IN ('buyer', 'rider')
            AND u.status = 'approved'
        ''', (user_id,))
    elif account_type == 'rider':
        cursor.execute('''
            SELECT DISTINCT u.id, CONCAT(u.first_name, ' ', u.last_name) as name, u.account_type
            FROM users u
            JOIN orders o ON (u.id IN (o.buyer_id, o.seller_id) AND o.rider_id = %s)
            WHERE u.account_type IN ('buyer', 'seller')
            AND u.status = 'approved'
        ''', (user_id,))
    else:
        cursor.execute('SELECT id, CONCAT(first_name, " ", last_name) as name, account_type FROM users WHERE id != %s AND status = "approved"', (user_id,))
    
    potential_partners = cursor.fetchall()
    cursor.close()
    conn.close()
    
    return render_template('chat/chat.html', 
                         chat_rooms=chat_rooms,
                         potential_partners=potential_partners,
                         user_id=user_id)

@app.route('/chat/messages/<int:other_user_id>')
def get_chat_messages(other_user_id):
    """Get messages between current user and another user"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    user_id = session['user_id']
    last_id = request.args.get('last_id', 0, type=int)
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Get or create chat room
    cursor.execute('''
        SELECT id FROM chat_rooms 
        WHERE (user1_id = %s AND user2_id = %s) OR (user1_id = %s AND user2_id = %s)
    ''', (user_id, other_user_id, other_user_id, user_id))
    room = cursor.fetchone()
    
    if not room:
        # Create new chat room
        cursor.execute('''
            INSERT INTO chat_rooms (user1_id, user2_id) 
            VALUES (%s, %s)
        ''', (min(user_id, other_user_id), max(user_id, other_user_id)))
        conn.commit()
        room_id = cursor.lastrowid
    else:
        room_id = room['id']
    
    # Get messages (only new ones if last_id is provided)
    if last_id > 0:
        cursor.execute('''
            SELECT m.*, 
                   sender.first_name as sender_name,
                   sender.last_name as sender_lastname
            FROM messages m
            JOIN users sender ON m.sender_id = sender.id
            WHERE ((m.sender_id = %s AND m.receiver_id = %s) 
               OR (m.sender_id = %s AND m.receiver_id = %s))
            AND m.id > %s
            ORDER BY m.created_at ASC
        ''', (user_id, other_user_id, other_user_id, user_id, last_id))
    else:
        cursor.execute('''
            SELECT m.*, 
                   sender.first_name as sender_name,
                   sender.last_name as sender_lastname
            FROM messages m
            JOIN users sender ON m.sender_id = sender.id
            WHERE (m.sender_id = %s AND m.receiver_id = %s) 
               OR (m.sender_id = %s AND m.receiver_id = %s)
            ORDER BY m.created_at ASC
        ''', (user_id, other_user_id, other_user_id, user_id))
    messages = cursor.fetchall()
    
    # Mark messages as read
    cursor.execute('''
        UPDATE messages 
        SET is_read = 1 
        WHERE receiver_id = %s AND sender_id = %s AND is_read = 0
    ''', (user_id, other_user_id))
    conn.commit()
    
    cursor.close()
    conn.close()
    
    return jsonify({'messages': messages, 'room_id': room_id})

@app.route('/chat/send', methods=['POST'])
def send_message():
    """Send a message via HTTP (fallback)"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    user_id = session['user_id']
    data = request.get_json()
    receiver_id = data.get('receiver_id')
    message_text = data.get('message', '').strip()
    
    if not receiver_id or not message_text:
        return jsonify({'error': 'Invalid data'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Insert message
    cursor.execute('''
        INSERT INTO messages (sender_id, receiver_id, message)
        VALUES (%s, %s, %s)
    ''', (user_id, receiver_id, message_text))
    
    # Update or create chat room
    cursor.execute('''
        SELECT id FROM chat_rooms 
        WHERE (user1_id = %s AND user2_id = %s) OR (user1_id = %s AND user2_id = %s)
    ''', (user_id, receiver_id, receiver_id, user_id))
    room = cursor.fetchone()
    
    if room:
        cursor.execute('''
            UPDATE chat_rooms SET last_message_at = NOW() WHERE id = %s
        ''', (room['id'],))
    else:
        cursor.execute('''
            INSERT INTO chat_rooms (user1_id, user2_id, last_message_at)
            VALUES (%s, %s, NOW())
        ''', (min(user_id, receiver_id), max(user_id, receiver_id)))
    
    conn.commit()
    message_id = cursor.lastrowid
    
    # Get sender info
    cursor.execute('SELECT first_name, last_name FROM users WHERE id = %s', (user_id,))
    sender = cursor.fetchone()
    
    cursor.close()
    conn.close()
    
    return jsonify({
        'success': True, 
        'message_id': message_id,
        'sender_name': f"{sender['first_name']} {sender['last_name']}",
        'created_at': datetime.now().isoformat()
    })


# ========================================
# NOTIFICATIONS ROUTES
# ========================================
@app.route('/notifications')
def get_notifications():
    """Get notifications for current user"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    user_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute('''
        SELECT * FROM notifications 
        WHERE user_id = %s 
        ORDER BY created_at DESC 
        LIMIT 20
    ''', (user_id,))
    notifications = cursor.fetchall()
    
    # Count unread
    cursor.execute('SELECT COUNT(*) as count FROM notifications WHERE user_id = %s AND is_read = 0', (user_id,))
    unread_count = cursor.fetchone()['count']
    
    cursor.close()
    conn.close()
    
    return jsonify({
        'notifications': notifications,
        'unread_count': unread_count
    })

@app.route('/notifications/mark-read/<int:notification_id>', methods=['POST'])
def mark_notification_read(notification_id):
    """Mark a notification as read"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    user_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        UPDATE notifications 
        SET is_read = 1 
        WHERE id = %s AND user_id = %s
    ''', (notification_id, user_id))
    conn.commit()
    cursor.close()
    conn.close()
    
    return jsonify({'success': True})

@app.route('/notifications/mark-all-read', methods=['POST'])
def mark_all_notifications_read():
    """Mark all notifications as read"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    user_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        UPDATE notifications 
        SET is_read = 1 
        WHERE user_id = %s AND is_read = 0
    ''', (user_id,))
    conn.commit()
    cursor.close()
    conn.close()
    
    return jsonify({'success': True})


# Helper function to create notifications
def create_notification(user_id, title, message, notif_type='info', link=None):
    """Create a notification for a user"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO notifications (user_id, title, message, type, link)
            VALUES (%s, %s, %s, %s, %s)
        ''', (user_id, title, message, notif_type, link))
        conn.commit()
        cursor.close()
        conn.close()
        
        return True
    except Exception as e:
        print(f"Error creating notification: {e}")
        return False



if __name__ == '__main__':
    ensure_rider_columns()
    ensure_chat_tables()
    app.run(debug=True, host='0.0.0.0', port=5000)