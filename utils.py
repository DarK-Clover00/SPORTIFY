import math

def calculate_angle(a, b, c):
    """
    Calculate the angle between three points (a, b, c) using the Law of Cosines.
    Each point is a tuple or list [x, y, z]. b is the central point.
    Returns the angle in degrees.
    """
    # Create vectors from central point b to a and c
    ba = [a[0] - b[0], a[1] - b[1], a[2] - b[2] if len(a) > 2 and len(b) > 2 else 0]
    bc = [c[0] - b[0], c[1] - b[1], c[2] - b[2] if len(c) > 2 and len(b) > 2 else 0]
    
    # Calculate magnitudes
    mag_ba = math.sqrt(ba[0]**2 + ba[1]**2 + ba[2]**2)
    mag_bc = math.sqrt(bc[0]**2 + bc[1]**2 + bc[2]**2)
    
    if mag_ba == 0 or mag_bc == 0:
        return 0.0
        
    # Calculate dot product
    dot_product = ba[0]*bc[0] + ba[1]*bc[1] + ba[2]*bc[2]
    
    # Calculate angle
    try:
        cosine_angle = dot_product / (mag_ba * mag_bc)
        # Clamp between -1 and 1 to prevent math domain error due to floating point inaccuracies
        cosine_angle = max(-1.0, min(1.0, cosine_angle))
        angle = math.acos(cosine_angle)
    except ValueError:
        angle = 0.0
        
    return math.degrees(angle)

def extract_key_angles(landmarks_list):
    """
    Extracts the 5 essential biomechanical joint angles:
    Left/Right Elbow, Left/Right Knee, and Spine Flexion.
    """
    # Landmarks map (MediaPipe standard)
    # L_SHOULDER: 11, L_ELBOW: 13, L_WRIST: 15
    # R_SHOULDER: 12, R_ELBOW: 14, R_WRIST: 16
    # L_HIP: 23, L_KNEE: 25, L_ANKLE: 27
    # R_HIP: 24, R_KNEE: 26, R_ANKLE: 28
    
    try:
        def pt(idx):
            lm = landmarks_list[idx]
            return [lm['x'], lm['y'], lm.get('z', 0)]
            
        left_elbow = calculate_angle(pt(11), pt(13), pt(15))
        right_elbow = calculate_angle(pt(12), pt(14), pt(16))
        
        left_knee = calculate_angle(pt(23), pt(25), pt(27))
        right_knee = calculate_angle(pt(24), pt(26), pt(28))
        
        # Spine Flexion (approximate using Left Knee -> Left Hip -> Left Shoulder)
        # Assuming largely profile-based movement or averaging
        spine_flexion = calculate_angle(pt(25), pt(23), pt(11))
        
        return {
            "Left Elbow": left_elbow,
            "Right Elbow": right_elbow,
            "Left Knee": left_knee,
            "Right Knee": right_knee,
            "Spine Flexion": spine_flexion
        }
    except Exception as e:
        print(f"Error extracting angles: {e}")
        return {}
