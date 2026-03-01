import cv2
import mediapipe as mp
import numpy as np
import json
import math
import time

# --- INITIALIZATION ---
mp_pose = mp.solutions.pose
mp_drawing = mp.solutions.drawing_utils

# Local storage for recorded stances
SESSION_STANCES = []
CURRENT_STATE = "IDLE"  # IDLE, COUNTING, TRAINING
TIMER_START = 0

def calculate_angle(a, b, c):
    """Calculates the 2D angle between three points [x, y]."""
    a, b, c = np.array(a), np.array(b), np.array(c)
    radians = np.arctan2(c[1]-b[1], c[0]-b[0]) - np.arctan2(a[1]-b[1], a[0]-b[0])
    angle = np.abs(radians * 180.0 / np.pi)
    return 360 - angle if angle > 180.0 else angle

def detect_object(landmarks):
    """Detects if wrists are close (heuristic for holding a bat/bottle)."""
    try:
        l_wrist = [landmarks[mp_pose.PoseLandmark.LEFT_WRIST.value].x, landmarks[mp_pose.PoseLandmark.LEFT_WRIST.value].y]
        r_wrist = [landmarks[mp_pose.PoseLandmark.RIGHT_WRIST.value].x, landmarks[mp_pose.PoseLandmark.RIGHT_WRIST.value].y]
        dist = math.sqrt((l_wrist[0] - r_wrist[0])**2 + (l_wrist[1] - r_wrist[1])**2)
        return "Bat/Bottle Detected" if dist < 0.15 else "No object"
    except:
        return "No object"

def extract_key_angles(landmarks):
    """Extracts joint angles for arms, legs, and spine."""
    def get_coords(landmark):
        return [landmark.x, landmark.y]
    
    angles = {}
    try:
        l_sh, l_el, l_wr = get_coords(landmarks[11]), get_coords(landmarks[13]), get_coords(landmarks[15])
        r_sh, r_el, r_wr = get_coords(landmarks[12]), get_coords(landmarks[14]), get_coords(landmarks[16])
        l_hip, l_kn, l_ank = get_coords(landmarks[23]), get_coords(landmarks[25]), get_coords(landmarks[27])
        r_hip, r_kn, r_ank = get_coords(landmarks[24]), get_coords(landmarks[26]), get_coords(landmarks[28])

        angles['left_elbow'] = calculate_angle(l_sh, l_el, l_wr)
        angles['right_elbow'] = calculate_angle(r_sh, r_el, r_wr)
        angles['left_knee'] = calculate_angle(l_hip, l_kn, l_ank)
        angles['right_knee'] = calculate_angle(r_hip, r_kn, r_ank)
        angles['spine_flexion'] = calculate_angle(l_sh, l_hip, l_kn)
    except: pass
    return angles

def compare_angles(athlete_angles, coach_angles):
    """Calculates accuracy and generates feedback text."""
    feedback_msgs = []
    total_dev, count = 0, 0
    for joint, a_angle in athlete_angles.items():
        if joint in coach_angles:
            diff = abs(a_angle - coach_angles[joint])
            total_dev += diff
            count += 1
            if diff <= 7: status, color = ("Correct", (0, 255, 0))
            elif diff <= 15: status, color = (f"Adjust {joint}", (0, 255, 255))
            else: status, color = (f"Fix {joint}!", (0, 0, 255))
            feedback_msgs.append((status, color))
    accuracy = max(0, 100 - (total_dev / max(1, count))) if count > 0 else 0
    return feedback_msgs, accuracy

# --- MAIN LOOP ---
def run_local_system():
    global CURRENT_STATE, TIMER_START, SESSION_STANCES
    cap = cv2.VideoCapture(0)
    athlete_idx = 0
    success_frames = 0

    with mp_pose.Pose(min_detection_confidence=0.5, min_tracking_confidence=0.5) as pose:
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret: break

            image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = pose.process(image)
            image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)

            display_text = "Press 'R' to Record Stance | 'T' to Start Training"
            text_color = (255, 255, 255)

            if results.pose_landmarks:
                landmarks = results.pose_landmarks.landmark
                mp_drawing.draw_landmarks(image, results.pose_landmarks, mp_pose.POSE_CONNECTIONS)
                
                # --- STATE: COUNTING (Coach Recording) ---
                if CURRENT_STATE == "COUNTING":
                    time_left = TIMER_START - time.time()
                    if time_left > 0:
                        display_text = f"GET READY! Recording in {int(time_left)+1}s..."
                        text_color = (0, 165, 255)
                    else:
                        angles = extract_key_angles(landmarks)
                        obj = detect_object(landmarks)
                        SESSION_STANCES.append({"angles": angles, "object": obj})
                        CURRENT_STATE = "IDLE"
                        print(f"Stance {len(SESSION_STANCES)} Recorded!")

                # --- STATE: TRAINING (Athlete Mode) ---
                elif CURRENT_STATE == "TRAINING":
                    if athlete_idx < len(SESSION_STANCES):
                        target = SESSION_STANCES[athlete_idx]
                        current_angles = extract_key_angles(landmarks)
                        feedback, accuracy = compare_angles(current_angles, target['angles'])
                        
                        # Display feedback
                        cv2.putText(image, f"Target Stance {athlete_idx+1} | Acc: {int(accuracy)}%", (10, 70), 1, 1.5, (255,255,255), 2)
                        y_off = 100
                        for msg, color in feedback:
                            cv2.putText(image, msg, (10, y_off), 1, 1.2, color, 2)
                            y_off += 30

                        # Progress logic
                        if accuracy > 85:
                            success_frames += 1
                            if success_frames > 20:
                                athlete_idx += 1
                                success_frames = 0
                        else: success_frames = 0
                    else:
                        display_text = "ALL STANCES COMPLETED!"
                        text_color = (0, 255, 0)

            # UI Bar
            cv2.rectangle(image, (0, 0), (640, 40), (0, 0, 0), -1)
            cv2.putText(image, display_text, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, text_color, 2)
            
            cv2.imshow('AI Motion Local System', image)

            # Keyboard Controls
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'): break
            if key == ord('r'): 
                CURRENT_STATE = "COUNTING"
                TIMER_START = time.time() + 5.0
            if key == ord('t'):
                if SESSION_STANCES:
                    CURRENT_STATE = "TRAINING"
                    athlete_idx = 0
                else:
                    print("No stances recorded yet!")

    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    run_local_system()