"""AI Squat Coach: original rule-based scoring model and standalone photo analysis.

Scores describe agreement with this experimental model, not clinical safety,
movement quality, joint forces, or injury risk. Numeric scoring parameters are
unchanged; the comments, input validation, and feedback were clarified.
"""

import math
import os

# Preserve the original internal metric names and order.
NAMES = ["Depth", "Core", "Coordination", "Posture", "Hip Load", "Knee Track"]
DISPLAY_NAMES = {
    "Depth": "Squat Depth",
    "Core": "Balance Proxy",
    "Coordination": "Trunk–Knee Alignment",
    "Posture": "Postural Alignment",
    "Hip Load": "Hip-to-Knee Loading Proxy",
    "Knee Track": "Anterior Knee Displacement",
}

# OpenCV and MediaPipe are imported in the image-processing functions.
# The mathematical model can therefore be tested without a camera or ML runtime.

# Math helpers

def calculate_angle(a, b, c):
    ba_x = a[0] - b[0] # Vector ba
    ba_y = a[1] - b[1]
    bc_x = c[0] - b[0] # Vector bc
    bc_y = c[1] - b[1]

    dot = ba_x * bc_x + ba_y * bc_y # Calculate dot product
    mag_ba = math.sqrt(ba_x**2 + ba_y**2) # Calculate length of vector ba and bc
    mag_bc = math.sqrt(bc_x**2 + bc_y**2)

    if mag_ba == 0 or mag_bc == 0: # Overlapping points cannot define an angle.
        raise ValueError("Invalid joint landmarks. Please retake a clear full-body side-view photo.")

    cos_val = dot / (mag_ba * mag_bc) # Cosine of the angle
    cos_val = max(-1, min(1, cos_val)) # Keep cosine value within valid range [-1, 1]
    return math.degrees(math.acos(cos_val)) # Convert to degrees


def calculate_distance(a, b):
    return math.sqrt((a[0]-b[0])**2 + (a[1]-b[1])**2)


def get_average_point(landmarks, w, h, left_name, right_name, pose_module=None):
    if pose_module is None:
        import mediapipe as mp # MediaPipe model provides 33 estimated body landmarks
        pose_module = mp.solutions.pose
    left_id = getattr(pose_module.PoseLandmark, f"LEFT_{left_name}").value
    right_id = getattr(pose_module.PoseLandmark, f"RIGHT_{right_name}").value

    try:
        left = landmarks[left_id]
        right = landmarks[right_id]
    except IndexError as exc:
        raise ValueError("Missing body landmarks. Please retake a full-body photo.") from exc

    # Both original bilateral landmarks must fall inside the image.
    # Do not silently average an out-of-frame or nonfinite point into a valid point.
    for point in (left, right):
        if not (math.isfinite(point.x) and math.isfinite(point.y)
                and 0 <= point.x < 1 and 0 <= point.y < 1):
            raise ValueError("A required body landmark is outside the image or invalid. Retake a full-body side-view photo.")

    # Preserve the original averaging and conversion to integer pixel coordinates.
    avg_x = (left.x + right.x) / 2
    avg_y = (left.y + right.y) / 2
    return (int(avg_x * w), int(avg_y * h))


def validate_pose_points(shoulder, hip, knee, ankle, w, h):
    """Reject missing, out-of-frame, or exactly overlapping averaged landmarks.

    This checks basic geometry only, not pose-estimation accuracy.
    No new scoring parameters or confidence cutoff are introduced here.
    """
    if w <= 0 or h <= 0:
        raise ValueError("Invalid image dimensions.")
    points = (shoulder, hip, knee, ankle)
    for x, y in points:
        if not (math.isfinite(x) and math.isfinite(y) and 0 <= x < w and 0 <= y < h):
            raise ValueError("Body landmarks are outside the image or invalid. Please retake a full-body side-view photo.")
    for a, b in zip(points, points[1:]):
        if calculate_distance(a, b) <= 0:
            raise ValueError("Two adjacent body landmarks overlap. Please retake a clear side-view photo.")


def calculate_torso_angle(shoulder, hip):
    """Calculate unsigned torso inclination from vertical in the image plane."""
    dx = abs(shoulder[0] - hip[0])
    dy = abs(shoulder[1] - hip[1])
    if dx == 0 and dy == 0:
        raise ValueError("Shoulder and hip landmarks overlap. Please retake the photo.")
    # atan2 also correctly returns 90 degrees for a horizontal torso (dy = 0).
    return math.degrees(math.atan2(dx, dy))

# Feedback system design

def feedback(label, score, good, mid, bad):
    if score >= 80:
        return f"[GOOD] {label}", good
    elif score >= 60:
        return f"[OK] {label}", mid
    else:
        return f"[LOW] {label}", bad


# ============================================================================
# Standard 1: DEPTH
# Purpose: score squat depth using the included knee angle (hip-knee-ankle).
# Key idea: smaller included knee angles represent greater knee flexion.
# ============================================================================

# Squat depth affects muscular demands and joint loading (e.g., Caterisano et al.,
# 2002; Straub & Powers, 2024). The 150, 90 and 70 degree breakpoints below
# are author-defined model parameters, not universal optimal or clinical thresholds.
# A deeper squat receives a higher score within this model only.

def score_depth(knee_angle):
    # Not a squat / too shallow
    if knee_angle >= 150:
        return 0

    # Foundational range: 150° → 90°  → 0–60 points (linear)
    elif knee_angle >= 90:
        # map 150° → 0, 90° → 60
        return (150 - knee_angle) / (150 - 90) * 60

    # Deeper range: 90° → 70° → 60–100 points (linear)
    elif knee_angle >= 70:
        # map 90 → 60, 70 → 100
        return 60 + (90 - knee_angle) / (90 - 70) * 40

    # Very deep: cap score
    else:
        return 100


# ============================================================================
# Standard 2: CORE (retained metric name; estimated alignment proxy)
# Purpose: compare an approximate horizontal COM position with a modeled
# support point near the ankle. The score does not measure actual balance,
# center of pressure, or core muscle activation.
# ============================================================================

# COM = center of mass. COP = center of pressure, a force-based measurement.
# The variable "cop" below is a geometric support-point estimate, not a
# measured COP.

def estimate_com_x(shoulder, hip, knee, ankle):
    # Simplified horizontal COM proxy inspired by segment-mass modeling
    # (Winter, 2009). Original author-defined coefficients:
    # shoulder 55%, hip 25%, knee 14.5%, ankle 5.5%.
    # These weights act on joint landmarks, not individual segment COMs.
    # They are neither a published Winter segment table nor a validated COM estimate.
    return (shoulder[0]*0.55 + hip[0]*0.25 + knee[0]*0.145 + ankle[0]*0.055)


def score_core(shoulder, hip, knee, ankle, leg_len, facing_right):

    if facing_right:
        cop = ankle[0] + leg_len * 0.35  # Modeled support point at 0.35 times projected shank length
    else:
        cop = ankle[0] - leg_len * 0.35

    # Use the original author-defined horizontal COM proxy (see helper below).
    com = estimate_com_x(shoulder, hip, knee, ankle)

    foot_len = leg_len * 0.65  # Author-defined estimated foot length: 0.65 times projected shank length
    
    # Normalize horizontal separation between the COM proxy and support-point proxy.
    # A larger separation receives a lower score within this model.

    offset = abs(com - cop) / foot_len if foot_len > 0 else 1

    return max(0, 100 - offset * 40) # Author-defined penalty coefficient, not a validated cutoff

# ============================================================================
# Standard 3: COORDINATION (static trunk-knee alignment estimate)
# Purpose: compare torso inclination with a depth-dependent angular reference.
# A single image cannot measure timing, dynamic coordination, or joint coupling.
# ============================================================================

def coordination_reference_range(knee_angle):
    """Return the original, author-defined torso angle reference range.

    Maddox, Sievert & Bennett (2020) provide background on squat joint/segment
    coordination, not validation of these particular angular thresholds.
    As in the original model, the first equation extrapolates below 70 degrees.
    """

    if knee_angle < 90:
        r = (knee_angle - 70) / 20
        low, high = 30 - r * 15, 40 - r * 15

    elif knee_angle < 110:
        r = (knee_angle - 90) / 20
        low, high = 15 - r * 10, 25 - r * 10

    else:
        low, high = 5, 15

    return low, high


def score_coordination(knee_angle, torso_angle, return_range=False):
    low, high = coordination_reference_range(knee_angle)

    if low <= torso_angle <= high:
        deviation = 0
    else:
        deviation = min(abs(torso_angle - low), abs(torso_angle - high))

    score = max(0, 100 - deviation * (100 / 30))
    if return_range:
        return score, low, high
    return score

# ============================================================================
# Standard 4: POSTURE
# Purpose: score horizontal shoulder-knee alignment relative to model ranges
# This does not measure spinal curvature or actual trunk lean direction.
# ============================================================================

def score_posture(shoulder, knee, leg_len, facing_right, knee_angle):

    # The original model uses depth-dependent shoulder-knee reference ranges.
    # The bounds are author-defined rather than clinically validated.
    if leg_len <= 0:
        raise ValueError("Invalid lower-leg landmarks. Please retake the photo.")

    # Define the reference range based on knee angle
    if knee_angle < 70:  # deep squat
        low, high = 0.1, 0.25   # deep-squat model range
    elif knee_angle < 100:  # mid squat
        r = (knee_angle - 70) / 30
        low = 0.08 - r * 0.03
        high = 0.20 - r * 0.10
    else:  # shallow squat
        low, high = 0.05, 0.10   # shallow-squat model range

    # Compute shoulder-knee horizontal difference
    if facing_right:
        diff = (knee[0] - shoulder[0]) / leg_len
    else:
        diff = (shoulder[0] - knee[0]) / leg_len

    # Score based on deviation from the model reference range
    if diff < low:
        deviation = (low - diff)**0.85 # For 0 < deviation < 1, this power increases the penalty relative to linear.
        score = max(0, 100 - deviation * 80) # Author-defined coefficient; same penalty on both sides.
        direction = "FORWARD"
    elif diff > high:
        deviation = (diff - high)**0.85
        score = max(0, 100 - deviation * 80)
        direction = "BACKWARD"
    else:
        score = 100
        direction = "GOOD"

    return score, diff, low, high, direction


# ============================================================================
# Standard 5: HIP LOAD
# Purpose: compare horizontal COM-proxy distances to the hip and knee.
# This ratio is a geometric loading-strategy proxy, not a joint moment,
# force measurement, muscle activation estimate, or safety assessment.
# ============================================================================

def score_hip_load(hip, knee, ankle, shoulder):
    # Shoulder is now an explicit input rather than mutable module-global state.
    # The original computation is otherwise unchanged.

    # Use the original author-defined horizontal COM proxy (see helper below).
    com = estimate_com_x(shoulder, hip, knee, ankle)

    hip_lever = abs(com - hip[0])
    knee_lever = abs(com - knee[0])

    if knee_lever == 0: # Preserve the original 50-point fallback for an undefined ratio
        return 50

    # Squat position can influence relative hip and knee demands
    # (Barrack et al., 2021; Straub & Powers, 2024).
    # The ratios and scoring thresholds below are specific to this model;
    # a higher ratio is not inherently safer or better.

    ratio = hip_lever / knee_lever  

    if ratio >= 1.0:
        return 100
    elif ratio >= 0.7:
        return 70 + (ratio - 0.7) / 0.3 * 30
    elif ratio >= 0.5:
        return 40 + (ratio - 0.5) / 0.2 * 30
    else:
        return ratio / 0.5 * 40


# ============================================================================
# Standard 6: KNEE TRACK
# Purpose: score anterior knee-to-ankle displacement normalized by an
# estimated foot length. No actual toe landmark is used; this is not a
# measurement of knee-over-toe distance or knee valgus.
# ============================================================================

def score_knee_track(knee, ankle, leg_len, facing_right, knee_angle):
    foot_len = leg_len * 0.65

    if facing_right:
        over = max(0, knee[0] - ankle[0])
    else:
        over = max(0, ankle[0] - knee[0])

    ratio = over / foot_len if foot_len > 0 else 0

    # Original depth-dependent adjustment: smaller included knee angles
    # receive a smaller displacement multiplier. At 60 and 150 degrees,
    # the multipliers are approximately 0.716 and 1.284, respectively.

    angle_factor = 1 + 0.3 * math.tanh((knee_angle - 105) / 25) 
    ratio = ratio * angle_factor

    # Anterior knee displacement influences distribution of hip and knee
    # demands (Fry et al., 2003; Illmeier & Rechberger, 2023).
    # Knee travel beyond the toes is not inherently unsafe. The 0.4 and 0.8
    # thresholds and penalty functions are author-defined model parameters.

    if ratio <= 0.4:
        return 100
    elif ratio <= 0.8:
        return 100 - (ratio - 0.4) / 0.4 * 40  # Linear penalty between 0.4-0.8 score 60-100
    else:
        return 60 * math.exp(-(ratio - 0.8) / 0.3)  # Original exponential score decay beyond the model threshold of 0.8


# ============================================================================
# SHARED FEEDBACK (standalone and Streamlit)
# Scores reflect the current model reference ranges only.
# ============================================================================

def build_feedback(scores, knee_angle, torso_angle, posture_dir, hip_ratio_defined=True):
    s1, s2, s3, s4, s5, s6 = (scores[name] for name in NAMES)
    notes = []
    coord_low, coord_high = coordination_reference_range(knee_angle)

    # Coordination feedback uses its own angular reference, not Posture's distance range.
    if coord_low <= torso_angle <= coord_high:
        coord_message = "Torso inclination within the model reference range"
    elif torso_angle < coord_low:
        coord_message = "Torso inclination below the depth-dependent model range"
    else:
        coord_message = "Torso inclination above the depth-dependent model range"
    notes.append(feedback("Coordination", s3, coord_message, coord_message, coord_message))

    # Posterior/anterior position describes shoulders relative to knees,
    # not a direct measurement of trunk lean or spinal posture.
    if posture_dir == "FORWARD":
        posture_message = "Shoulders farther forward than the model reference range, relative to knees"
    elif posture_dir == "BACKWARD":
        posture_message = "Shoulders farther backward than the model reference range, relative to knees"
    else:
        posture_message = "Shoulder-knee alignment within the model reference range"
    notes.append(feedback("Posture", s4, posture_message, posture_message, posture_message))

    for name, score, good, mid, bad in [
        ("Depth", s1, "Higher score under the model's depth criterion",
         "Relatively shallower by the model's depth criterion",
         "Shallower by the model's depth criterion"),
        ("Core", s2, "Smaller estimated COM-support-point offset",
         "Moderate estimated COM-support-point offset",
         "Larger estimated COM-support-point offset"),
        ("Hip Load", s5, "Higher model-estimated hip-to-knee distance ratio",
         "Intermediate model-estimated hip-to-knee distance ratio",
         "Lower model-estimated hip-to-knee distance ratio"),
        ("Knee Track", s6, "Smaller depth-adjusted anterior knee displacement under the model",
         "Intermediate depth-adjusted anterior knee displacement under the model",
         "Larger depth-adjusted anterior knee displacement under the model"),
    ]:
        if name == "Hip Load" and not hip_ratio_defined:
            good = mid = bad = "Distance ratio is undefined; the model's original 50-point fallback was used"
        notes.append(feedback(name, score, good, mid, bad))
    return notes


# ============================================================================
# SHARED LANDMARK EVALUATION
# ============================================================================

def evaluate_landmarks(shoulder, hip, knee, ankle, w, h):
    """Evaluate the original scoring model using valid 2-D pixel landmarks.

    This is the single scoring entry point for the CLI and the web adapter.
    All numeric model parameters and the order of arithmetic operations are
    kept unchanged for ordinary valid images.
    """
    validate_pose_points(shoulder, hip, knee, ankle, w, h)

    knee_angle = calculate_angle(hip, knee, ankle) # Included knee angle, not the anatomical flexion angle
    leg_len = calculate_distance(knee, ankle)
    torso_angle = calculate_torso_angle(shoulder, hip)

    # Determine body orientation (left/right facing) from the original knee-hip
    # horizontal ordering. This heuristic assumes a valid sagittal side view.
    # A tied x coordinate cannot identify a facing direction.
    if knee[0] == hip[0]:
        raise ValueError("Facing direction is ambiguous. Please retake a clear side-view squat photo.")
    facing_right = knee[0] > hip[0]

    if knee_angle >= 150: # Original standing/not-a-squat rejection threshold.
        raise ValueError("Not a squat under the current model: photograph your squat position, not standing upright.")

    # Original scores and weight formula.
    s1 = score_depth(knee_angle)
    s2 = score_core(shoulder, hip, knee, ankle, leg_len, facing_right)
    s3 = score_coordination(knee_angle, torso_angle)
    s4, diff, low, high, posture_dir = score_posture(
        shoulder, knee, leg_len, facing_right, knee_angle
    )
    s5 = score_hip_load(hip, knee, ankle, shoulder)
    s6 = score_knee_track(knee, ankle, leg_len, facing_right, knee_angle)

    total = int(s1*0.25 + s2*0.15 + s3*0.20 + s4*0.15 + s5*0.10 + s6*0.15)
    scores = dict(zip(NAMES, [s1, s2, s3, s4, s5, s6]))

    # Keep the original undefined-ratio fallback without implying a measured load.
    com = estimate_com_x(shoulder, hip, knee, ankle)
    hip_ratio_defined = abs(com - knee[0]) != 0

    # Extra geometry for understandable coaching suggestions only.
    # Positive offsets point forward, regardless of the direction in the photo.
    # These values do not change any of the six scores or their weights.
    forward = 1 if facing_right else -1
    support_point = ankle[0] + forward * leg_len * 0.35
    coordination_low, coordination_high = coordination_reference_range(knee_angle)
    coaching_details = {
        "balance_offset": (com - support_point) * forward,
        "torso_forward": (shoulder[0] - hip[0]) * forward,
        "coordination_low": coordination_low,
        "coordination_high": coordination_high,
        "posture_direction": posture_dir,
        "hip_ratio_defined": hip_ratio_defined,
        "com_from_hip": (com - hip[0]) * forward,
    }

    warnings = []
    if not hip_ratio_defined:
        warnings.append("The hip-to-knee distance ratio is undefined. Its original 50-point fallback is included in the total.")

    return {
        "scores": scores, "total": total,
        "feedback": build_feedback(scores, knee_angle, torso_angle, posture_dir, hip_ratio_defined),
        "knee_angle": knee_angle, "torso_angle": torso_angle,
        "facing": "RIGHT" if facing_right else "LEFT",
        "quality_warnings": warnings,
        "coaching_details": coaching_details,
    }


# ============================================================================
# SHARED IMAGE ANALYSIS
# ============================================================================

def landmark_visibility_warning(landmarks, pose_module):
    """Check the eight landmarks used by the original scoring model.

    0.5 is a heuristic visibility cutoff, not a validated accuracy threshold.
    A far-side joint can be partly hidden in a normal side view, so one low
    visibility estimate produces a warning rather than automatically rejecting
    the photo. If both sides of a required joint are unreliable, stop scoring.
    """
    low_visibility = []
    for name in ("SHOULDER", "HIP", "KNEE", "ANKLE"):
        values = []
        for side in ("LEFT", "RIGHT"):
            idx = getattr(pose_module.PoseLandmark, f"{side}_{name}").value
            if idx >= len(landmarks):
                raise ValueError("Required body landmarks are missing. Please retake a full-body side-view photo.")
            value = getattr(landmarks[idx], "visibility", None)
            if value is None or not math.isfinite(value) or not 0 <= value <= 1:
                raise ValueError("Landmark visibility could not be checked. Please retake a clear side-view photo.")
            values.append(value)

        if all(value < 0.5 for value in values):
            raise ValueError(
                f"Please retake your photo. Neither {name.lower()} was clearly detected. "
                "Keep your full body in the frame and hold the camera level."
            )
        if any(value < 0.5 for value in values):
            low_visibility.append(name.lower())

    if low_visibility:
        joints = ", ".join(low_visibility)
        return (
            f"Some landmarks may be unreliable ({joints}). "
            "Check the yellow joint markers, especially the far-side ankle. "
            "If a marker is misplaced, retake the photo instead of using these scores."
        )
    return None


def annotate_image(img, pose_landmarks, result, pose_module, drawing_module):
    """Draw pose landmarks and connections only; scores appear below the photo."""
    annotated = img.copy()
    # One visible color for the skeleton, without any text or score overlays.
    landmark_style = drawing_module.DrawingSpec(color=(0, 220, 255), thickness=2, circle_radius=3)
    connection_style = drawing_module.DrawingSpec(color=(0, 220, 255), thickness=2)
    drawing_module.draw_landmarks(
        annotated, pose_landmarks, pose_module.POSE_CONNECTIONS,
        landmark_drawing_spec=landmark_style,
        connection_drawing_spec=connection_style,
    )
    return annotated


def analyze_image(img):
    """Analyze one decoded BGR image with the original MediaPipe Pose workflow."""
    import cv2
    import mediapipe as mp # MediaPipe for human pose estimation--33 body landmarks

    if img is None or img.ndim != 3 or img.shape[2] != 3 or img.size == 0:
        raise ValueError("The image could not be read. Try a clear JPG or PNG.")
    mp_pose = mp.solutions.pose # Pose estimation model
    mp_drawing = mp.solutions.drawing_utils # Drawing skeleton landmarks on image

    img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB) # Convert to RGB (MediaPipe requirement)
    with mp_pose.Pose(static_image_mode=True) as pose: # A single image, not a video
        results = pose.process(img_rgb)
    if not results.pose_landmarks:
        raise ValueError("No person detected. Please show your full body from the side.")

    h, w, _ = img.shape
    lm = results.pose_landmarks.landmark # Extract 33 body landmarks
    # Check photo quality before computing any scores.
    warning = landmark_visibility_warning(lm, mp_pose)
    shoulder = get_average_point(lm, w, h, "SHOULDER", "SHOULDER", mp_pose) # Average left and right
    hip = get_average_point(lm, w, h, "HIP", "HIP", mp_pose)
    knee = get_average_point(lm, w, h, "KNEE", "KNEE", mp_pose)
    ankle = get_average_point(lm, w, h, "ANKLE", "ANKLE", mp_pose)

    result = evaluate_landmarks(shoulder, hip, knee, ankle, w, h)
    if warning:
        result["quality_warnings"].append(warning)

    annotated = annotate_image(img, results.pose_landmarks, result, mp_pose, mp_drawing)
    return result, annotated


# ============================================================================
# MAIN (standalone photo analysis)
# ============================================================================

def main():
    import cv2

    filename = input("Enter image filename: ").strip()
    img = cv2.imread(filename)
    if img is None:
        print("Image not found")
        return

    try:
        result, annotated = analyze_image(img)
    except ValueError as exc:
        print(exc)
        return

    # Print original scores, using consistent model terminology.
    print(f"\nFacing: {result['facing']}")
    print(f"Knee: {int(result['knee_angle'])} Torso: {int(result['torso_angle'])}")
    print("\nSCORES:")
    for name in NAMES:
        print(f"{DISPLAY_NAMES[name]}: {int(result['scores'][name])}")
    print(f"\nTOTAL: {result['total']}/100")
    print("\nFEEDBACK:")
    for status, message in result["feedback"]:
        print(status)
        if message:
            print(" ->", message)
    for warning in result["quality_warnings"]:
        print("QUALITY NOTE:", warning)
    print("Scores reflect the experimental model, not a clinical assessment.")

    # Save the annotated image as a new file (never overwrite an existing output).
    i = 1
    while os.path.exists(f"output_{i}.jpg"):
        i += 1
    if cv2.imwrite(f"output_{i}.jpg", annotated):
        print(f"\nSaved output_{i}.jpg")
    else:
        print("Could not save annotated image.")


if __name__ == "__main__":
    main()
