from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify, send_file
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import os
import json
import secrets
from datetime import datetime
import gspread
from google.oauth2.service_account import Credentials

app = Flask(__name__)
app.secret_key = secrets.token_hex(16)  # Generate a random secret key
from datetime import timedelta
app.permanent_session_lifetime = timedelta(hours=1)  # Default session timeout

# Database setup
import os
DATABASE = os.environ.get('DB_PATH', 'expense_tracker.db')

def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    
    # Create users table
    conn.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            user_type TEXT DEFAULT 'general', -- 'student' or 'working' or 'general'
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Create transactions table
    conn.execute('''
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            type TEXT NOT NULL, -- 'income' or 'expense'
            date TEXT NOT NULL,
            category TEXT,
            source TEXT, -- for income
            amount REAL NOT NULL,
            description TEXT,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    
    # Create admin user if not exists
    admin_exists = conn.execute('SELECT id FROM users WHERE email = ?', ('admin@expense.com',)).fetchone()
    if not admin_exists:
        hashed_password = generate_password_hash('admin123', method='pbkdf2:sha256')
        conn.execute('INSERT INTO users (name, email, password) VALUES (?, ?, ?)',
                    ('Admin', 'admin@expense.com', hashed_password))
        conn.commit()  # Commit the admin user insertion
    
    conn.commit()
    conn.close()

@app.before_request
def load_logged_in_user():
    if 'user_id' in session:
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE id = ?', (session['user_id'],)).fetchone()
        conn.close()
        if user:
            # Store only essential user data to avoid serialization issues
            session['user'] = {
                'id': user['id'],
                'name': user['name'],
                'email': user['email'],
                'user_type': user['user_type']
            }
        else:
            # If user doesn't exist in DB, clear session
            session.pop('user_id', None)
            session['user'] = None
    else:
        session['user'] = None

@app.route('/')
def index():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    return redirect(url_for('dashboard'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        remember = 'remember' in request.form
        
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE email = ?', (email,)).fetchone()
        conn.close()
        
        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['user'] = {
                'id': user['id'],
                'name': user['name'],
                'email': user['email'],
                'user_type': user['user_type']
            }
            
            # Set session timeout based on remember me option
            if remember:
                # Extend session lifetime for "remember me"
                from datetime import timedelta
                app.permanent_session_lifetime = timedelta(days=30)  # 30 days
                session.permanent = True
            else:
                # Default session lifetime
                from datetime import timedelta
                app.permanent_session_lifetime = timedelta(hours=1)  # 1 hour
                session.permanent = False
            
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        user_type = request.form.get('user_type', 'general')
        
        # Validate password has alphanumeric characters
        has_letter = any(c.isalpha() for c in password)
        has_number = any(c.isdigit() for c in password)
        
        if not (has_letter and has_number):
            flash('Password must contain both letters and numbers')
            return render_template('register.html')
        
        # Validate email format
        import re
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_pattern, email):
            flash('Please enter a valid email address')
            return render_template('register.html')
        
        hashed_password = generate_password_hash(password, method='pbkdf2:sha256')
        
        conn = get_db_connection()
        try:
            conn.execute('INSERT INTO users (name, email, password, user_type) VALUES (?, ?, ?, ?)',
                        (name, email, hashed_password, user_type))
            conn.commit()
            flash('Registration successful! Please login.')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Email already exists')
        finally:
            conn.close()
    
    return render_template('register.html')

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user_id = session['user_id']
    conn = get_db_connection()
    
    # Calculate financial summary
    total_income = conn.execute('''
        SELECT COALESCE(SUM(amount), 0) as total 
        FROM transactions 
        WHERE user_id = ? AND type = 'income'
    ''', (user_id,)).fetchone()['total']
    
    total_expense = conn.execute('''
        SELECT COALESCE(SUM(amount), 0) as total 
        FROM transactions 
        WHERE user_id = ? AND type = 'expense'
    ''', (user_id,)).fetchone()['total']
    
    balance = total_income - total_expense
    
    # Check if expenses exceed income and show warning
    if total_expense > total_income and total_income > 0:
        flash('Warning: Your expenses exceed your income! Please review your spending.', 'warning')
    
    # Get recent transactions
    recent_transactions = conn.execute('''
        SELECT * FROM transactions 
        WHERE user_id = ? 
        ORDER BY date DESC, id DESC 
        LIMIT 5
    ''', (user_id,)).fetchall()
    
    conn.close()
    
    return render_template('dashboard.html', 
                          total_income=total_income, 
                          total_expense=total_expense, 
                          balance=balance,
                          recent_transactions=recent_transactions)

@app.route('/add_income', methods=['GET', 'POST'])
def add_income():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        date = request.form['date']
        source = request.form['source']
        amount = float(request.form['amount'])
        description = request.form.get('description', '')
        
        conn = get_db_connection()
        conn.execute('''
            INSERT INTO transactions (user_id, type, date, source, amount, description)
            VALUES (?, 'income', ?, ?, ?, ?)
        ''', (session['user_id'], date, source, amount, description))
        conn.commit()
        conn.close()
        
        flash('Income added successfully!')
        return redirect(url_for('dashboard'))
    
    return render_template('add_income.html')

@app.route('/add_expense', methods=['GET', 'POST'])
def add_expense():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        date = request.form['date']
        category = request.form['category']
        amount = float(request.form['amount'])
        notes = request.form.get('notes', '')
        
        conn = get_db_connection()
        conn.execute('''
            INSERT INTO transactions (user_id, type, date, category, amount, description)
            VALUES (?, 'expense', ?, ?, ?, ?)
        ''', (session['user_id'], date, category, amount, notes))
        conn.commit()
        conn.close()
        
        flash('Expense added successfully!')
        return redirect(url_for('dashboard'))
    
    return render_template('add_expense.html')

@app.route('/transactions')
def transactions():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user_id = session['user_id']
    conn = get_db_connection()
    
    # Get filter parameters
    date_filter = request.args.get('date_filter')
    category_filter = request.args.get('category_filter')
    type_filter = request.args.get('type_filter')
    
    # Build query with filters
    query = 'SELECT * FROM transactions WHERE user_id = ?'
    params = [user_id]
    
    if date_filter:
        query += ' AND date = ?'
        params.append(date_filter)
    
    if category_filter and category_filter != 'all':
        query += ' AND category = ?'
        params.append(category_filter)
    
    if type_filter and type_filter != 'all':
        query += ' AND type = ?'
        params.append(type_filter)
    
    query += ' ORDER BY date DESC, id DESC'
    
    transactions_list = conn.execute(query, params).fetchall()
    conn.close()
    
    return render_template('transactions.html', transactions=transactions_list)

@app.route('/edit_transaction/<int:transaction_id>', methods=['GET', 'POST'])
def edit_transaction(transaction_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    
    # Get the transaction to edit
    transaction = conn.execute('''
        SELECT * FROM transactions 
        WHERE id = ? AND user_id = ?
    ''', (transaction_id, session['user_id'])).fetchone()
    
    if not transaction:
        conn.close()
        flash('Transaction not found')
        return redirect(url_for('transactions'))
    
    if request.method == 'POST':
        date = request.form['date']
        if transaction['type'] == 'income':
            source = request.form['source']
            amount = float(request.form['amount'])
            description = request.form.get('description', '')
            
            conn.execute('''
                UPDATE transactions 
                SET date = ?, source = ?, amount = ?, description = ?
                WHERE id = ? AND user_id = ?
            ''', (date, source, amount, description, transaction_id, session['user_id']))
        else:  # expense
            category = request.form['category']
            amount = float(request.form['amount'])
            description = request.form.get('notes', '')
            
            conn.execute('''
                UPDATE transactions 
                SET date = ?, category = ?, amount = ?, description = ?
                WHERE id = ? AND user_id = ?
            ''', (date, category, amount, description, transaction_id, session['user_id']))
        
        conn.commit()
        conn.close()
        
        flash('Transaction updated successfully!')
        return redirect(url_for('transactions'))
    
    conn.close()
    return render_template('edit_transaction.html', transaction=transaction)

@app.route('/delete_transaction/<int:transaction_id>', methods=['POST'])
def delete_transaction(transaction_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    conn.execute('DELETE FROM transactions WHERE id = ? AND user_id = ?', 
                 (transaction_id, session['user_id']))
    conn.commit()
    conn.close()
    
    flash('Transaction deleted successfully!')
    return redirect(url_for('transactions'))

@app.route('/export_to_sheets')
def export_to_sheets():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    try:
        # Get user's transactions
        user_id = session['user_id']
        conn = get_db_connection()
        transactions = conn.execute('''
            SELECT * FROM transactions 
            WHERE user_id = ? 
            ORDER BY date DESC, id DESC
        ''', (user_id,)).fetchall()
        conn.close()
        
        # Prepare data for export
        sheet_data = [['Date', 'Type', 'Category/Source', 'Description', 'Amount']]
        for transaction in transactions:
            if transaction['type'] == 'income':
                category_source = transaction['source'] or 'N/A'
            else:
                category_source = transaction['category'] or 'N/A'
            
            sheet_data.append([
                transaction['date'],
                transaction['type'].capitalize(),
                category_source,
                transaction['description'] or 'N/A',
                transaction['amount']
            ])
        
        # Check if credentials file exists before attempting to connect
        import os
        credentials_path = 'credentials.json'  # This file needs to be set up separately
        if os.path.exists(credentials_path):
            # Connect to Google Sheets
            scope = [
                "https://www.googleapis.com/auth/spreadsheets",
                "https://www.googleapis.com/auth/drive"
            ]
            creds = Credentials.from_service_account_file(credentials_path, scopes=scope)
            client = gspread.authorize(creds)
            
            # Open or create a spreadsheet
            import time
            spreadsheet_name = f"ExpenseTracker_{session['user']['name']}_{int(time.time())}"
            spreadsheet = client.create(spreadsheet_name)
            
            # Share the spreadsheet with the user's email (optional)
            # spreadsheet.share(session['user']['email'], perm_type='user', role='writer')
            
            # Get the first worksheet
            worksheet = spreadsheet.sheet1
            
            # Update the worksheet with transaction data
            worksheet.append_rows(sheet_data)
            
            # Add formulas for summary
            row_count = len(sheet_data) + 1
            worksheet.update(f'A{row_count + 2}:E{row_count + 2}', [['TOTAL INCOME', '', '', '', f'=SUMIF(B:B,"Income",E:E)']])
            worksheet.update(f'A{row_count + 3}:E{row_count + 3}', [['TOTAL EXPENSE', '', '', '', f'=SUMIF(B:B,"Expense",E:E)']])
            worksheet.update(f'A{row_count + 4}:E{row_count + 4}', [['NET TOTAL', '', '', '', f'=A{row_count + 2}+A{row_count + 3}']])
            
            # Store the spreadsheet URL in session to provide access link
            session['last_export_url'] = spreadsheet.url
            flash(f'Data exported to Google Sheets successfully! <a href="{spreadsheet.url}" target="_blank">Click here to view your spreadsheet</a>')
        else:
            # If credentials file doesn't exist, create a sample CSV file instead
            import csv
            import os
            from datetime import datetime
            
            filename = f"expense_data_{session['user']['name']}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            filepath = os.path.join('static', 'exports', filename)
            
            # Create exports directory if it doesn't exist
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            
            with open(filepath, 'w', newline='', encoding='utf-8-sig') as csvfile:
                writer = csv.writer(csvfile, quoting=csv.QUOTE_MINIMAL)
                writer.writerows(sheet_data)
            
            # Store the file path in session to provide download link
            session['last_csv_file'] = filename
            flash(f'Data exported successfully! <a href="/download_csv/{filename}" target="_blank">Click here to download your CSV file</a> (Note: Google Sheets integration requires credentials.json file)')
        
    except Exception as e:
        flash(f'Error exporting to Google Sheets: {str(e)}')
    
    return redirect(url_for('dashboard'))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/admin', methods=['GET', 'POST'])
def admin():
    if 'user_id' not in session or session['user']['email'] != 'admin@expense.com':
        flash('Access denied')
        return redirect(url_for('dashboard'))
    
    conn = get_db_connection()
    
    if request.method == 'POST':
        # Handle admin actions
        action = request.form.get('action')
        if action == 'delete_user':
            user_id = request.form.get('user_id')
            conn.execute('DELETE FROM users WHERE id = ?', (user_id,))
            conn.execute('DELETE FROM transactions WHERE user_id = ?', (user_id,))
            conn.commit()
            flash('User deleted successfully')
        elif action == 'delete_transaction':
            transaction_id = request.form.get('transaction_id')
            conn.execute('DELETE FROM transactions WHERE id = ?', (transaction_id,))
            conn.commit()
            flash('Transaction deleted successfully')
    
    # Get all users and transactions
    users = conn.execute('SELECT * FROM users').fetchall()
    all_transactions = conn.execute('''
        SELECT t.*, u.name as user_name 
        FROM transactions t 
        JOIN users u ON t.user_id = u.id 
        ORDER BY t.date DESC, t.id DESC
    ''').fetchall()
    
    conn.close()
    
    return render_template('admin.html', users=users, all_transactions=all_transactions)

@app.route('/download_csv/<filename>')
def download_csv(filename):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    import os
    
    # Security check: ensure the filename only contains allowed characters
    import re
    if not re.match(r'^[\w\-]+\.csv$', filename):
        return 'Invalid filename', 400
    
    filepath = os.path.join('static', 'exports', filename)
    
    # Check if file exists
    if not os.path.exists(filepath):
        return 'File not found', 404
    
    # Verify that the user has permission to download this file
    # (In a real app, you might want to check if the filename contains the user's info)
    
    return send_file(filepath, as_attachment=True, download_name=filename)

if __name__ == '__main__':
    # Only initialize database if it doesn't exist
    import os
    if not os.path.exists(DATABASE):
        init_db()
    else:
        # Just ensure tables exist
        conn = get_db_connection()
        # Create tables if they don't exist
        conn.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                user_type TEXT DEFAULT 'general', -- 'student' or 'working' or 'general'
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Check if user_type column exists, if not add it
        try:
            conn.execute("ALTER TABLE users ADD COLUMN user_type TEXT DEFAULT 'general'")
        except sqlite3.OperationalError:
            # Column already exists
            pass
        
        conn.execute('''
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                type TEXT NOT NULL, -- 'income' or 'expense'
                date TEXT NOT NULL,
                category TEXT,
                source TEXT, -- for income
                amount REAL NOT NULL,
                description TEXT,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        ''')
        
        # Create admin user if not exists
        admin_exists = conn.execute('SELECT id FROM users WHERE email = ?', ('admin@expense.com',)).fetchone()
        if not admin_exists:
            from werkzeug.security import generate_password_hash
            hashed_password = generate_password_hash('admin123', method='pbkdf2:sha256')
            conn.execute('INSERT INTO users (name, email, password) VALUES (?, ?, ?)',
                        ('Admin', 'admin@expense.com', hashed_password))
            conn.commit()
        conn.close()
    
    # For production deployment, you may want to use a proper WSGI server like Gunicorn
    # For local development, we run on localhost
    import os
    # Use environment PORT if available, otherwise default to 5000
    port = int(os.environ.get('PORT', 5000))
    if os.environ.get('PRODUCTION'):
        app.run(host='0.0.0.0', port=port, debug=False)
    else:
        app.run(host='127.0.0.1', port=port, debug=True)