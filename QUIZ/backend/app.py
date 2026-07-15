import os
import json
from datetime import datetime
from flask import Flask, jsonify, request
from werkzeug.security import generate_password_hash, check_password_hash
from flask_cors import CORS

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "supersecretkey")
CORS(app, supports_credentials=True)

DB_FILE = "/tmp/quizdb.json"
TOKENS = {}  # Simple token store: {token: {username, role}}

QUESTION_DATA = [
    {"id": "1", "text": "What is the output of: print(\"hi\")", "options": ["hi", "\"hi\"", "print(hi)", "None"], "answer": "hi"},
    {"id": "2", "text": "What is the output of: print(2 + 3)", "options": ["23", "5", "2+3", "None"], "answer": "5"},
    {"id": "3", "text": "Which keyword defines a function?", "options": ["func", "def", "function", "fun"], "answer": "def"},
    {"id": "4", "text": "How do you write a single-line comment?", "options": ["// comment", "# comment", "/* comment */", "-- comment"], "answer": "# comment"},
    {"id": "5", "text": "What is the type of [1, 2, 3]?", "options": ["tuple", "list", "dict", "set"], "answer": "list"},
    {"id": "6", "text": "What does len(\"abc\") return?", "options": ["2", "3", "\"abc\"", "None"], "answer": "3"},
    {"id": "7", "text": "Which operator is used for integer division?", "options": ["/", "//", "%", "**"], "answer": "//"},
    {"id": "8", "text": "How do you import the math module?", "options": ["import math", "include math", "using math", "require math"], "answer": "import math"},
    {"id": "9", "text": "What is the output of: True and False", "options": ["True", "False", "1", "0"], "answer": "False"},
    {"id": "10", "text": "Which data structure uses key:value pairs?", "options": ["list", "tuple", "dict", "set"], "answer": "dict"}
]


def ensure_db_defaults(db):
    if "settings" not in db or not isinstance(db["settings"], dict):
        db["settings"] = {}
    db["settings"].setdefault("quiz_time_minutes", 10)


def init_db():
    if os.path.exists(DB_FILE):
        return
    
    db = {
        "users": [
            {
                "username": "admin",
                "password": generate_password_hash("admin123"),
                "role": "admin"
            }
        ],
        "questions": QUESTION_DATA,
        "results": [],
        "settings": {"quiz_time_minutes": 10}
    }
    with open(DB_FILE, 'w') as f:
        json.dump(db, f)


def load_db():
    init_db()
    with open(DB_FILE, 'r') as f:
        db = json.load(f)
    ensure_db_defaults(db)
    save_db(db)
    return db


def save_db(db):
    with open(DB_FILE, 'w') as f:
        json.dump(db, f)


def get_auth_token():
    auth_header = request.headers.get('Authorization', '')
    if auth_header.startswith('Bearer '):
        return auth_header[7:]
    return None


def get_current_user():
    token = get_auth_token()
    if not token or token not in TOKENS:
        return None
    return TOKENS[token]


@app.route('/api/register', methods=['POST'])
def register():
    data = request.json
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()
    if not username or not password:
        return jsonify({'error': 'Username and password are required.'}), 400

    db = load_db()
    if any(u['username'] == username for u in db['users']):
        return jsonify({'error': 'Username already exists.'}), 400

    db['users'].append({
        'username': username,
        'password': generate_password_hash(password),
        'role': 'user'
    })
    save_db(db)
    return jsonify({'message': 'Registration successful.'}), 201


@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()
    role = data.get('role', 'user')

    db = load_db()
    user = next((u for u in db['users'] if u['username'] == username and u['role'] == role), None)
    if not user or not check_password_hash(user['password'], password):
        return jsonify({'error': 'Invalid credentials.'}), 401

    import uuid
    token = str(uuid.uuid4())
    TOKENS[token] = {'username': username, 'role': role}
    return jsonify({'message': 'Login successful.', 'role': role, 'token': token})


@app.route('/api/logout', methods=['POST'])
def logout():
    token = get_auth_token()
    if token and token in TOKENS:
        del TOKENS[token]
    return jsonify({'message': 'Logged out.'})


@app.route('/api/questions', methods=['GET'])
def get_questions():
    user = get_current_user()
    if not user or user.get('role') != 'user':
        return jsonify({'error': 'Unauthorized.'}), 401
    db = load_db()
    questions = db['questions'][:10]
    for q in questions:
        q.pop('answer', None)
    return jsonify(questions)


@app.route('/api/timer', methods=['GET'])
def get_quiz_timer():
    user = get_current_user()
    if not user:
        return jsonify({'error': 'Unauthorized.'}), 401
    db = load_db()
    return jsonify({'quiz_time_minutes': db['settings'].get('quiz_time_minutes', 10)})


@app.route('/api/submit', methods=['POST'])
def submit_quiz():
    user = get_current_user()
    if not user or user.get('role') != 'user':
        return jsonify({'error': 'Unauthorized.'}), 401

    data = request.json or {}
    answers = data.get('answers', {})
    db = load_db()
    
    score = 0
    total = 0
    detailed = []

    for question_id, selected in answers.items():
        total += 1
        question = next((q for q in db['questions'] if q['id'] == question_id), None)
        if not question:
            continue
        correct = question['answer']
        if selected == correct:
            score += 1
        detailed.append({'question': question['text'], 'selected': selected, 'correct': correct})

    result = {
        'username': user['username'],
        'score': score,
        'total': total,
        'answers': detailed,
        'taken_at': datetime.utcnow().isoformat()
    }
    db['results'].append(result)
    save_db(db)
    return jsonify({'score': score, 'total': total, 'answers': detailed})


@app.route('/api/verify', methods=['POST'])
def verify_answers():
    user = get_current_user()
    if not user or user.get('role') != 'user':
        return jsonify({'error': 'Unauthorized.'}), 401

    data = request.json or {}
    answers = data.get('answers', {})
    db = load_db()

    detailed = []
    for question_id, selected in answers.items():
        question = next((q for q in db['questions'] if q['id'] == question_id), None)
        if not question:
            continue
        correct = question['answer']
        is_correct = selected == correct
        detailed.append({'id': question_id, 'question': question['text'], 'selected': selected, 'correct': correct, 'is_correct': is_correct})

    return jsonify({'total': len(detailed), 'answers': detailed})


@app.route('/api/result', methods=['GET'])
def last_result():
    user = get_current_user()
    if not user or user.get('role') != 'user':
        return jsonify({'error': 'Unauthorized.'}), 401
    db = load_db()
    results = [r for r in db['results'] if r['username'] == user['username']]
    if not results:
        return jsonify({'message': 'No results yet.'}), 404

    results.sort(key=lambda item: item.get('taken_at', ''), reverse=True)
    latest = results[0]
    return jsonify({'latest_result': latest, 'history': results})


@app.route('/api/admin/questions', methods=['GET'])
def admin_get_questions():
    user = get_current_user()
    if not user or user.get('role') != 'admin':
        return jsonify({'error': 'Unauthorized.'}), 401
    db = load_db()
    return jsonify(db['questions'])


@app.route('/api/admin/questions', methods=['POST'])
def admin_add_question():
    user = get_current_user()
    if not user or user.get('role') != 'admin':
        return jsonify({'error': 'Unauthorized.'}), 401
    data = request.json
    db = load_db()
    new_id = str(max([int(q['id']) for q in db['questions']], default=0) + 1)
    question = {
        'id': new_id,
        'text': data.get('text', '').strip(),
        'options': data.get('options', []),
        'answer': data.get('answer', '').strip()
    }
    if not question['text'] or len(question['options']) != 4 or not question['answer']:
        return jsonify({'error': 'Invalid question data.'}), 400
    db['questions'].append(question)
    save_db(db)
    return jsonify({'message': 'Question added.'}), 201


@app.route('/api/admin/questions/<question_id>', methods=['PUT'])
def admin_edit_question(question_id):
    user = get_current_user()
    if not user or user.get('role') != 'admin':
        return jsonify({'error': 'Unauthorized.'}), 401
    data = request.json
    db = load_db()
    question = next((q for q in db['questions'] if q['id'] == question_id), None)
    if not question:
        return jsonify({'error': 'Question not found.'}), 404
    
    question['text'] = data.get('text', '').strip()
    question['options'] = data.get('options', [])
    question['answer'] = data.get('answer', '').strip()
    
    if not question['text'] or len(question['options']) != 4 or not question['answer']:
        return jsonify({'error': 'Invalid question data.'}), 400
    save_db(db)
    return jsonify({'message': 'Question updated.'})


@app.route('/api/admin/questions/<question_id>', methods=['DELETE'])
def admin_delete_question(question_id):
    user = get_current_user()
    if not user or user.get('role') != 'admin':
        return jsonify({'error': 'Unauthorized.'}), 401
    db = load_db()
    db['questions'] = [q for q in db['questions'] if q['id'] != question_id]
    save_db(db)
    return jsonify({'message': 'Question deleted.'})


@app.route('/api/admin/timer', methods=['GET', 'PUT'])
def admin_timer_api():
    user = get_current_user()
    if not user or user.get('role') != 'admin':
        return jsonify({'error': 'Unauthorized.'}), 401

    db = load_db()
    if request.method == 'PUT':
        data = request.json or {}
        try:
            minutes = int(data.get('minutes', 10))
        except (TypeError, ValueError):
            return jsonify({'error': 'Minutes must be a number.'}), 400

        if minutes < 1:
            return jsonify({'error': 'Minutes must be at least 1.'}), 400

        db['settings']['quiz_time_minutes'] = minutes
        save_db(db)
        return jsonify({'message': 'Quiz time updated.', 'quiz_time_minutes': minutes})

    return jsonify({'quiz_time_minutes': db['settings'].get('quiz_time_minutes', 10)})


@app.route('/api/admin/dashboard', methods=['GET'])
def admin_dashboard_api():
    user = get_current_user()
    if not user or user.get('role') != 'admin':
        return jsonify({'error': 'Unauthorized.'}), 401
    db = load_db()
    question_count = len(db['questions'])
    user_count = len([u for u in db['users'] if u['role'] == 'user'])
    latest_results = sorted(db['results'], key=lambda x: x['taken_at'], reverse=True)[:5]
    return jsonify({
        'question_count': question_count,
        'user_count': user_count,
        'latest_results': latest_results,
        'quiz_time_minutes': db['settings'].get('quiz_time_minutes', 10)
    })


if __name__ == '__main__':
    init_db()
    app.run(debug=True)
