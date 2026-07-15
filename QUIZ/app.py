import os
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_pymongo import PyMongo
from werkzeug.security import generate_password_hash, check_password_hash
from bson.objectid import ObjectId

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "supersecretkey")
app.config["MONGO_URI"] = os.environ.get("MONGO_URI", "mongodb://localhost:27017/quizdb")

mongo = PyMongo(app)
QUIZ_TIME_MINUTES = 10

QUESTION_DATA = [
    {
        "text": "What is the correct file extension for Python files?",
        "options": [".py", ".pt", ".pyt", ".px"],
        "answer": ".py"
    },
    {
        "text": "Which keyword is used to define a function in Python?",
        "options": ["func", "def", "function", "define"],
        "answer": "def"
    },
    {
        "text": "How do you start a comment in Python?",
        "options": ["//", "#", "/*", "**"],
        "answer": "#"
    },
    {
        "text": "Which of these is a Python data type?",
        "options": ["integer", "string", "list", "all of the above"],
        "answer": "all of the above"
    },
    {
        "text": "What does the len() function do?",
        "options": ["Returns the number of items", "Changes text to lowercase", "Creates a new list", "Starts a loop"],
        "answer": "Returns the number of items"
    },
    {
        "text": "Which of the following is used to create a list?",
        "options": ["{}", "[]", "()", "<>"],
        "answer": "[]"
    },
    {
        "text": "How do you import a module in Python?",
        "options": ["include math", "using math", "import math", "require math"],
        "answer": "import math"
    },
    {
        "text": "What is the output type of input() in Python?",
        "options": ["int", "str", "float", "bool"],
        "answer": "str"
    },
    {
        "text": "Which statement is used to handle exceptions?",
        "options": ["try/except", "if/else", "for/while", "switch/case"],
        "answer": "try/except"
    },
    {
        "text": "What does the // operator do in Python?",
        "options": ["Floating-point division", "Integer division", "String concatenation", "List repetition"],
        "answer": "Integer division"
    }
]


def init_db():
    users = mongo.db.users
    questions = mongo.db.questions

    if users.count_documents({"role": "admin"}) == 0:
        users.insert_one({
            "username": "admin",
            "password": generate_password_hash("admin123"),
            "role": "admin"
        })

    if questions.count_documents({}) == 0:
        questions.insert_many(QUESTION_DATA)


@app.route('/', methods=['GET', 'POST'])
def home():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password'].strip()
        action = request.form.get('action')
        login_role = request.form.get('login_role', 'user')
        users = mongo.db.users

        if action == 'register':
            if users.find_one({'username': username}):
                flash('Username already exists. Choose another.', 'error')
            else:
                users.insert_one({
                    'username': username,
                    'password': generate_password_hash(password),
                    'role': 'user'
                })
                flash('Registration successful. Please log in.', 'success')
                return redirect(url_for('home'))

        elif action == 'login':
            user = users.find_one({'username': username, 'role': login_role})
            if user and check_password_hash(user['password'], password):
                session['username'] = username
                session['role'] = login_role
                return redirect(url_for('home'))
            flash('Invalid credentials.', 'error')

    if 'username' not in session:
        return render_template('login.html')

    if session.get('role') == 'admin':
        question_count = mongo.db.questions.count_documents({})
        user_count = mongo.db.users.count_documents({'role': 'user'})
        latest_results = list(mongo.db.results.find().sort('taken_at', -1).limit(5))
        return render_template('dashboard.html', role='admin', question_count=question_count, user_count=user_count, latest_results=latest_results, quiz_time_minutes=QUIZ_TIME_MINUTES)

    last_result = mongo.db.results.find_one({'username': session['username']}, sort=[('taken_at', -1)])
    return render_template('dashboard.html', role='user', username=session['username'], last_result=last_result)


@app.route('/login')
def login_redirect():
    return redirect(url_for('home'))


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))


@app.route('/admin/login')
def admin_login_redirect():
    return redirect(url_for('home'))


@app.route('/admin/logout')
def admin_logout():
    session.clear()
    return redirect(url_for('home'))


@app.route('/quiz', methods=['GET'])
def quiz():
    if 'username' not in session or session.get('role') != 'user':
        return redirect(url_for('login'))

    question_list = list(mongo.db.questions.find().limit(10))
    return render_template('quiz.html', questions=question_list)


@app.route('/submit_quiz', methods=['POST'])
@app.route('/submit', methods=['POST'])
def submit_quiz():
    if 'username' not in session or session.get('role') != 'user':
        return redirect(url_for('login'))

    score = 0
    total = 0
    answers = []

    for key, value in request.form.items():
        if key.startswith('question_'):
            total += 1
            question_id = ObjectId(key.split('_', 1)[1])
            question = mongo.db.questions.find_one({'_id': question_id})
            selected = value
            correct = question['answer'] if question else None
            is_correct = selected == correct
            if is_correct:
                score += 1
            answers.append({'question': question['text'] if question else 'Unknown', 'selected': selected, 'correct': correct, 'is_correct': is_correct})

    result = {
        'username': session['username'],
        'score': score,
        'total': total,
        'answers': answers,
        'taken_at': datetime.utcnow()
    }
    mongo.db.results.insert_one(result)
    return render_template('result.html', score=score, total=total, answers=answers)


@app.route('/admin')
def admin_dashboard():
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('admin_login'))

    question_count = mongo.db.questions.count_documents({})
    user_count = mongo.db.users.count_documents({'role': 'user'})
    latest_results = list(mongo.db.results.find().sort('taken_at', -1).limit(5))
    return render_template('admin.html', question_count=question_count, user_count=user_count, latest_results=latest_results, quiz_time_minutes=QUIZ_TIME_MINUTES)


@app.route('/admin/set_time', methods=['POST'])
def set_quiz_time():
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('admin_login'))

    minutes = request.form.get('minutes', '').strip()
    try:
        quiz_time = int(minutes)
        if quiz_time < 1:
            raise ValueError
    except ValueError:
        flash('Please enter a valid number of minutes.', 'error')
        return redirect(url_for('admin_dashboard'))

    global QUIZ_TIME_MINUTES
    QUIZ_TIME_MINUTES = quiz_time
    flash(f'Quiz time set to {quiz_time} minutes.', 'success')
    return redirect(url_for('admin_dashboard'))


@app.route('/admin/questions')
def admin_questions():
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('admin_login'))

    questions = list(mongo.db.questions.find())
    return render_template('admin_questions.html', questions=questions)


@app.route('/admin/questions/add', methods=['GET', 'POST'])
def add_question():
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('admin_login'))

    if request.method == 'POST':
        text = request.form['text'].strip()
        options = [request.form[f'option{i}'].strip() for i in range(1, 5)]
        answer = request.form['answer'].strip()
        mongo.db.questions.insert_one({
            'text': text,
            'options': options,
            'answer': answer
        })
        flash('Question added successfully.', 'success')
        return redirect(url_for('admin_questions'))

    return render_template('admin_edit_question.html', action='Add', question=None, options=[])


@app.route('/admin/questions/edit/<question_id>', methods=['GET', 'POST'])
def edit_question(question_id):
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('admin_login'))

    question = mongo.db.questions.find_one({'_id': ObjectId(question_id)})
    if not question:
        flash('Question not found.', 'error')
        return redirect(url_for('admin_questions'))

    if request.method == 'POST':
        text = request.form['text'].strip()
        options = [request.form[f'option{i}'].strip() for i in range(1, 5)]
        answer = request.form['answer'].strip()
        mongo.db.questions.update_one({'_id': ObjectId(question_id)}, {'$set': {'text': text, 'options': options, 'answer': answer}})
        flash('Question updated successfully.', 'success')
        return redirect(url_for('admin_questions'))

    options = question.get('options', [])
    return render_template('admin_edit_question.html', action='Edit', question=question, options=options)


@app.route('/admin/questions/delete/<question_id>', methods=['POST'])
def delete_question(question_id):
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('admin_login'))

    mongo.db.questions.delete_one({'_id': ObjectId(question_id)})
    flash('Question deleted.', 'success')
    return redirect(url_for('admin_questions'))


if __name__ == '__main__':
    init_db()
    app.run(debug=True)
