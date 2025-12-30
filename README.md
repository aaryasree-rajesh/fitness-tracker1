# Expense Tracker Application

A comprehensive expense tracking application built with Flask, SQLite, and integrated with Google Sheets for reporting.

## Features

- User registration and authentication
- Income and expense tracking
- Dashboard with financial summaries
- Transaction filtering and management
- Data export to Google Sheets
- Monthly summaries and charts
- Admin panel for user management

## Technology Stack

- **Frontend**: HTML, CSS, JavaScript, Bootstrap
- **Backend**: Python Flask
- **Database**: SQLite
- **Charts**: Chart.js
- **Reporting**: Google Sheets API

## Color Palette

- Primary: #9CAB84
- Secondary: #C5D89D
- Background: #F6F0D7

## Setup Instructions

1. Clone the repository
2. Install dependencies: `pip install -r requirements.txt`
3. Run the application: `python app.py`
4. Access the application at http://127.0.0.1:5000

## Default Admin Credentials

- Email: admin@expense.com
- Password: admin123

## Usage

1. Register a new account or login with existing credentials
2. Add income and expenses using the forms
3. View transactions and filter by date, category, or type
4. View monthly summaries and charts on the dashboard
5. Export data to Google Sheets for reporting

## Google Sheets Integration

The application includes integration with Google Sheets for data export. To use this feature:

1. Set up Google Sheets API credentials
2. Configure the credentials in the application
3. Use the export feature from the dashboard

## Admin Panel

The admin panel provides tools for:
- Managing user accounts
- Viewing all transactions
- Deleting users or transactions

Access the admin panel by logging in with admin credentials.