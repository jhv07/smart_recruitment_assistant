from flask import Flask, request, render_template, session, redirect, url_for, flash
import os
import docx2txt
import PyPDF2
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from functools import wraps
from datetime import datetime, date
import numpy as np

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'uploads/'
app.config['SECRET_KEY'] = 'your_super_secret_key'

# --- Demo Users ---
# In a real application, this would be a database.
USERS = {
    "recruiter@test.com": {"password": "123", "role": "recruiter"},
    "user@test.com": {"password": "123", "role": "user"}
}

# --- Scheduled Interviews Storage ---
SCHEDULED_INTERVIEWS = []


# --- Helper Functions ---

def extract_text(file_path):
    if file_path.endswith('.pdf'):
        text = ""
        with open(file_path, 'rb') as file:
            reader = PyPDF2.PdfReader(file)
            for page in reader.pages:
                text += page.extract_text()
        return text
    elif file_path.endswith('.docx'):
        return docx2txt.process(file_path)
    elif file_path.endswith('.txt'):
        with open(file_path, 'r', encoding='utf-8') as file:
            return file.read()
    return ""


# --- Decorators for Route Protection ---

def login_required(role="any"):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'user' not in session:
                return redirect(url_for('login'))
            if role != "any" and session['user']['role'] != role:
                flash("You do not have permission to access this page.", "danger")
                # Redirect based on actual role to prevent being stuck
                if session['user']['role'] == 'recruiter':
                    return redirect(url_for('recruiter_dashboard'))
                else:
                    return redirect(url_for('user_dashboard'))
            return f(*args, **kwargs)

        return decorated_function

    return decorator


# --- Routes ---

@app.route("/")
def home():
    if 'user' in session:
        if session['user']['role'] == 'recruiter':
            return redirect(url_for('recruiter_dashboard'))
        else:
            return redirect(url_for('user_dashboard'))
    return redirect(url_for('login'))


@app.route("/login", methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        user = USERS.get(email)
        if user and user['password'] == password:
            session['user'] = {"email": email, "role": user['role']}
            if user['role'] == 'recruiter':
                return redirect(url_for('recruiter_dashboard'))
            else:
                return redirect(url_for('user_dashboard'))
        else:
            flash("Invalid credentials. Please try again.", "danger")
    return render_template('login.html')


@app.route("/logout")
def logout():
    session.pop('user', None)
    return redirect(url_for('login'))


@app.route("/recruiter/dashboard")
@login_required(role="recruiter")
def recruiter_dashboard():
    return render_template('recruiter_dashboard.html')


@app.route("/user/dashboard")
@login_required(role="user")
def user_dashboard():
    return render_template('user_dashboard.html')


@app.route("/faq")
def faq():
    return render_template('faq.html')


@app.route("/scheduler")
@login_required(role="recruiter")
def scheduler():
    # Calculate stats
    today = date.today()
    total = len(SCHEDULED_INTERVIEWS)
    today_count = sum(1 for i in SCHEDULED_INTERVIEWS if i.get('interview_date') == str(today))

    # Get upcoming interviews (sorted by date)
    upcoming = sorted(SCHEDULED_INTERVIEWS, key=lambda x: (x['interview_date'], x['interview_time']))

    return render_template('scheduler.html',
                           interviews=upcoming,
                           total_interviews=total,
                           today_interviews=today_count,
                           upcoming_interviews=len(
                               [i for i in SCHEDULED_INTERVIEWS if i.get('interview_date') >= str(today)]))


@app.route("/schedule_interview", methods=['POST'])
@login_required(role="recruiter")
def schedule_interview():
    try:
        interview_data = {
            'id': len(SCHEDULED_INTERVIEWS) + 1,
            'candidate_name': request.form['candidate_name'],
            'candidate_email': request.form['candidate_email'],
            'position': request.form['position'],
            'interview_date': request.form['interview_date'],
            'interview_time': request.form['interview_time'],
            'interview_mode': request.form['interview_mode'],
            'meeting_link': request.form.get('meeting_link', ''),
            'notes': request.form.get('notes', ''),
            'scheduled_by': session['user']['email'],
            'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }

        SCHEDULED_INTERVIEWS.append(interview_data)

        flash("Interview scheduled successfully!", "success")
        return redirect(url_for('scheduler'))
    except Exception as e:
        flash(f"Error: {str(e)}", "danger")
        return redirect(url_for('scheduler'))


@app.route("/cancel_interview", methods=['POST'])
@login_required(role="recruiter")
def cancel_interview():
    try:
        interview_id = int(request.form['id'])
        global SCHEDULED_INTERVIEWS
        SCHEDULED_INTERVIEWS = [i for i in SCHEDULED_INTERVIEWS if i['id'] != interview_id]
        flash("Interview cancelled successfully!", "success")
        return redirect(url_for('scheduler'))
    except Exception as e:
        flash(f"Error: {str(e)}", "danger")
        return redirect(url_for('scheduler'))


@app.route("/resume_builder")
@login_required(role="user")
def resume_builder():
    return render_template('resume_builder.html')

@app.route("/applications")
@login_required(role="user")
def applications():
    return render_template('applications.html')


@app.route("/notifications")
@login_required(role="user")
def notifications():
    return render_template('notifications.html')


@app.route("/update_password", methods=['POST'])
@login_required(role="user")
def update_password():
    try:
        current_password = request.form.get('current_password')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')

        # Validate passwords match
        if new_password != confirm_password:
            flash("New passwords do not match!", "danger")
            return redirect(url_for('settings'))

        # Validate password length
        if len(new_password) < 8:
            flash("Password must be at least 8 characters long!", "danger")
            return redirect(url_for('settings'))

        # In a real app, you would verify current password and update in database
        # For demo purposes with USERS dict:
        user_email = session['user']['email']
        if USERS[user_email]['password'] != current_password:
            flash("Current password is incorrect!", "danger")
            return redirect(url_for('settings'))

        USERS[user_email]['password'] = new_password
        flash("Password updated successfully!", "success")
        return redirect(url_for('settings'))
    except Exception as e:
        flash(f"Error: {str(e)}", "danger")
        return redirect(url_for('settings'))


@app.route("/update_notifications", methods=['POST'])
@login_required(role="user")
def update_notifications():
    try:
        # In a real app, you would save these preferences to database
        email_notifications = request.form.get('email_notifications') == 'on'
        task_reminders = request.form.get('task_reminders') == 'on'
        weekly_summary = request.form.get('weekly_summary') == 'on'
        marketing_emails = request.form.get('marketing_emails') == 'on'

        flash("Notification preferences updated successfully!", "success")
        return redirect(url_for('settings'))
    except Exception as e:
        flash(f"Error: {str(e)}", "danger")
        return redirect(url_for('settings'))


@app.route("/update_privacy", methods=['POST'])
@login_required(role="user")
def update_privacy():
    try:
        # In a real app, you would save these preferences to database
        profile_visibility = request.form.get('profile_visibility') == 'on'
        show_email = request.form.get('show_email') == 'on'
        task_activity = request.form.get('task_activity') == 'on'
        data_collection = request.form.get('data_collection') == 'on'

        flash("Privacy settings updated successfully!", "success")
        return redirect(url_for('settings'))
    except Exception as e:
        flash(f"Error: {str(e)}", "danger")
        return redirect(url_for('settings'))


@app.route("/delete_account")
@login_required(role="user")
def delete_account():
    try:
        user_email = session['user']['email']
        # In a real app, you would delete user from database
        # For demo purposes, just log them out
        session.pop('user', None)
        flash("Account deleted successfully. We're sorry to see you go!", "info")
        return redirect(url_for('login'))
    except Exception as e:
        flash(f"Error: {str(e)}", "danger")
        return redirect(url_for('settings'))

@app.route("/settings")
@login_required(role="user")
def settings():
    return render_template('settings.html')


@app.route("/update_settings", methods=['POST'])
@login_required(role="user")
def update_settings():
    try:
        # Here you would update user settings in database
        flash("Settings updated successfully!", "success")
        return redirect(url_for('settings'))
    except Exception as e:
        flash(f"Error: {str(e)}", "danger")
        return redirect(url_for('settings'))


@app.route('/matcher', methods=['POST'])
@login_required(role="recruiter")
def matcher():
    job_description = request.form['job_description']
    resume_files = request.files.getlist('resumes')

    # New filter criteria from the form
    min_cgpa = request.form.get('min_cgpa')
    min_experience = request.form.get('min_experience')

    # logic to be used here to use min_cgpa and min_experience
    # For now, we will just pass them back to the template

    resumes_text = []
    saved_filenames = []
    for resume_file in resume_files:
        if resume_file.filename == '':
            continue
        filename = os.path.join(app.config['UPLOAD_FOLDER'], resume_file.filename)
        resume_file.save(filename)
        resumes_text.append(extract_text(filename))
        saved_filenames.append(resume_file.filename)

    if not resumes_text or not job_description:
        flash("Please upload resumes and enter a job description.", "warning")
        return redirect(url_for('recruiter_dashboard'))

    vectorizer = TfidfVectorizer().fit_transform([job_description] + resumes_text)
    vectors = vectorizer.toarray()

    job_vector = vectors[0]
    resume_vectors = vectors[1:]

    similarities = cosine_similarity([job_vector], resume_vectors)[0]

    # ========== DEBUG PRINTING ==========
    print("\n" + "="*60)
    print("JOB VECTOR")
    print("="*60)
    print(f"Shape: {job_vector.shape}")
    print(f"Type: {type(job_vector)}")
    print(f"Non-zero elements: {np.count_nonzero(job_vector)}")
    print(f"First 20 elements: {job_vector[:20]}")
    print(f"Max value: {np.max(job_vector):.4f}, Min value: {np.min(job_vector):.4f}")
    print("="*60)

    print("\n" + "="*60)
    print("RESUME VECTORS")
    print("="*60)
    print(f"Shape: {resume_vectors.shape}")
    print(f"Type: {type(resume_vectors)}")
    print(f"Number of resumes: {len(resume_vectors)}")
    print(f"Non-zero elements per resume:")
    for idx, resume in enumerate(resume_vectors):
        print(f"  Resume {idx+1} ({saved_filenames[idx]}): {np.count_nonzero(resume)} non-zero elements")
    print("="*60)

    print("\n" + "="*60)
    print("SIMILARITIES")
    print("="*60)
    print(f"Shape: {similarities.shape}")
    print(f"Type: {type(similarities)}")
    print(f"Number of similarity scores: {len(similarities)}")
    print("\nSimilarity scores for each resume:")
    for idx, score in enumerate(similarities):
        print(f"  {saved_filenames[idx]}: {score:.4f} ({score*100:.2f}%)")
    print("="*60 + "\n")


    top_indices = similarities.argsort()[-5:][::-1]
    top_resumes = [saved_filenames[i] for i in top_indices]
    similarity_scores = [round(similarities[i] * 100, 2) for i in top_indices]

    results = {
        'message': "Top 5 matching resumes:",
        'top_resumes': top_resumes,
        'similarity_scores': similarity_scores
    }

    return render_template('recruiter_dashboard.html', results=results)


if __name__ == '__main__':
    if not os.path.exists(app.config['UPLOAD_FOLDER']):
        os.makedirs(app.config['UPLOAD_FOLDER'])
    app.run(debug=True)