from flask import Flask, render_template, redirect, url_for, flash, session, request
from flask import make_response, render_template
from xhtml2pdf import pisa
import uuid
import random
import io
from werkzeug.security import generate_password_hash, check_password_hash
from forms import RegisterForm, LoginForm, UploadForm
import os
import json
from datetime import datetime
from flask import jsonify
from datetime import timedelta
import pdfplumber
import hashlib
from werkzeug.utils import secure_filename
app = Flask(__name__)
app.permanent_session_lifetime = timedelta(minutes=30)
app.secret_key = 'your-secret-key'
USERS_FILE = 'users.json'
from datetime import datetime
from dotenv import load_dotenv
load_dotenv()
import cohere
co = cohere.Client(os.getenv("COHERE_API_KEY"))  # make sure key is in .env
QUIZZES_FILE = 'quizzes.json'
QUESTIONS_FILE = 'questions.json'
AI_CACHE_FILE = 'ai_cache.json'
from hashlib import sha256

def get_cached_explanations():
    if os.path.exists("explanations_cache.json"):
        with open("explanations_cache.json", "r") as f:
            return json.load(f)
    return {}

def save_cached_explanations(data):
    with open("explanations_cache.json", "w") as f:
        json.dump(data, f, indent=2)

def load_ai_cache():
    if os.path.exists(AI_CACHE_FILE):
        with open(AI_CACHE_FILE, 'r') as f:
            return json.load(f)
    return {}

def save_ai_cache(data):
    with open(AI_CACHE_FILE, 'w') as f:
        json.dump(data, f, indent=2)
# ----------------  Data for Home Page ----------------
from datetime import datetime

def get_recent_quizzes():
    quizzes = load_json(QUIZZES_FILE)
    seen_hashes = set()
    unique_quizzes = []

    for quiz in sorted(quizzes, key=lambda q: q['created_at'], reverse=True):
        # ✅ Skip if not published
        if not quiz.get('is_published'):
            continue

        if quiz['pdf_hash'] not in seen_hashes:
            seen_hashes.add(quiz['pdf_hash'])

            # ✅ Convert created_at to datetime object safely
            if isinstance(quiz['created_at'], str):
                try:
                    quiz['created_at'] = datetime.fromisoformat(quiz['created_at'])
                except ValueError:
                    quiz['created_at'] = datetime.utcnow()  # fallback

            unique_quizzes.append(quiz)

    return unique_quizzes



def generate_file_hash(file_stream):
    file_stream.seek(0)
    file_bytes = file_stream.read()
    file_stream.seek(0)
    return hashlib.sha256(file_bytes).hexdigest()

def get_leaderboard():
    try:
        with open('results.json') as f:
            results = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        results = []

    try:
        with open('quizzes.json') as f:
            quizzes = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        quizzes = []

    leaderboard = []

    for r in results:
        quiz = next((q for q in quizzes if q.get("quiz_id") == r.get("quiz_id")), None)

        quiz_title = quiz["title"].title() if quiz else f"Quiz {r.get('quiz_id', '?')}"

        leaderboard.append({
            "username": r.get("username"),
            "quiz_title": quiz_title,
            "score": r.get("score", 0.0),
            "time_taken": format_duration(r.get("duration", 0)),
            "timestamp": format_date(r.get("timestamp", ""))
        })

    # Sort by score descending, then by time ascending
    leaderboard.sort(key=lambda x: (-x["score"], x["time_taken"]))

    return leaderboard


def format_duration(seconds):
    if seconds < 60:
        return f"{seconds}s"
    mins = seconds // 60
    secs = seconds % 60
    return f"{mins}m {secs}s"

from datetime import datetime

def format_date(raw):
    try:
        if isinstance(raw, str):
            try:
                # Handles ISO format like "2025-06-11T12:27:56.107425"
                dt = datetime.fromisoformat(raw)
            except ValueError:
                # Fallback for formats like "2025-06-11 12:27:56"
                dt = datetime.strptime(raw, "%Y-%m-%d %H:%M:%S")
            return dt.strftime("%m/%d/%Y")
    except Exception:
        pass
    return "N/A"



def get_quiz_title(quiz_id):
    try:
        with open("quizzes.json", "r") as f:
            quizzes = json.load(f)
        for quiz in quizzes:
            if quiz.get("quiz_id") == quiz_id:
                return quiz.get("title", "Unknown Quiz")
    except Exception as e:
        print(f"Error reading quiz title: {e}")
    return "Unknown Quiz"


#--------------------------UPLOADPDF---------------
def is_valid_explanation(explanation):
    return explanation.strip().count('\n') >= 2 or len(explanation.strip().split('.')) >= 3


UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'pdf'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/upload', methods=['GET', 'POST'])
def upload_pdf():
    form = UploadForm()
    if 'user' not in session:
        flash('Please log in to access PDF upload.', 'warning')
        return redirect(url_for('login'))

    if form.validate_on_submit():
        file = form.pdf_file.data
        title = form.title.data.strip()
        topic = request.form.get('topic', '').strip()

        filename = secure_filename(file.filename)
        if file.mimetype != 'application/pdf':
             flash("Invalid file type. Please upload a valid PDF file.", "danger")
             return redirect(request.url)
        # MIME type check (extra safety)
        if file.mimetype != 'application/pdf':
            flash("Invalid file type. Please upload a real PDF file.", "danger")
            return redirect(request.url)

        file_hash = generate_file_hash(file.stream)

        # Load quizzes to check for duplicate
        quizzes = load_json(QUIZZES_FILE)

        for quiz in quizzes:
            if quiz.get("pdf_hash") == file_hash:
                quiz_id = quiz["quiz_id"]
                flash(f'This PDF was already uploaded and quiz "{quiz["title"]}" is ready.', 'info')

                if session.get('is_admin'):
                    return redirect(url_for('quiz_builder', quiz_id=quiz_id))
                else:
                    return redirect(url_for('quiz_page', quiz_id=quiz_id))

        # Save file to disk (optional)
        save_path = os.path.join("uploads", filename)
        file.stream.seek(0)
        file.save(save_path)

        # Extract text from PDF
        with pdfplumber.open(save_path) as pdf:
            text = "\n".join(page.extract_text() or "" for page in pdf.pages)
        print(f"Extracted text length: {len(text)}")
        print(f"Preview of extracted text:\n{text[:500]}")
        # Generate quiz questions
        new_quiz_id = max([q["quiz_id"] for q in quizzes], default=0) + 1
        questions = generate_ai_questions_with_cache(text, new_quiz_id, cache_key=file_hash)
        if not questions:
            flash("❌ Failed to generate valid questions. Please try another PDF or check the file content.", "danger")
            return redirect(url_for('upload_pdf'))
        # Assign difficulty to each question based on length (fallback logic)
        for q in questions:
            if 'difficulty' not in q:
                if len(q['question']) < 40:
                    q['difficulty'] = 'easy'
                elif len(q['question']) < 100:
                    q['difficulty'] = 'medium'
                else:
                    q['difficulty'] = 'hard'

        # Save to questions.json
        all_questions = load_json(QUESTIONS_FILE)
        for q in questions:
            q["quiz_id"] = new_quiz_id
            all_questions.append(q)
        save_json(QUESTIONS_FILE, all_questions)

        # Save quiz metadata
        quiz_data = {
            "quiz_id": new_quiz_id,
            "title": title,
            "topic": topic,
            "pdf_hash": file_hash,
            "created_at": datetime.utcnow().isoformat(),
            "uploader": session["user"],
            "pdf_filename": filename,
            "is_published": False
        }
        quizzes.append(quiz_data)
        save_json(QUIZZES_FILE, quizzes)

        flash(f'PDF "{filename}" uploaded and quiz ready.', "success")

        if session.get("is_admin"):
            return redirect(url_for("quiz_builder", quiz_id=new_quiz_id))
        else:
            return redirect(url_for("quiz_page", quiz_id=new_quiz_id))

    return render_template("upload.html", form=form)


@app.route('/quiz_builder/<int:quiz_id>/publish', methods=['POST'])
def publish_quiz(quiz_id):
    if 'user' not in session or not session.get('is_admin'):
        flash("Only admins can publish quizzes.", "danger")
        return redirect(url_for('login'))

    quizzes = load_json(QUIZZES_FILE)
    questions = load_json(QUESTIONS_FILE)
    quiz_questions = [q for q in questions if q['quiz_id'] == quiz_id]

    # ✅ Block if less than 5 questions
    if len(quiz_questions) < 5:
        flash("You must have at least 5 questions to publish this quiz.", "warning")
        return redirect(url_for('quiz_builder', quiz_id=quiz_id))  # ✅ Return only here

    # ✅ Update quiz publish status
    for quiz in quizzes:
        if quiz['quiz_id'] == quiz_id:
            quiz['is_published'] = True
            break
    else:
        flash("Quiz not found.", "danger")
        return redirect(url_for('admin_panel'))

    save_json(QUIZZES_FILE, quizzes)
    flash("✅ Quiz published successfully!", "success")
    return redirect(url_for('quiz_builder', quiz_id=quiz_id))  # ✅ Final redirect


def generate_ai_questions_with_cache(text, quiz_id, cache_key):
    import re

    def normalize_answer(ans):
        """Convert answers like '1', 'Option A', 'a)' → 'A'."""
        ans = str(ans).strip().upper()
        if ans in ["1", "A", "OPTION A", "A)"]: return "A"
        if ans in ["2", "B", "OPTION B", "B)"]: return "B"
        if ans in ["3", "C", "OPTION C", "C)"]: return "C"
        if ans in ["4", "D", "OPTION D", "D)"]: return "D"
        return ans

    def is_valid_question(q):
        return (
            isinstance(q.get("question"), str)
            and isinstance(q.get("options"), list)
            and 2 <= len(q["options"]) <= 6    # allow 2–6 options
            and isinstance(q.get("answer"), str)
            and q["answer"].strip() != ""
            and isinstance(q.get("explanation"), str)
        )

    cache = load_ai_cache()
    cached_questions = cache.get(cache_key)

    if cached_questions:
        print("✅ Loaded from cache using key:", cache_key)
        questions = []
        for q in cached_questions:
            q_copy = q.copy()

            if isinstance(q_copy.get("options"), dict):
                q_copy["options"] = [
                    re.sub(r'^[A-D][\)\.\:\-]\s*', '', v).strip()
                    for v in q_copy["options"].values()
                ]

            q_copy["answer"] = normalize_answer(q_copy.get("answer"))
            q_copy["quiz_id"] = quiz_id

            if is_valid_question(q_copy):
                questions.append(q_copy)

        print(f"✅ Matched questions from cache for quiz_id={quiz_id} | Count={len(questions)}")
        return questions
    else:
        print(f"⚠️ No valid cache for key: {cache_key} → Generating new questions.")

    # 🔄 Call Cohere AI
    print("🔄 Calling Cohere AI...")

    prompt = f"""
You are an AI that creates quiz questions from study material.

Generate exactly 5 multiple-choice questions based on the content below. Each question must include:
- 1 correct answer (marked by "answer": "A", "B", "C", or "D")
- 3 incorrect options
- An explanation (at least 3 lines long)
- A difficulty field with one of: "Easy", "Medium", or "Hard"

Only respond with a valid JSON array and nothing else.

Content:
{text[:4000]}
"""

    response = co.generate(
        model='command-r-plus',
        prompt=prompt,
        max_tokens=1000,
        temperature=0.7
    )

    raw_output = response.generations[0].text.strip()
    print("🧠 RAW AI OUTPUT:\n", raw_output[:1000])

    with open("ai_debug_output.txt", "w", encoding="utf-8") as f:
        f.write(raw_output)

    start = raw_output.find("[")
    if start != -1:
        raw_output = raw_output[start:]

    try:
        json_str_match = re.search(r'\[\s*{.*?}\s*\]', raw_output, re.DOTALL)
        if not json_str_match:
            raise ValueError("No valid JSON array found in AI response")

        json_text = json_str_match.group(0)
        questions = json.loads(json_text)

        cleaned_questions = []
        for q in questions:
            if isinstance(q.get("options"), dict):
                q["options"] = [
                    re.sub(r'^[A-D][\)\.\:\-]\s*', '', v).strip()
                    for v in q["options"].values()
                ]
            elif isinstance(q.get("options"), list):
                q["options"] = [
                    re.sub(r'^[A-D][\)\.\:\-]\s*', '', v).strip()
                    for v in q["options"]
                ]

            q["answer"] = normalize_answer(q.get("answer"))
            q["quiz_id"] = quiz_id

            if "difficulty" not in q or q["difficulty"] not in ["Easy", "Medium", "Hard"]:
                q["difficulty"] = "Medium"

            if is_valid_question(q):
                cleaned_questions.append(q)

        cache[cache_key] = cleaned_questions
        save_ai_cache(cache)
        print(f"✅ AI-generated and cached {len(cleaned_questions)} questions.")
        return cleaned_questions

    except Exception as e:
        with open("ai_debug_output.txt", "w", encoding="utf-8") as f:
            f.write(raw_output)
        print("❌ Error parsing AI output:", e)
        return []


# ---------------- Helper Functions ----------------
def load_users():
    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, 'r') as f:
            return json.load(f)
    return []

def save_user(new_user):
    users = load_users()

    # Generate UUID if not present
    if not new_user.get('id'):
        new_user['id'] = str(uuid.uuid4())

    users.append(new_user)

    with open(USERS_FILE, 'w') as f:
        json.dump(users, f, indent=2)



def find_user(username):
    users = load_users()
    for user in users:
        if user['username'] == username:
            return user
    return None
#------------------JSON------------
def load_json(filename):
    if os.path.exists(filename):
        with open(filename, 'r') as f:
            try:
                return json.load(f)
            except json.JSONDecodeError:
                return []  # Handle empty or corrupt JSON
    return []


def save_json(filename, data):
    with open(filename, 'w') as f:
        json.dump(data, f, indent=2)

def generate_ai_explanation(question, options, correct_answer, user_answer):
    prompt = f"""
You are an expert tutor. Provide a 3-5 line explanation for the following quiz question.

Question: {question}
Options: {options}
Correct Answer: {correct_answer}
User Answer: {user_answer}

Explain why the correct answer is correct and the others are not.
"""

    response = co.generate(
        model="command-r-plus",
        prompt=prompt,
        max_tokens=300,
        temperature=0.5
    )

    return response.generations[0].text.strip()



@app.route('/generate_explanation', methods=['POST'])
def generate_explanation():
    data = request.json
    question = data.get('question')
    options = data.get('options')
    correct = data.get('correct')

    if not question or not options or not correct:
        return jsonify({'error': 'Missing data'}), 400

    cache_key = f"{question}::{correct}::{str(options)}"
    cache_file = 'explanation_cache.json'

    if os.path.exists(cache_file):
        with open(cache_file) as f:
            cache = json.load(f)
    else:
        cache = {}

    if cache_key in cache:
        explanation = cache[cache_key]
    else:
        explanation = generate_explanation_from_ai(question, options, correct)
        cache[cache_key] = explanation
        with open(cache_file, 'w') as f:
            json.dump(cache, f, indent=2)

    return jsonify({'explanation': explanation})
def generate_explanation_from_ai(question, options, correct):
    import re

    prompt = f"""
Question: {question}
Options:
A. {options[0]}
B. {options[1]}
C. {options[2]}
D. {options[3]}
Correct Answer: {correct}

Give a clear explanation (at least 3 lines) for why the correct answer is right.
Start directly with the explanation.
"""

    response = co.generate(
        model='command-r-plus',
        prompt=prompt,
        max_tokens=200,
        temperature=0.7
    )

    raw_output = response.generations[0].text.strip()
    explanation = re.sub(r'^(Explanation:)?', '', raw_output, flags=re.IGNORECASE).strip()
    return explanation

# ---------------- Routes ----------------
@app.route('/')
def home():
    user = find_user(session['user']) if 'user' in session else None
    is_admin = user.get('is_admin') if user else False

    if user and is_admin:
        return render_template('home_admin.html', user=user, is_admin=True)

    if user:
        try:
            with open('results.json') as f:
                all_results = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            all_results = []

        user_results = [r for r in all_results if r['username'] == user['username']]
        stats = {
            'total_attempts': len(user_results),
            'avg_score': round(sum(r['score'] for r in user_results) / len(user_results), 2) if user_results else 0.0,
            'total_quizzes': len(set(r['quiz_id'] for r in user_results))
        }

        # ✅ Use get_recent_quizzes here
        recent_quizzes = get_recent_quizzes()
    else:
        stats = {}
        recent_quizzes = []

    leaderboard = get_leaderboard()

    return render_template(
        'home.html',
        user=user,
        stats=stats,
        recent_quizzes=recent_quizzes,
        leaderboard=leaderboard,
        is_admin=False
    )


@app.route('/register', methods=['GET', 'POST'])
def register():
    form = RegisterForm()
    if form.validate_on_submit():
        if find_user(form.username.data):
            flash('Username already exists.', 'danger')
            return render_template('register.html', form=form)

        hashed_pw = generate_password_hash(form.password.data)
        username = form.username.data.strip().lower()

        user = {
            'username': form.username.data,
            'email': form.email.data,
            'password': hashed_pw,
            'is_admin': username == 'admin',  # ✅ Mark admin if username is 'admin'
            'created_at': datetime.now().isoformat()
        }

        save_user(user)
        flash('Account created! You can now log in.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html', form=form)


@app.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        user = find_user(form.username.data)

        if user and check_password_hash(user['password'], form.password.data):
            session['user'] = user['username']
            session['is_admin'] = user.get('is_admin', False)  # ✅ important
            session.permanent = True

            flash('Logged in successfully.', 'success')

            if session['is_admin']:
                return redirect(url_for('admin_panel'))  # ✅ should go to /admin
            else:
                return redirect(url_for('home'))
        else:
            flash('Invalid username or password.', 'danger')
    return render_template('login.html', form=form)



@app.route('/logout')
def logout():
    session.pop('user', None)
    session.pop('is_admin', None)
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

def parse_date(ts):
    try:
        return datetime.fromisoformat(ts)
    except Exception:
        return None

@app.route('/admin')
def admin_panel():
    if not session.get("is_admin"):
        flash("Admins only!", "danger")
        return redirect(url_for("home"))

    users = load_json("users.json")
    quizzes = load_json("quizzes.json")
    results = load_json("results.json")

    for quiz in quizzes:
        try:
            quiz['created_at'] = datetime.fromisoformat(quiz.get('created_at', datetime.now().isoformat()))
        except:
            quiz['created_at'] = datetime.now()

    for user in users:
        user['quiz_attempts'] = len([r for r in results if r['username'] == user['username']])
        try:
            user['created_at'] = datetime.fromisoformat(user.get('created_at', datetime.now().isoformat()))
        except:
            user['created_at'] = datetime.now()

    stats = {
        'total_users': len(users),
        'total_quizzes': len(quizzes),
        'total_attempts': len(results),
        'avg_score': round(sum(r.get('score', 0) for r in results) / len(results), 1) if results else 0,
    }

    recent_users = sorted(users, key=lambda u: u['created_at'], reverse=True)[:5]
    recent_quizzes = sorted(quizzes, key=lambda q: q['created_at'], reverse=True)[:5]

    # Safely parse timestamp
    for r in results:
        try:
            r['parsed_timestamp'] = datetime.fromisoformat(r.get('timestamp'))
        except:
            r['parsed_timestamp'] = datetime.now()

    recent_attempts = sorted(results, key=lambda r: r['parsed_timestamp'], reverse=True)[:5]

    # Attach user and quiz info
    for attempt in recent_attempts:
        attempt_user = next((u for u in users if u['username'] == attempt['username']), None)
        attempt_quiz = next((q for q in quizzes if q.get('quiz_id') == attempt.get('quiz_id')), None)
        attempt['user'] = attempt_user or {'username': 'Unknown'}
        attempt['quiz'] = attempt_quiz or {'title': 'Untitled Quiz'}

    return render_template("admin.html",
                           users=users,
                           stats=stats,
                           recent_users=recent_users,
                           recent_quizzes=recent_quizzes,
                           recent_attempts=recent_attempts)

@app.route('/admin/users')
def admin_users():
    if not session.get("is_admin"):
        flash("Admins only!", "danger")
        return redirect(url_for("home"))

    users = load_json("users.json")
    results = load_json("results.json")

    for user in users:
        user['quiz_attempts'] = len([r for r in results if r['username'] == user['username']])
        try:
            user['created_at'] = datetime.fromisoformat(user.get('created_at', datetime.now().isoformat()))
        except:
            user['created_at'] = datetime.now()

    for i, user in enumerate(users, 1):
        user['serial'] = i

    return render_template("admin_users.html", users=users)



@app.route('/admin/delete_user/<user_id>')
def delete_user(user_id):
    if not session.get('is_admin'):
        flash("Access denied.", "danger")
        return redirect(url_for('home'))

    users = load_users()
    user_to_delete = next((u for u in users if u.get("id") == user_id), None)

    if user_to_delete is None:
        flash("User not found.", "warning")
        return redirect(url_for('admin_users'))

    if user_to_delete.get('is_admin'):
        flash("Cannot delete admin account.", "warning")
        return redirect(url_for('admin_users'))

    # ✅ Remove user
    users = [u for u in users if u.get("id") != user_id]
    with open(USERS_FILE, 'w') as f:
        json.dump(users, f, indent=2)

    # ✅ Remove related results (case-insensitive match)
    results = load_json('results.json')
    target_username = user_to_delete['username'].strip().lower()
    updated_results = [
        r for r in results
        if r.get('username', '').strip().lower() != target_username
    ]
    with open('results.json', 'w') as f:
        json.dump(updated_results, f, indent=2)

    # ✅ Remove quizzes uploaded by this user
    quizzes = load_json('quizzes.json')
    user_quizzes = [q for q in quizzes if q.get('uploader', '').strip().lower() == target_username]
    quiz_ids_to_remove = {q['quiz_id'] for q in user_quizzes}

    updated_quizzes = [q for q in quizzes if q['quiz_id'] not in quiz_ids_to_remove]
    with open('quizzes.json', 'w') as f:
        json.dump(updated_quizzes, f, indent=2)

    # ✅ Remove questions related to those quizzes
    questions = load_json('questions.json')
    updated_questions = [q for q in questions if q.get('quiz_id') not in quiz_ids_to_remove]
    with open('questions.json', 'w') as f:
        json.dump(updated_questions, f, indent=2)

    flash(f"User '{user_to_delete['username']}' and all their quiz data have been deleted.", "success")
    return redirect(url_for('admin_users'))


@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        flash('Please log in to access the dashboard.', 'warning')
        return redirect(url_for('login'))

    if not request.args.get('topic'):
        return redirect(url_for('select_topic'))

    if session.get('is_admin'):
        flash("Admins cannot access user dashboard.", "danger")
        return redirect(url_for('admin_panel'))

    user = find_user(session['user'])

    try:
        with open('results.json') as f:
            all_results = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        all_results = []

    quizzes = load_json(QUIZZES_FILE)
    selected_topic = request.args.get("topic", "").strip()

    valid_quiz_ids = {q['quiz_id'] for q in quizzes}

    user_results = [
        r for r in all_results
        if r['username'] == session['user'] and r['quiz_id'] in valid_quiz_ids
    ]


    quizzes = load_json(QUIZZES_FILE)
    seen_hashes = set()
    unique_quizzes = []
    quiz_map = {}

    for q in quizzes:
            if selected_topic and q.get("topic", "").strip() != selected_topic:
                continue
            quiz_map[q['quiz_id']] = q['title']
            pdf_hash = q.get('pdf_hash')
            if pdf_hash and pdf_hash not in seen_hashes:
                unique_quizzes.append(q)
                seen_hashes.add(pdf_hash)

    for result in user_results:
        result['quiz_title'] = quiz_map.get(result['quiz_id'], f"Quiz {result['quiz_id']}")
        if 'started_at' in result:
            try:
                result['started_at'] = datetime.strptime(result['started_at'], "%Y-%m-%d %H:%M:%S")
            except ValueError:
                result['started_at'] = None
        else:
            result['started_at'] = None

    stats = {
        'total_attempts': len(user_results),
        'avg_score': round(sum(r['score'] for r in user_results) / len(user_results), 2) if user_results else 0.0,
        'total_time': sum(r.get('duration', 0) for r in user_results)
    }
    quizzes_taken = len(user_results)  # You already have `user_results` above
    user_xp = quizzes_taken * 10
    user_xp_percent = min((user_xp % 100), 100)
    user_level = (user_xp // 100) + 1


    return render_template('dashboard.html',
                       user=user,
                       stats=stats,
                       selected_topic=selected_topic,
                       incomplete_attempts=[],
                       available_quizzes=unique_quizzes,
                       recent_attempts=user_results[-5:],
                       format_time=lambda s: f"{s // 60}m {s % 60}s",
                       user_xp=user_xp,
                       user_xp_percent=user_xp_percent,
                       user_level=user_level)





def format_time(seconds):
    return f"{seconds // 60}m {seconds % 60}s"

@app.route('/leaderboard')
def leaderboard():
    if 'user' not in session:
        flash("Please log in to view the leaderboard.", "warning")
        return redirect(url_for('login'))

    leaderboard_data = get_leaderboard()
    return render_template('leaderboard.html', leaderboard=leaderboard_data)



@app.route('/quiz/<int:quiz_id>', methods=['GET', 'POST'])
def quiz_page(quiz_id):
    if 'user' not in session:
        flash("Please log in to access the quiz.", "warning")
        return redirect(url_for('login'))

    # Load all questions
    with open('questions.json') as f:
        all_questions = json.load(f)

    # Filter questions for this quiz
    quiz_questions = [q for q in all_questions if q.get("quiz_id") == quiz_id]

    # Initialize adaptive session state
    if 'used_questions' not in session:
        session['used_questions'] = []
        session['current_difficulty'] = 'medium'
        session['last_answer_correct'] = None

    # Difficulty adjustment logic
    levels = ['easy', 'medium', 'hard']
    last_correct = session['last_answer_correct']
    current_diff = session['current_difficulty']

    if last_correct is not None:
        idx = levels.index(current_diff)
        idx = min(max(idx + (1 if last_correct else -1), 0), 2)
        current_diff = levels[idx]
        session['current_difficulty'] = current_diff

    # Filter unused questions by difficulty
    used = set(session['used_questions'])
    filtered = [q for q in quiz_questions if q.get('difficulty') == current_diff and q['question'] not in used]

    # Fallback: get any unused question
    if not filtered:
        filtered = [q for q in quiz_questions if q['question'] not in used]

    # End quiz if no more questions
    if not filtered:
        return render_template("quiz_end.html", quiz_id=quiz_id)

    # Pick one question
    question = random.choice(filtered)
    session['used_questions'].append(question['question'])

    # Clean options if list format
    if isinstance(question['options'], list):
        cleaned_opts = []
        for opt in question['options']:
            if len(opt) > 2 and opt[1] == '.' and opt[0] in 'ABCD':
                cleaned_opts.append(opt[2:].strip())
            else:
                cleaned_opts.append(opt.strip())
        if len(cleaned_opts) >= 2:
            question['options'] = {chr(65 + i): cleaned_opts[i] for i in range(min(4, len(cleaned_opts)))}

    # Dummy quiz metadata
    quiz = {
        'quiz_id': quiz_id,
        'title': f'Quiz {quiz_id}'
    }

    # Initialize progress file info
    username = session['user']
    progress_file = f'progress_{username}_{quiz_id}.json'

    # Reset logic
    if request.method == 'POST' and request.form.get('start_over') == 'true':
        if os.path.exists(progress_file):
            os.remove(progress_file)
        session.pop('used_questions', None)
        session.pop('current_difficulty', None)
        session.pop('last_answer_correct', None)
        flash("Previous progress cleared. Starting fresh!", "info")
        return redirect(url_for('quiz_page', quiz_id=quiz_id))

    reset_requested = request.args.get("reset") == "1"
    if reset_requested:
        if os.path.exists(progress_file):
            os.remove(progress_file)
        session.pop('used_questions', None)
        session.pop('current_difficulty', None)
        session.pop('last_answer_correct', None)
        flash("Progress reset. Starting fresh.", "info")
        return redirect(url_for('quiz_page', quiz_id=quiz_id))

    return render_template(
        'quiz.html',
        quiz=quiz,
        question=question,
        csrf_token=lambda: '',
        source=request.args.get("source", "")
    )

@app.route('/quiz/<int:quiz_id>/submit', methods=['POST'])
def submit_quiz(quiz_id):
    if 'user' not in session:
        flash("Please log in first.", "warning")
        return redirect(url_for('login'))

    submitted_answers = {}
    times_up_questions = set()

    for key in request.form:
        if key.startswith("question_"):
            q_index = int(key.split("_")[1])
            value = request.form[key]
            submitted_answers[str(q_index)] = value

    with open('questions.json') as f:
        all_questions = json.load(f)

    questions = [q for q in all_questions if q['quiz_id'] == quiz_id]

    correct = 0
    incorrect = 0
    times_up = 0
    detailed_results = []

    for i, q in enumerate(questions):
        qid = str(i)
        user_ans = submitted_answers.get(qid)
        
        if not user_ans:  # Timed out case
            user_ans = "Times Up"
            times_up += 1
            is_correct = None  # Special value for timeout
        elif user_ans == q['answer']:  # Correct answer
            is_correct = True
            correct += 1
        else:  # Wrong answer
            is_correct = False
            incorrect += 1

        detailed_results.append({
            'question': q,
            'user_answer': user_ans,
            'is_correct': is_correct,
            'ai_explanation': q.get('explanation', "No explanation available.")
        })
        total = len(questions)
        score = round((correct / total) * 100, 2) if total > 0 else 0
        quizzes = load_json("quizzes.json")
        quiz = next((q for q in quizzes if q["quiz_id"] == quiz_id), None) 

    result = {
        'username': session['user'],
        "quiz_title": quiz.get("title", f"Quiz {quiz_id}"),
        'quiz_id': quiz_id,
        'score': score,
        'correct': correct,
        'incorrect': incorrect,
        'times_up': times_up,  # Now properly tracking timed out questions
        'total': total,
        'timestamp': datetime.now().isoformat(),
        'duration': int(request.form.get('duration', 0)),
        'answers': submitted_answers,
        'started_at': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        'detailed_results': detailed_results
    }


    try:
        with open('results.json') as f:
            all_results = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        all_results = []

    all_results.append(result)

    with open('results.json', 'w') as f:
        json.dump(all_results, f, indent=2)

    flash(f"You scored {score}% ({correct} correct, {incorrect} incorrect, {times_up} times up)", "info")
    return redirect(url_for('quiz_result', quiz_id=quiz_id))

@app.route('/quiz/<int:quiz_id>/result')
def quiz_result(quiz_id):
    if 'user' not in session:
        flash("Please log in to view results.", "warning")
        return redirect(url_for('login'))

    try:
        with open('results.json') as f:
            all_results = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        all_results = []

    # Get latest result for this user and quiz
    user = session['user']
    result = next((r for r in reversed(all_results)
                  if r['username'] == user and r['quiz_id'] == quiz_id), None)

    if not result:
        flash("Result not found.", "danger")
        return redirect(url_for('dashboard'))

    # Load quiz metadata
    quizzes = load_json(QUIZZES_FILE)
    quiz = next((q for q in quizzes if q['quiz_id'] == quiz_id), {'quiz_id': quiz_id, 'title': f'Quiz {quiz_id}'})

    # Use the detailed_results from the original submission if available
    if 'detailed_results' in result:
        detailed_results = result['detailed_results']
    else:
        # Fallback to reconstruction (but preserve Times Up status)
        questions = load_json(QUESTIONS_FILE)
        quiz_questions = [q for q in questions if q['quiz_id'] == quiz_id]
        user_answers = result.get("answers", {})
        
        detailed_results = []
        for i, q in enumerate(quiz_questions):
            user_answer = str(user_answers.get(str(i), "")).strip()
            
            # Preserve the original "Times Up" string exactly as submitted
            if user_answer == "":
                user_answer = "Times Up"
            
            correct_answer = str(q.get("answer", "")).strip().upper()
            
            if user_answer.upper() == "TIMES UP":
                is_correct = None
            else:
                is_correct = user_answer.upper() == correct_answer

            detailed_results.append({
    'question': {
        'question': q.get('question', '[Missing Question]'),
        'options': [opt for opt in (
            q.get('options', []) if isinstance(q.get('options'), list)
            else list(q.get('options', {}).values())
        )],
        'answer': correct_answer
    },
    'user_answer': user_answer,
    'is_correct': is_correct,
    'ai_explanation': q.get("explanation", "Explanation not found.")
})


    # Return result page
    return render_template(
        'results.html',
        attempt={
            'score': result['score'],
            'time_taken': result.get('duration', 0),
            'completed_at': datetime.fromisoformat(result['timestamp'])
        },
        results=detailed_results,
        quiz=quiz,
        format_time=lambda s: f"{s // 60}m {s % 60}s"
    )
@app.template_filter('chr')
def chr_filter(value):
    return chr(value)
@app.template_filter('ord')
def ord_filter(value):
    return ord(value)

@app.route('/quiz_history')
def quiz_history():
    if 'user' not in session:
        flash("Please log in first.", "warning")
        return redirect(url_for('login'))

    try:
        with open('results.json') as f:
            all_results = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        all_results = []

    user_results = [r for r in all_results if r['username'] == session['user']]
    for r in user_results:
        try:
            r["completed_at"] = datetime.fromisoformat(r["timestamp"])
        except Exception:
            r["completed_at"] = None


    # ✅ Ensure scores are numeric
    numeric_scores = [r['score'] for r in user_results if isinstance(r.get('score'), (int, float))]

    class FakePagination:
        def __init__(self, items):
            self.items = items
            self.total = len(items)
            self.pages = 1
            self.page = 1
            self.has_prev = False
            self.has_next = False
            self.prev_num = 1
            self.next_num = 1
            def iter_pages(): return [1]
            self.iter_pages = iter_pages

    attempts = FakePagination(user_results)

    return render_template(
        "quiz_history.html",
        attempts=attempts,
        numeric_scores=numeric_scores,
        format_time=lambda s: f"{s//60}m {s%60}s"
    )
@app.route('/quiz/<int:quiz_id>/save_progress', methods=['POST'])
def save_progress(quiz_id):
    if 'user' not in session:
        return jsonify({'status': 'unauthenticated', 'message': 'You must be logged in to save progress.'}), 401

    try:
        data = request.get_json()
        username = session['user']

        required_keys = {'current_question', 'answers', 'bookmarks'}
        if not all(k in data for k in required_keys):
            return jsonify({'status': 'error', 'message': 'Invalid data format.'}), 400

        # ✅ Safely include timed_out (default to empty list if not present)
        timed_out = data.get('timed_out', [])

        # ✅ Construct complete progress dict
        progress_data = {
            'current_question': data['current_question'],
            'answers': data['answers'],
            'bookmarks': data['bookmarks'],
            'timed_out': timed_out
        }

        # ✅ Save all fields
        progress_file = f'progress_{username}_{quiz_id}.json'
        with open(progress_file, 'w') as f:
            json.dump(progress_data, f)

        print(f"[SAVE] Progress saved for {username} on quiz {quiz_id}")
        return jsonify({'status': 'success', 'message': 'Progress saved successfully!'})

    except Exception as e:
        return jsonify({'status': 'error', 'message': f'Failed to save progress: {str(e)}'}), 500

   

@app.route('/quiz/<int:quiz_id>/result/pdf')
def download_result_pdf(quiz_id):
    if 'user' not in session:
        flash("Please log in to download results.", "warning")
        return redirect(url_for('login'))

    # 🔁 Reuse the same logic from your quiz_result() route
    with open('results.json') as f:
        all_results = json.load(f)

    user = session['user']
    result = next((r for r in reversed(all_results)
                   if r['username'] == user and r['quiz_id'] == quiz_id), None)

    if not result:
        flash("Result not found.", "danger")
        return redirect(url_for('dashboard'))

    quizzes = load_json(QUIZZES_FILE)
    quiz = next((q for q in quizzes if q['quiz_id'] == quiz_id), {'title': f'Quiz {quiz_id}'})
    questions = load_json(QUESTIONS_FILE)
    quiz_questions = [q for q in questions if q['quiz_id'] == quiz_id]

    user_answers = result.get("answers", {})
    detailed_results = []

    for i, q in enumerate(quiz_questions):
        user_answer = user_answers.get(str(i))
        correct_answer = q.get("answer")
        is_correct = None if user_answer == "Times Up" else user_answer == correct_answer
        explanation = q.get("explanation", "Explanation not found.")

        detailed_results.append({
            'question': {
                'question': q.get('question'),
                'options': {chr(65 + j): opt for j, opt in enumerate(q.get('options', []))},
                'correct_answer': correct_answer
            },
            'user_answer': user_answer,
            'is_correct': is_correct,
            'ai_explanation': explanation
        })

    rendered = render_template('result_pdf.html',
                                quiz=quiz,
                                results=detailed_results,
                                user=user,
                                score=result['score'],
                                time_taken=result['duration'],
                                completed_at=result['timestamp'])

    pdf_stream = io.BytesIO()
    pisa_status = pisa.CreatePDF(rendered, dest=pdf_stream)

    if pisa_status.err:
        return "PDF generation failed", 500

    response = make_response(pdf_stream.getvalue())
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = f'attachment; filename=Quiz_Result_{quiz_id}.pdf'
    return response
@app.route('/quiz_builder/<int:quiz_id>', methods=['GET', 'POST'])
def quiz_builder(quiz_id):
    if not session.get('is_admin'):
        flash("Admins only can access the quiz builder.", "danger")
        return redirect(url_for('home'))

    quizzes = load_json("quizzes.json")
    questions = load_json("questions.json")

    quiz = next((q for q in quizzes if q["quiz_id"] == quiz_id), None)
    if not quiz:
        flash("Quiz not found.", "danger")
        return redirect(url_for('admin_panel'))

    quiz_questions = [q for q in questions if q["quiz_id"] == quiz_id]

    return render_template("quiz_builder.html", quiz=quiz, questions=quiz_questions)
@app.route('/quiz_builder/<int:quiz_id>/delete/<int:q_index>', methods=['POST'])
def delete_question(quiz_id, q_index):
    all_questions = load_json('questions.json')
    updated_questions = []

    current_index = 0
    for q in all_questions:
        if q['quiz_id'] == quiz_id:
            if current_index != q_index:
                updated_questions.append(q)
            current_index += 1
        else:
            updated_questions.append(q)

    save_json('questions.json', updated_questions)

    # 🔁 Mark quiz as unpublished
    quizzes = load_json(QUIZZES_FILE)
    for quiz in quizzes:
        if quiz['quiz_id'] == quiz_id:
            quiz['is_published'] = False
            break
    save_json(QUIZZES_FILE, quizzes)

    flash('Question deleted. Quiz is now unpublished.', 'info')
    return redirect(url_for('quiz_builder', quiz_id=quiz_id))


@app.route('/quiz_builder/<int:quiz_id>/edit_question/<int:q_index>', methods=['GET', 'POST'])
def edit_question(quiz_id, q_index):
    questions = load_json('questions.json')

    quiz_questions = [q for q in questions if q["quiz_id"] == quiz_id]
    if q_index < 0 or q_index >= len(quiz_questions):
        flash("Invalid question index.", "danger")
        return redirect(url_for('quiz_builder', quiz_id=quiz_id))

    question = quiz_questions[q_index]

    if request.method == 'POST':
        # Update question
        question['question'] = request.form['question']
        question['options'] = request.form.getlist('options')
        question['answer'] = request.form['answer']

        save_json('questions.json', questions)

        # 🔁 Mark quiz as unpublished
        quizzes = load_json(QUIZZES_FILE)
        for quiz in quizzes:
            if quiz['quiz_id'] == quiz_id:
                quiz['is_published'] = False
                break
        save_json(QUIZZES_FILE, quizzes)

        flash("Question updated. Quiz is now unpublished.", 'info')
        return redirect(url_for('quiz_builder', quiz_id=quiz_id))

    return render_template('edit_question.html', quiz_id=quiz_id, q_index=q_index, question=question)


@app.route('/quiz_builder/<int:quiz_id>/add', methods=['GET', 'POST'])
def add_question(quiz_id):
    if 'user' not in session or not session.get('is_admin'):
        flash("Only admins can add questions.", "danger")
        return redirect(url_for('login'))

    quizzes = load_json(QUIZZES_FILE)
    quiz = next((q for q in quizzes if q['quiz_id'] == quiz_id), None)
    if not quiz:
        flash("Quiz not found.", "danger")
        return redirect(url_for('admin_panel'))

    if request.method == 'POST':
        q_text = request.form.get("question").strip()
        options = [request.form.get(f"option{i}").strip() for i in range(4)]
        answer = request.form.get("answer")
        explanation = request.form.get("explanation").strip()

        correct_index = ord(answer.upper()) - 65 if answer and answer.upper() in 'ABCD' else None
        if correct_index is None or correct_index >= len(options):
            flash("Invalid correct answer option.", "danger")
            return redirect(request.url)

        # ✅ Load existing questions and check for duplicates
        questions = load_json(QUESTIONS_FILE)
        for q in questions:
            if q['quiz_id'] == quiz_id and q['question'].strip().lower() == q_text.lower():
                flash("This question already exists for this quiz.", "warning")
                return redirect(request.url)

        new_question = {
            "id": str(uuid.uuid4()),
            "quiz_id": quiz_id,
            "question": q_text,
            "options": options,
            "answer": answer.upper(),
            "explanation": explanation
        }

        questions.append(new_question)
        save_json(QUESTIONS_FILE, questions)

         # 🔁 Mark quiz as unpublished
        quizzes = load_json(QUIZZES_FILE)
        for q in quizzes:
            if q['quiz_id'] == quiz_id:
                q['is_published'] = False
                break
        save_json(QUIZZES_FILE, quizzes)


        flash("New question added successfully! Quiz marked as unpublished.", "info")
        return redirect(url_for('quiz_builder', quiz_id=quiz_id))

    return render_template("add_question.html", quiz=quiz)

@app.route('/select_topic', methods=['GET', 'POST'])
def select_topic():
    quizzes = load_json(QUIZZES_FILE)
    topics = sorted(set(q.get("topic", "Untitled") for q in quizzes if "topic" in q))

    if request.method == 'POST':
        selected_topic = request.form.get('topic')
        return redirect(url_for('dashboard', topic=selected_topic))

    return render_template('select_topic.html', topics=topics)

if __name__ == '__main__':
    app.run(debug=True)

