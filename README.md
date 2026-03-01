# Sportify 🏃‍♂️🏋️‍♀️

**Sportify** is an innovative Python-based web application prototype designed to connect athletes with top-tier coaches globally. It leverages cutting-edge AI and computer vision to deliver asynchronous video training and real-time biomechanical motion correction.

## 🎯 Core Value Proposition

Traditional remote coaching often struggles with providing accurate, tangible feedback on an athlete's physical form. Sportify solves this by introducing a **Dual-Portal System** equipped with an **AI Perfect Pose Recorder**. Coaches can perform a movement, and the system dynamically maps their 33 biomechanical joint angles. When an athlete attempts the same movement, their camera feed computes their Absolute Mathematical Deviation in real-time to provide immediate structural feedback.

---

## ✨ Features and Architecture

### 1. Dual-Portal System
*   **Coach Portal**: 
    *   Upload training videos independently to build a library.
    *   Record and curate "AI Motion Models" by simply stepping into the camera frame. The system records your structural baseline and saves it as a dataset.
    *   Manage athlete rosters and view monthly revenue analytics.
*   **Athlete Portal**: 
    *   Enroll in specialized courses.
    *   Utilize the "AI Perfection" suite to perform live side-by-side verification of their stances against their coach's baseline.

### 2. AI Motion Analysis (MediaPipe Integration)
*   **33-Landmark Tracking**: The `cv_engine.py` script utilizes Google's **MediaPipe Pose** to cast a 33-point structural net over the user in real-time via an RGB webcam output.
*   **Biomechanical Normalization**: The program calculates the angles between key joints (e.g., Left/Right Elbow, Knee, and Spine Flexion) using 2D geometry. This ensures that the AI compares *ratios and structural tension* rather than raw pixel placements, making it entirely **Body-Type Agnostic** (i.e. a 6'5" coach can train a 5'1" athlete accurately).
*   **Object Proximity Heuristics**: The engine includes a wrist-proximity check (`< 0.15` distance threshold) to detect if an athlete is actively holding their required sports equipment (like a cricket bat or baseball bat) during their stance.

### 3. Asynchronous Video Recordings (Save Video Section)
*   Coaches can record long-form video lectures natively in the browser.
*   During recording, the HTML5 `<canvas>` overlays the webcam feed and explicitly paints the 33 X, Y, and Z coordinate metrics onto the frame in real-time.
*   The raw Blob data is processed by the server and saved physically in the static `.mp4`/`.webm` library under the coach's local footprint.

### 4. Interactive AI Assistant (Offline Chatbot)
*   A keyword-driven, state-aware floating Assistant is built natively into the application logic, bypassing the need for external API token calls. 
*   It provides curated guidance based on user roles (Coach, Athlete, Guest), answering questions about training splits, video uploads, or giving injury-prevention advice (like recommending a Push/Pull/Legs split for recovery).

### 5. SQLite Relational Database Backend
*   The backend uses Flask-SQLAlchemy with a local SQLite database (`sportify.db`) to persistently store users, courses, and complex AI stance data.
*   This ensures data integrity and relationships (like a coach owning multiple courses and video records) while remaining portable and lightweight for fast prototyping.

---

## 🚀 How to Run Locally

1. Ensure Python 3.8+ is installed.
2. Clone this repository.
3. Activate your virtual environment (`.\venv\Scripts\activate` on Windows).
4. Install the required dependencies from your typical `requirements.txt` (`Flask`, `Flask-Login`, `opencv-python`, `mediapipe`, `numpy`, `Werkzeug`).
5. Run the flask application:
   ```bash
   python app.py
   ```
6. Open your browser to `http://127.0.0.1:5000`.

---
*Built to redefine remote athletic performance.*
