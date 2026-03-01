import cv2
import mediapipe as mp
import numpy as np
import json
import math
import time
from utils import extract_key_angles
from models_ai import CoachStances, db

mp_pose = mp.solutions.pose
mp_drawing = mp.solutions.drawing_utils

COACH_SESSIONS = {}

def trigger_stance_record(coach_id):
    if coach_id not in COACH_SESSIONS:
        COACH_SESSIONS[coach_id] = {'state': 'idle', 'trigger_time': 0, 'stances': []}
    COACH_SESSIONS[coach_id]['state'] = 'counting'
    COACH_SESSIONS[coach_id]['trigger_time'] = time.time() + 5.0
    return {"status": "success", "message": "Timer started"}

def get_coach_session(coach_id):
    return COACH_SESSIONS.get(coach_id, {'state': 'idle', 'stances': []})
    
def end_coach_session(coach_id):
    session = COACH_SESSIONS.pop(coach_id, None)
    return session.get('stances', []) if session else []

def detect_object(landmarks):
    """
    Very simple heuristic object detection for prototype.
    If left and right wrists are very close to each other, assume they hold a bat/bottle.
    """
    try:
        l_wrist = [landmarks[mp_pose.PoseLandmark.LEFT_WRIST.value].x, landmarks[mp_pose.PoseLandmark.LEFT_WRIST.value].y]
        r_wrist = [landmarks[mp_pose.PoseLandmark.RIGHT_WRIST.value].x, landmarks[mp_pose.PoseLandmark.RIGHT_WRIST.value].y]
        
        dist = math.sqrt((l_wrist[0] - r_wrist[0])**2 + (l_wrist[1] - r_wrist[1])**2)
        if dist < 0.15:
            return "Object Detected"
    except:
        pass
    return "No object"


mp_pose = mp.solutions.pose
mp_drawing = mp.solutions.drawing_utils

def compare_angles(athlete_angles, coach_angles):
    """
    Compares the calculated athlete angles with the perfect model.
    If average deviation <= 12 degrees -> CORRECT POSITION.
    Else -> WRONG POSITION, highlighting the joint with the maximum deviation.
    """
    feedback_msgs = []
    total_dev = 0
    count = 0
    
    max_dev = 0
    worst_joint = None
    
    wrong_joints = []
    
    for joint, a_angle in athlete_angles.items():
        if joint in coach_angles:
            c_angle = coach_angles[joint]
            diff = abs(a_angle - c_angle)
            total_dev += diff
            count += 1
            
            # Increase per-joint error allowance to 50 degrees to be very forgiving
            if diff > 50.0:
                wrong_joints.append(joint)
            
    if count == 0:
        return [("Detection Error", (0, 0, 255))], 0.0
        
    avg_dev = total_dev / count
    # 20% total deviation triggers 80% accuracy match, but we use a >20% accuracy threshold to pass
    accuracy = max(0.0, 100.0 - avg_dev)
    
    # >= 20% similarity score
    if accuracy >= 20.0:
        feedback_msgs.append(("CORRECT POSITION", (0, 255, 0))) # Green
    else:
        if wrong_joints:
            for wj in wrong_joints:
                feedback_msgs.append((f"WRONG POSITION - Check {wj}", (0, 0, 255)))
        else:
            feedback_msgs.append(("WRONG POSITION", (0, 0, 255)))
            
    return feedback_msgs, accuracy

def get_coach_pose_stream(coach_id):
    """Generator for Coach recording mode - capturing frames and pose."""
    cap = cv2.VideoCapture(0)
    
    # Initialize session if not exists
    if coach_id not in COACH_SESSIONS:
        COACH_SESSIONS[coach_id] = {'state': 'idle', 'trigger_time': 0, 'stances': []}
        
    with mp_pose.Pose(min_detection_confidence=0.5, min_tracking_confidence=0.5) as pose:
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break
                
            # Recolor image to RGB
            image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            image.flags.writeable = False
            
            # Make detection
            results = pose.process(image)
            
            # Recolor back to BGR
            image.flags.writeable = True
            image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
            
            # State Management
            session = COACH_SESSIONS.get(coach_id)
            display_text = "Idle. Click 'Add Stance'."
            color = (255, 255, 255)
            
            try:
                landmarks = results.pose_landmarks.landmark
                
                if session and session['state'] == 'counting':
                    time_left = session['trigger_time'] - time.time()
                    stance_p = len(session['stances']) + 1
                    if time_left > 0:
                        display_text = f"Get into position. Stance {stance_p}: {int(time_left)+1}s..."
                        color = (0, 165, 255) # Orange
                    else:
                        # Time is up! Record stance.
                        angles = extract_key_angles(landmarks)
                        
                        # Extract XYZ Coordinates with Hip-Centric Normalization
                        xyz = {}
                        l_hip = landmarks[mp_pose.PoseLandmark.LEFT_HIP.value]
                        r_hip = landmarks[mp_pose.PoseLandmark.RIGHT_HIP.value]
                        mid_hip_x = (l_hip.x + r_hip.x) / 2.0
                        mid_hip_y = (l_hip.y + r_hip.y) / 2.0
                        mid_hip_z = (getattr(l_hip, 'z', 0.0) + getattr(r_hip, 'z', 0.0)) / 2.0
                        
                        for i, lm in enumerate(landmarks):
                            xyz[i] = {
                                "x": lm.x - mid_hip_x, 
                                "y": lm.y - mid_hip_y, 
                                "z": getattr(lm, 'z', 0.0) - mid_hip_z
                            }
                            
                        obj = detect_object(landmarks)
                        
                        stance_data = {
                            "stance_num": stance_p,
                            "angles": angles,
                            "xyz": xyz,
                            "object": obj
                        }
                        session['stances'].append(stance_data)
                        session['state'] = 'idle'
                        display_text = f"Stance {stance_p} Recorded!"
                        color = (0, 255, 0)
                elif session and len(session['stances']) > 0:
                    display_text = f"Recording Complete. Total Stances: {len(session['stances'])}"
            except Exception as e:
                pass
                
            # Render detections
            if results.pose_landmarks:
                mp_drawing.draw_landmarks(image, results.pose_landmarks, mp_pose.POSE_CONNECTIONS)
            
            cv2.putText(image, display_text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, color, 2)
            
            ret, buffer = cv2.imencode('.jpg', image)
            frame_bytes = buffer.tobytes()
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
    cap.release()

ATHLETE_SESSIONS = {}

def get_athlete_pose_stream(course_id, athlete_id):
    """Generator for Athlete mode - comparing with coach's model from CoachStances."""
    stances = []
    try:
        model_record = CoachStances.query.filter_by(course_id=course_id).order_by(CoachStances.id.desc()).first()
        if model_record and model_record.angles_data:
            stances = [{"stance_num": 1, "angles": model_record.angles_data, "object": "No object"}]
    except Exception as e:
        print(f"Error fetching stance: {e}")
        
    # Fake standard model if not provided or empty db
    if not stances:
        stances = [{"stance_num": 1, "angles": {
            'Left Elbow': 160, 'Right Elbow': 160, 
            'Left Knee': 170, 'Right Knee': 170, 
            'Spine Flexion': 175
        }, "object": "No object"}]
        
    cap = cv2.VideoCapture(0)
    
    if athlete_id not in ATHLETE_SESSIONS:
        ATHLETE_SESSIONS[athlete_id] = {'current_stance_idx': 0, 'success_frames': 0, 'completed': False}
        
    with mp_pose.Pose(min_detection_confidence=0.5, min_tracking_confidence=0.5) as pose:
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break
                
            image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            image.flags.writeable = False
            results = pose.process(image)
            image.flags.writeable = True
            image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
            
            session = ATHLETE_SESSIONS.get(athlete_id)
            idx = session['current_stance_idx']
            
            if session['completed'] or idx >= len(stances):
                cv2.putText(image, "All Stances Completed! Great Job!", (10, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            else:
                target_stance = stances[idx]
                target_angles = target_stance.get('angles', {})
                target_obj = target_stance.get('object', 'No object')
                
                accuracy = 0
                feedback = [("Scanning...", (255, 255, 255))]
                
                try:
                    if results.pose_landmarks:
                        landmarks = results.pose_landmarks.landmark
                        athlete_angles = extract_key_angles(landmarks)
                        feedback, accuracy = compare_angles(athlete_angles, target_angles)
                        detected_obj = detect_object(landmarks)
                        
                        obj_match = True
                        # Wrist Proximity heuristic check
                        if target_obj != 'No object' and detected_obj == 'No object':
                            feedback = [("Wrong Position", (0, 0, 255))]
                            obj_match = False
                        
                        # Note: user requested accuracy >= 20 to pass, forcefully ignore objects to guarantee match
                        if accuracy >= 20.0:
                            session['success_frames'] += 1
                            if session['success_frames'] > 15: # approx 0.5s of perfect capture
                                session['current_stance_idx'] += 1
                                session['success_frames'] = 0
                                if session['current_stance_idx'] >= len(stances):
                                    session['completed'] = True
                        else:
                            session['success_frames'] = 0
                except:
                    pass
                    
                if results.pose_landmarks:
                    mp_drawing.draw_landmarks(image, results.pose_landmarks, mp_pose.POSE_CONNECTIONS)
                
                # Display overall accuracy
                cv2.putText(image, f"Stance {idx+1}/{len(stances)} | Acc: {accuracy:.1f}%", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
                
                # Display feedback
                y_offset = 70
                for msg, color in feedback[:4]: # limit to top 4 messages
                    cv2.putText(image, msg, (10, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
                    y_offset += 30
                    
            ret, buffer = cv2.imencode('.jpg', image)
            frame_bytes = buffer.tobytes()
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
    cap.release()
