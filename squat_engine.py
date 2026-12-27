"""Web adapter for the original AI Squat Coach model.

The original scoring functions are imported normally. Both the standalone
script and the web app use the same analysis and scoring functions.
This avoids duplicated calculations and per-photo global state.
"""

from original_squat_coach import NAMES, analyze_image, feedback

# Short, everyday names for users of the web app.
# The original scientific definitions, internal names and scores stay unchanged.
COACH_NAMES = {
    "Depth": "Depth",
    "Core": "Balance",
    "Coordination": "Coordination",
    "Posture": "Posture",
    "Hip Load": "Hip Load Estimate",
    "Knee Track": "Knee Track",
}


def score_label(name, score):
    """Reuse the original GOOD (>=80), OK (>=60), LOW score bands."""
    status, _ = feedback(COACH_NAMES[name], score, "", "", "")
    return status


def build_suggestions(result):
    """Give one plain-language suggestion per metric, using actual model geometry.

    These cues describe how a user might move closer to the model's reference
    values. They are not a clinical judgment or a new scoring algorithm.
    """
    scores = result["scores"]
    details = result["coaching_details"]
    knee_angle = result["knee_angle"]
    torso_angle = result["torso_angle"]
    suggestions = {}

    # 1. Depth: smaller included knee angle receives a higher depth score.
    if scores["Depth"] >= 100:
        suggestions["Depth"] = (
            f"Your knee angle is {knee_angle:.0f}°, within the model's depth target. "
            "Keep a similar comfortable depth."
        )
    else:
        suggestions["Depth"] = (
            f"Your knee angle is {knee_angle:.0f}°. "
            "Try lowering your hips a little more, if comfortable. "
            "Full depth points start at a knee angle of 70° or less."
        )

    # 2. Balance: compare the estimated center of mass with the modeled support
    # point on the foot. The sign has already been corrected for facing direction.
    offset = details["balance_offset"]
    if abs(offset) < 1e-9:
        suggestions["Core"] = (
            "Your estimated balance point is aligned with the model's target. "
            "Keep your whole foot on the ground."
        )
    elif offset > 0:
        suggestions["Core"] = (
            "Your estimated balance point is in front of the target. "
            "Shift slightly backward by moving your hips back a little. "
            "Keep your whole foot on the ground."
        )
    else:
        suggestions["Core"] = (
            "Your estimated balance point is behind the target. "
            "Shift slightly forward by leaning your chest forward a little. "
            "Keep your whole foot on the ground."
        )

    # 3. Coordination: torso inclination FROM VERTICAL, compared with the
    # original depth-dependent angular reference, not Posture's distance range.
    low, high = details["coordination_low"], details["coordination_high"]
    angle_info = (
        f"Your torso is tilted {torso_angle:.0f}° from upright. "
        f"Model target: {low:.0f}–{high:.0f}°. "
    )
    if details["torso_forward"] < 0:
        # The inclination formula is unsigned; a backward-leaning torso should
        # not be described as forward just because its angle is large.
        suggestions["Coordination"] = (
            angle_info + "Your shoulders appear behind your hips. "
            "Check the side view before adjusting your torso."
        )
    elif torso_angle < low:
        suggestions["Coordination"] = (
            angle_info + "You are more upright than the target. "
            "Try leaning your chest a little farther forward."
        )
    elif torso_angle > high:
        suggestions["Coordination"] = (
            angle_info + "You are leaning farther forward than the target. "
            "Bring your chest a little more upright."
        )
    else:
        suggestions["Coordination"] = (
            angle_info + "Keep a similar torso angle."
        )

    # 4. Posture: compare shoulders with knees, using the original direction.
    posture_direction = details["posture_direction"]
    if posture_direction == "FORWARD":
        suggestions["Posture"] = (
            "Your shoulders are too far forward relative to your knees. "
            "Move your shoulders slightly backward by bringing your chest more upright."
        )
    elif posture_direction == "BACKWARD":
        suggestions["Posture"] = (
            "Your shoulders are too far back relative to your knees. "
            "Try leaning your chest slightly forward."
        )
    else:
        suggestions["Posture"] = (
            "Your shoulder and knee positions are within the model's target. "
            "Keep a similar shoulder position."
        )

    # 5. Hip Load: this is a distance ratio, not a measurement of joint forces.
    # A higher score means the estimated center-of-gravity line is farther from
    # the hip relative to the knee. The cue differs if the line is behind the hip.
    if not details["hip_ratio_defined"]:
        suggestions["Hip Load"] = (
            "The hip-to-knee estimate cannot be calculated from this photo. "
            "Retake a clear side-view photo rather than using this score."
        )
    elif scores["Hip Load"] >= 100:
        suggestions["Hip Load"] = (
            "Your hip-to-knee estimate meets the model's target. "
            "Keep a similar hip position."
        )
    elif details["com_from_hip"] < 0:
        suggestions["Hip Load"] = (
            "Your estimated balance point is behind your hips. "
            "If comfortable, bring your chest forward so the estimated point moves toward the space between your hips and knees. "
            "Do not force a change just to raise this score."
        )
    else:
        suggestions["Hip Load"] = (
            "Your estimated balance point is closer to your hips than your knees. "
            "Try moving your hips slightly back, keeping your feet flat."
        )

    # 6. Knee Track: anterior knee-to-ankle distance, adjusted for squat depth.
    if scores["Knee Track"] >= 100:
        suggestions["Knee Track"] = (
            "Your knee position meets the model's target for this depth. "
            "Keep a similar knee position."
        )
    else:
        suggestions["Knee Track"] = (
            "Your knees are farther forward than the model's target. "
            "If comfortable, move your hips slightly back, keeping your heels down. "
            "Forward knee travel is not automatically a problem."
        )

    return suggestions


def analyze_squat(file_data: bytes):
    """Return model scores, skeleton, and coaching suggestions for one JPG/PNG.

    Raises ValueError with a readable message if a valid image or squat
    cannot be found. No uploaded photo is written to disk by this web adapter.
    """
    import cv2
    import numpy as np

    if not file_data:
        raise ValueError("No image data received. Try uploading a JPG or PNG.")
    photo = np.frombuffer(file_data, dtype=np.uint8)
    try:
        img = cv2.imdecode(photo, cv2.IMREAD_COLOR)
    except cv2.error as exc:
        raise ValueError("The image could not be read. Try JPG or PNG.") from exc
    if img is None:
        raise ValueError("The image could not be read. Try JPG or PNG.")

    result, annotated = analyze_image(img)
    ok, encoded = cv2.imencode(".jpg", annotated)
    if not ok:
        raise ValueError("Could not create an annotated result image.")
    result["annotated_image"] = encoded.tobytes()
    result["suggestions"] = build_suggestions(result)
    return result


def compare_squats(before, after):
    """Comparison does not modify or recalculate original photo scores."""
    changes = {name: after["scores"][name] - before["scores"][name] for name in NAMES}
    better = [name for name, delta in changes.items() if delta > 1]
    lower = [name for name, delta in changes.items() if delta < -1]
    similar = [name for name, delta in changes.items() if -1 <= delta <= 1]

    # Explain the actual numerical changes, not just the metric names.
    def describe(names):
        return ", ".join(
            f"{COACH_NAMES[name]} ({before['scores'][name]:.1f} → "
            f"{after['scores'][name]:.1f}, {changes[name]:+.1f} points)"
            for name in names
        )

    improved_text = "scores improved in " + describe(better) if better else "no scores improved by more than 1 point"
    declined_text = "scores decreased in " + describe(lower) if lower else "no scores decreased by more than 1 point"
    similar_text = (
        "scores stayed similar in " + ", ".join(COACH_NAMES[name] for name in similar) + " (within 1 point)"
        if similar else "no scores stayed within 1 point"
    )
    summary = (
        f"Compared with your first photo, {improved_text}; "
        f"{declined_text}; and {similar_text}."
    )

    return {
        "changes": changes, "improved": better, "declined": lower, "similar": similar,
        "total_change": after["total"] - before["total"],
        "summary": summary,
        "consistent_view": before["facing"] == after["facing"],
    }
