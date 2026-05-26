from flask import Flask, render_template, request, redirect, url_for, session
import json, random
from datetime import timedelta

app = Flask(__name__)
app.secret_key = 'adaptive_secret'
app.permanent_session_lifetime = timedelta(minutes=10)

@app.route('/')
def home():
    return redirect(url_for('adaptive_quiz'))

@app.route('/adaptive_quiz')
def adaptive_quiz():
    with open('adaptive_questions.json') as f:
        questions = json.load(f)

    easy_qs = [q for q in questions if q['difficulty'] == 'easy']
    first_q = random.choice(easy_qs)
    session['adaptive_history'] = [first_q['id']]
    session['adaptive_correct'] = []

    return render_template('adaptive_quiz.html', question=first_q)

@app.route('/adaptive_next', methods=['POST'])
def adaptive_next():
    user_answer = request.form.get('answer')
    question_id = int(request.form.get('question_id'))

    with open('adaptive_questions.json') as f:
        questions = json.load(f)

    current_q = next((q for q in questions if q['id'] == question_id), None)

    asked = session.get('adaptive_history', [])

    # Check correctness
    is_correct = user_answer == current_q['answer']
    if is_correct:
        session['adaptive_correct'].append(question_id)

    # Choose next difficulty based on rules:
    if current_q['difficulty'] == 'easy':
        next_diff = 'medium' if is_correct else 'easy'
    elif current_q['difficulty'] == 'medium':
        next_diff = 'hard' if is_correct else 'easy'
    else:  # hard
        next_diff = 'hard' if is_correct else 'medium'

    # Pick next question
    next_qs = [q for q in questions if q['difficulty'] == next_diff and q['id'] not in asked]

    if not next_qs:
        return redirect(url_for('adaptive_result'))

    next_q = random.choice(next_qs)
    asked.append(next_q['id'])
    session['adaptive_history'] = asked

    return render_template('adaptive_quiz.html', question=next_q)

@app.route('/adaptive_result')
def adaptive_result():
    score = len(session.get('adaptive_correct', []))
    total = len(session.get('adaptive_history', []))
    return render_template('adaptive_result.html', score=score, total=total)

if __name__ == '__main__':
    app.run(debug=True)
