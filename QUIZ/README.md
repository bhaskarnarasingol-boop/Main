# Quiz App

A small Python quiz application with MongoDB backend and HTML/CSS frontend.

## Features
- User login, register, and logout
- Admin login and question management
- 10 quiz questions
- Last result tracking for each user
- MongoDB persistence

## Setup
1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Run MongoDB locally or set `MONGO_URI`.
3. Start the app:
   ```bash
   python app.py
   ```
4. Open `http://127.0.0.1:5000` in your browser.

## Default admin account
- username: `admin`
- password: `admin123`

## Notes
- Use the admin dashboard to add or edit questions.
- User registration is available on the login page.
