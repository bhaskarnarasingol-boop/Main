import os
import json
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "supersecretkey")
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///quiz.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
QUIZ_TIME_MINUTES = 10

# Database Models
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default='user')

class Question(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.String(500), nullable=False)
    options = db.Column(db.String(500), nullable=False)
    answer = db.Column(db.String(200), nullable=False)

class Result(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), nullable=False)
    score = db.Column(db.Integer, nullable=False)
    total = db.Column(db.Integer, nullable=False)
    answers = db.Column(db.String(2000), nullable=False)
    taken_at = db.Column(db.DateTime, default=datetime.utcnow)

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
    with app.app_context():
        db.create_all()
        
        # Create admin user if doesn't exist
        if User.query.filter_by(username='admin', role='admin').first() is None:
            admin = User(username='admin', password=generate_password_hash('admin123'), role='admin')
            db.session.add(admin)
            db.session.commit()
        
        # Create questions if don't exist
        if Question.query.first() is None:
            for q in QUESTION_DATA:
                question = Question(
                    text=q['text'],
                    options=json.dumps(q['options']),
                    answer=q['answer']
                )
                db.session.add(question)
            db.session.commit()

@app.route('/', methods=['GET', 'POST'])
def home():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password'].strip()
        action = request.form.get('action')
        login_role = request.form.get('login_role', 'user')

        if action == 'register':
            if User.query.filter_by(username=username).first():
                flash('Username already exists. Choose another.', 'error')
            else:
                user = User(username=username, password=generate_password_hash(password), role='user')
                db.session.add(user)
                db.session.commit()
                flash('Registration successful. Please log in.', 'success')
                return redirect(url_for('home'))

        elif action == 'login':
            user = User.query.filter_by(username=username, role=login_role).first()
            if user and check_password_hash(user.password, password):
                session['username'] = username
                session['role'] = login_role
                return redirect(url_for('home'))
            flash('Invalid credentials.', 'error')

    if 'username' not in session:
        return render_template('login.html')

    if session.get('role') == 'admin':
        question_count = Question.query.count()
        user_count = User.query.filter_by(role='user').count()
        latest_results = Result.query.order_by(Result.taken_at.desc()).limit(5).all()
        return render_template('dashboard.html', role='admin', question_count=question_count, user_count=user_count, latest_results=latest_results, quiz_time_minutes=QUIZ_TIME_MINUTES)

    last_result = Result.query.filter_by(username=session['username']).order_by(Result.taken_at.desc()).first()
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
        return redirect(url_for('home'))

    questions = Question.query.all()
    question_list = [{'_id': q.id, 'text': q.text, 'options': json.loads(q.options)} for q in questions]
    return render_template('quiz.html', questions=question_list)

@app.route('/submit_quiz', methods=['POST'])
@app.route('/submit', methods=['POST'])
def submit_quiz():
    if 'username' not in session or session.get('role') != 'user':
        return redirect(url_for('home'))

    questions = Question.query.all()
    score = 0
    total = len(questions)
    answers = []

    for q in questions:
        field_name = f'question_{q.id}'
        user_answer = request.form.get(field_name)
        is_correct = user_answer == q.answer
        if is_correct:
            score += 1

        answers.append({
            'question': q.text,
            'selected': user_answer or 'No answer',
            'correct': q.answer,
            'is_correct': is_correct
        })

    result = Result(
        username=session['username'],
        score=score,
        total=total,
        answers=json.dumps(answers),
        taken_at=datetime.utcnow()
    )
    db.session.add(result)
    db.session.commit()

    return render_template('result.html', score=score, total=total, answers=answers)

@app.route('/admin')
def admin_dashboard():
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('home'))

    question_count = Question.query.count()
    user_count = User.query.filter_by(role='user').count()
    latest_results = Result.query.order_by(Result.taken_at.desc()).limit(5).all()
    return render_template('admin.html', question_count=question_count, user_count=user_count, latest_results=latest_results, quiz_time_minutes=QUIZ_TIME_MINUTES)


@app.route('/admin/set_time', methods=['POST'])
def set_quiz_time():
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('home'))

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
        return redirect(url_for('home'))

    questions = Question.query.all()
    return render_template('admin_questions.html', questions=questions)

@app.route('/admin/questions/edit/<int:question_id>', methods=['GET', 'POST'])
def edit_question(question_id):
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('home'))

    question = Question.query.get_or_404(question_id)

    if request.method == 'POST':
        question.text = request.form['text']
        question.options = json.dumps([request.form.get(f'option{i}') for i in range(1, 5)])
        question.answer = request.form['answer']
        db.session.commit()
        flash('Question updated.', 'success')
        return redirect(url_for('admin_questions'))

    options = json.loads(question.options)
    return render_template('admin_edit_question.html', question=question, options=options, action='Edit')

@app.route('/admin/questions/add', methods=['GET', 'POST'])
def add_question():
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('home'))

    if request.method == 'POST':
        question = Question(
            text=request.form['text'],
            options=json.dumps([request.form.get(f'option{i}') for i in range(1, 5)]),
            answer=request.form['answer']
        )
        db.session.add(question)
        db.session.commit()
        flash('Question added.', 'success')
        return redirect(url_for('admin_questions'))

    return render_template('admin_edit_question.html', question=None, options=[], action='Add')

@app.route('/admin/questions/delete/<int:question_id>', methods=['POST'])
def delete_question(question_id):
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('home'))

    question = Question.query.get_or_404(question_id)
    db.session.delete(question)
    db.session.commit()
    flash('Question deleted.', 'success')
    return redirect(url_for('admin_questions'))

if __name__ == '__main__':
    init_db()
    app.run(debug=True, host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
