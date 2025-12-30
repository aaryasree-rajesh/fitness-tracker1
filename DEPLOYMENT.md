# Deployment Guide

This guide explains how to deploy the Expense Tracker application online.

## Deploying to Heroku

1. Create a Heroku account at https://heroku.com
2. Install the Heroku CLI
3. Login to Heroku CLI: `heroku login`
4. Create a new Heroku app: `heroku create your-app-name`
5. Add the PostgreSQL addon: `heroku addons:create heroku-postgresql:hobby-dev`
6. Set environment variables:
   ```
   heroku config:set FLASK_APP=wsgi.py
   heroku config:set FLASK_ENV=production
   ```
7. Deploy your code: `git push heroku main`

## Deploying to PythonAnywhere

1. Create an account at https://pythonanywhere.com
2. Upload your code files
3. Create a virtual environment and install dependencies:
   ```
   mkvirtualenv expense_tracker --python=python3
   pip install -r requirements.txt
   ```
4. Configure the web app to use your wsgi.py file

## Deploying to AWS Elastic Beanstalk

1. Install EB CLI: `pip install awsebcli`
2. Initialize your app: `eb init`
3. Create an environment: `eb create expense-tracker-env`
4. Deploy: `eb deploy`

## Deploying to Google Cloud Platform

1. Create a Google Cloud account
2. Install Google Cloud SDK
3. Create an App Engine application
4. Deploy using: `gcloud app deploy`

## Environment Variables

For production deployment, you may need to set these environment variables:

- `DATABASE_URL`: URL for your production database
- `SECRET_KEY`: A secure secret key for sessions
- `GOOGLE_SHEETS_CREDENTIALS`: Path to Google Sheets credentials file

## Database Migration Notes

The application currently uses SQLite for local development. For production deployment, you may want to switch to PostgreSQL or MySQL. The SQLAlchemy integration can be updated to support multiple database backends.

## Google Sheets Integration

For production deployment with Google Sheets integration:
1. Create a Google Cloud project
2. Enable Google Sheets and Google Drive APIs
3. Create service account credentials
4. Store the credentials.json file securely
5. Set the appropriate environment variable to point to the credentials file