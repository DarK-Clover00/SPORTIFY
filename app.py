from flask import Flask, render_template, request, redirect, url_for, flash, Response, jsonify
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from models_ai import db, CoachStances
import cv_engine
import os
import json

app = Flask(__name__)
app.config['SECRET_KEY'] = 'sportify_secret_key_prototype'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///sportify.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

with app.app_context():
    db.create_all()

# --- Local Data Storage ---
DATA_FILE = 'data.json'

def load_data():
    if not os.path.exists(DATA_FILE):
        return {
            "users": {},
            "courses": [],
            "pose_models": [],
            "saved_videos": []
        }
    with open(DATA_FILE, 'r') as f:
        data = json.load(f)
        if "saved_videos" not in data:
            data["saved_videos"] = []
        return data

def save_data(data):
    with open(DATA_FILE, 'w') as f:
        json.dump(data, f, indent=4)

db_data = load_data()

# --- User Model ---
class User(UserMixin):
    def __init__(self, user_data):
        self.id = str(user_data.get('id', ''))
        self.name = user_data.get('name', '')
        self.role = user_data.get('role', 'athlete')
        self.age = user_data.get('age', '')
        self.experience = user_data.get('experience', '')
        self.categories = user_data.get('categories', '')
        self.email = user_data.get('email', '')
        self.password_hash = user_data.get('password_hash', '')
        self.is_verified = user_data.get('is_verified', False)

login_manager = LoginManager(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    user_data = db_data['users'].get(str(user_id))
    if user_data:
        return User(user_data)
    return None

def get_user_by_email(email):
    for u in db_data['users'].values():
        if u['email'] == email:
            return User(u)
    return None

# --- Routes ---
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')

        if password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return redirect(url_for('register'))

        if get_user_by_email(email):
            flash('Email already exists.', 'danger')
            return redirect(url_for('register'))

        user_id = str(len(db_data['users']) + 1)
        new_user = {
            "id": user_id,
            "name": request.form.get('name'),
            "role": request.form.get('role'),
            "age": request.form.get('age'),
            "experience": request.form.get('experience'),
            "categories": request.form.get('categories'),
            "email": email,
            "password_hash": generate_password_hash(password),
            "is_verified": True # Auto verify for prototype
        }
        
        db_data['users'][user_id] = new_user
        save_data(db_data)

        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('login'))

    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        user = get_user_by_email(email)
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            if user.role == 'coach':
                return redirect(url_for('coach_dashboard'))
            else:
                return redirect(url_for('athlete_dashboard'))
        else:
            flash('Login failed. Check your email and password.', 'danger')

    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

@app.route('/coach_dashboard')
@login_required
def coach_dashboard():
    if current_user.role != 'coach':
        return redirect(url_for('athlete_dashboard'))
    return render_template('coach_dashboard.html')

@app.route('/athlete_dashboard')
@login_required
def athlete_dashboard():
    if current_user.role != 'athlete':
        return redirect(url_for('coach_dashboard'))
    courses = db_data['courses']
    return render_template('athlete_dashboard.html', courses=courses)

# AI Motion Endpoints
@app.route('/ai_motion_coach')
@login_required
def ai_motion_coach():
    if current_user.role != 'coach':
        return redirect(url_for('index'))
    # Filter courses by this coach
    coach_courses = [c for c in db_data['courses'] if str(c.get('coach_id')) == str(current_user.id)]
    
    # Auto-generate 5 dummy courses for different sports if the coach has no courses
    if not coach_courses:
        dummy_sports = [
            ("Cricket Batting Stance", "Cricket"),
            ("Football Free Kick Form", "Football"),
            ("Tennis Serve Posture", "Tennis"),
            ("Basketball Free Throw", "Basketball"),
            ("Golf Swing Baseline", "Golf")
        ]
        
        for title, category in dummy_sports:
            dummy_course = {
                "id": str(len(db_data['courses']) + 1),
                "title": title,
                "category": category,
                "coach_id": current_user.id,
                "video_url": "",
                "likes": 0
            }
            db_data['courses'].append(dummy_course)
            coach_courses.append(dummy_course)
            
        save_data(db_data)
        
    return render_template('ai_motion_coach.html', courses=coach_courses)

@app.route('/video_feed_coach')
@login_required
def video_feed_coach():
    """Video streaming route for Coach recording perfect pose."""
    return Response(cv_engine.get_coach_pose_stream(current_user.id),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/ai_motion_athlete/<course_id>')
@login_required
def ai_motion_athlete(course_id):
    if current_user.role != 'athlete':
        return redirect(url_for('index'))
    return render_template('ai_motion_athlete.html', course_id=course_id)

@app.route('/video_feed_athlete/<course_id>')
@login_required
def video_feed_athlete(course_id):
    """Video streaming route for Athlete comparing pose."""
    model = next((m for m in reversed(db_data['pose_models']) if str(m.get('course_id')) == str(course_id)), None)
    stances_json = model.get('stances_data') if model else None
    
    return Response(cv_engine.get_athlete_pose_stream(stances_json, current_user.id),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/api/start_timer', methods=['POST'])
@login_required
def start_timer():
    if current_user.role != 'coach':
        return jsonify({"error": "Unauthorized"}), 403
    return jsonify(cv_engine.trigger_stance_record(current_user.id))

@app.route('/api/save_model', methods=['POST'])
@login_required
def save_model():
    if current_user.role != 'coach':
        return jsonify({"error": "Unauthorized"}), 403
        
    data = request.get_json()
    course_id = str(data.get('course_id'))
    stances_tuple = cv_engine.end_coach_session(current_user.id)
    
    if not stances_tuple:
        return jsonify({"error": "No stances recorded"}), 400
        
    # cv_engine.end_coach_session now structure to return [(angles_dict, xyz_dict)]
    if len(stances_tuple) > 0:
        for stance in stances_tuple:
            angles = stance.get('angles', {})
            xyz = stance.get('xyz', {})
            
            new_record = CoachStances(
                coach_id=str(current_user.id),
                course_id=course_id,
                angles_data=angles,
                xyz_data=xyz
            )
            db.session.add(new_record)
            
        db.session.commit()
    
    return jsonify({"success": True, "message": "Model saved successfully to StanceLibrary SQLite"})

@app.route('/api/upload_recorded_video', methods=['POST'])
@login_required
def upload_recorded_video():
    if current_user.role != 'coach':
        return jsonify({"error": "Unauthorized"}), 403
        
    if 'video' not in request.files:
        return jsonify({"error": "No video file found"}), 400
        
    video_file = request.files['video']
    title = request.form.get('title', 'Untitled Video')
    
    if video_file.filename == '':
        return jsonify({"error": "No selected file"}), 400
        
    upload_dir = os.path.join(app.root_path, 'static', 'uploads', 'videos')
    os.makedirs(upload_dir, exist_ok=True)
    
    # Generate unique ID and MP4 filename
    video_id = len(db_data['saved_videos']) + 1
    # Save as .mp4 mapping
    filename = f"video_{current_user.id}_{video_id}.mp4"
    filepath = os.path.join(upload_dir, filename)
    
    video_file.save(filepath)
    
    # Create the Saved Video Entry
    new_video = {
        "id": video_id,
        "coach_id": current_user.id,
        "title": title,
        "video_url": f"/static/uploads/videos/{filename}",
        "created_at": "Just now"
    }
    
    db_data['saved_videos'].append(new_video)
    save_data(db_data)
            
    return jsonify({"success": True, "message": "Video saved in your Library", "url": new_video['video_url']})

@app.route('/api/saved_videos', methods=['GET'])
@login_required
def get_saved_videos():
    if current_user.role != 'coach':
        return jsonify({"error": "Unauthorized"}), 403
    
    # Return videos descending
    vids = [v for v in reversed(db_data['saved_videos']) if str(v.get('coach_id')) == str(current_user.id)]
    return jsonify({"videos": vids})

@app.route('/api/update_video_title', methods=['POST'])
@login_required
def update_video_title():
    if current_user.role != 'coach':
        return jsonify({"error": "Unauthorized"}), 403
        
    data = request.get_json()
    video_id = str(data.get('video_id'))
    title = data.get('title', '')
    
    if not title:
        return jsonify({"error": "Title cannot be empty"}), 400
        
    for v in db_data['saved_videos']:
        if str(v.get('id')) == video_id and str(v.get('coach_id')) == str(current_user.id):
            v['title'] = title
            save_data(db_data)
            return jsonify({"success": True, "message": "Title updated"})
            
    return jsonify({"error": "Video not found or unauthorized"}), 404

# -------------------------------------------------------------------
# Floating AI Chatbot API Endpoint
# -------------------------------------------------------------------
@app.route('/api/chat', methods=['POST'])
def api_chat():
    data = request.get_json()
    user_message = data.get('message', '')

    if not user_message:
        return jsonify({'error': 'Message is empty'}), 400

    user_name = current_user.name if current_user.is_authenticated else "Guest"
    user_role = current_user.role if current_user.is_authenticated else "guest"

    try:
        msg_lower = user_message.lower()
        reply = ""

        # ------------- Offline Logic for GUESTS -------------
        if user_role == "guest":
            if any(word in msg_lower for word in ['hi', 'hello', 'hey', 'start']):
                reply = "Hi there! I am the Sportify AI Assistant. Sportify is a platform connecting athletes with top-tier coaches, providing AI posture analysis and personalized training splits. How can I help you today?"
            elif any(word in msg_lower for word in ['what is', 'about', 'sportify', 'features']):
                reply = "Sportify offers personalized courses, video analysis for posture correction, and tailored fitness splits. Sign up to get started!"
            elif 'athlete' in msg_lower:
                reply = "As an Athlete, you can enroll in courses, receive real-time MediaPipe motion correction, and join offline tournaments. Create an account to leap forward!"
            elif 'coach' in msg_lower:
                reply = "As a Coach, you can upload courses, analyze athlete metrics, and create perfect AI pose models to train your students globally."
            else:
                reply = "I'm currently in offline mode. Please log in or sign up to access personalized training plans and AI feedback! You can ask me 'what is sportify' or 'how do coaches use the app'."

        # ------------- Offline Logic for ATHLETES -------------
        elif user_role == "athlete":
            if any(word in msg_lower for word in ['hi', 'hello', 'hey']):
                reply = f"Hi {user_name}! Ready to train? Are you looking for a workout split, posture advice, or a new course today?"
            elif any(word in msg_lower for word in ['split', 'workout', 'plan', 'routine']):
                reply = "Since you want to focus on overall fitness, I recommend a Push/Pull/Legs split to ensure adequate recovery. Remember to warm up for 10 minutes before every session! Which sport are you focusing on?"
            elif 'cricket' in msg_lower:
                reply = "For Cricket, you need explosive core strength and rotation. Let's focus on a 3-day split: Strength + Agility + Core mobility."
            elif 'football' in msg_lower:
                reply = "For Football, agility and endurance are key. I suggest 2 days of lower body power training and 2 days of speed/endurance work."
            elif any(word in msg_lower for word in ['posture', 'form', 'knee', 'squat', 'technique']):
                reply = "I noticed your knee might be bending inward during lower-body movements. Try focusing on keeping your knees aligned with your toes to prevent injury."
            elif any(word in msg_lower for word in ['tired', 'sore', 'pain', 'hurt', 'recovery']):
                reply = "Safety first! If you are feeling unusually sore or in pain, take a rest day. Hydrate, focus on light mobility, and consult a professional if the pain persists."
            else:
                reply = f"That sounds great, {user_name}! Keep pushing your limits. Ask me for a specific 'fitness split' or 'posture advice'."

        # ------------- Offline Logic for COACHES -------------
        elif user_role == "coach":
            if any(word in msg_lower for word in ['hi', 'hello', 'hey']):
                reply = f"Hello Coach {user_name}! We have athletes ready to learn. Do you need help uploading a new pose model or creating courses?"
            elif any(word in msg_lower for word in ['upload', 'video', 'pose', 'model']):
                reply = "To train the AI, navigate to your Upload Video section. Record exactly how the movement should be performed. The system will extract your key points (like elbows and knees) as the baseline!"
            elif any(word in msg_lower for word in ['athlete', 'manage', 'progress', 'analytics']):
                reply = "You can view your athletes' progress in the dashboard analytics. I recommend reaching out to students who have lower posture scores to offer specific encouragement."
            elif any(word in msg_lower for word in ['split', 'plan']):
                reply = "Looking to assign a plan? An Upper/Lower split is highly effective for intermediate athletes training 4 days a week."
            else:
                reply = "I'm here to assist you, Coach. Ask me how to 'upload a pose model' or 'how to check analytics'."

        # ------------- Catch-all -------------
        if not reply:
             reply = "I didn't quite catch that. Could you rephrase? (Offline prototype mode active)."

        return jsonify({'reply': reply})

    except Exception as e:
        print(f"Chatbot Error: {e}")
        return jsonify({'error': 'Sorry, the offline Assistant encountered an error.'}), 500

if __name__ == '__main__':
    # Initialize some dummy course if empty
    if len(db_data['courses']) == 0:
        db_data['courses'].append({
            "id": "1",
            "title": "Cricket Batting Standard",
            "category": "Cricket",
            "coach_id": "1",
            "video_url": "",
            "likes": 120
        })
        save_data(db_data)
        
    app.run(debug=True, port=5000)
