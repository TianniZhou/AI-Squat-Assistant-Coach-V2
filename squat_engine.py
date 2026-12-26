"""Web adapter for the original AI Squat Coach model.

The original scoring functions are imported normally. Both the standalone
script and the web app use the same analysis, scoring and feedback functions.
This avoids duplicated calculations and per-photo global state.
"""

from original_squat_coach import NAMES, analyze_image


def analyze_squat(file_data: bytes):
    """Return model scores, annotations and feedback for one uploaded JPG/PNG.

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
    return result


def compare_squats(before, after):
    """Comparison does not modify or recalculate original photo scores."""
    changes = {name: after["scores"][name] - before["scores"][name] for name in NAMES}
    better = [name for name, delta in changes.items() if delta > 1]
    lower = [name for name, delta in changes.items() if delta < -1]
    similar = [name for name, delta in changes.items() if -1 <= delta <= 1]

    # New advice is text-only, not part of the user's original scoring algorithm.
    advice_by_metric = {
        "Depth": "Next attempt: Try a slow, controlled squat to a comfortable depth, keeping your feet grounded.",
        "Core": "Next attempt: Keep your whole foot grounded and check your balance with a controlled tempo.",
        "Coordination": "Next attempt: Move slowly and find a torso position that feels controlled throughout your squat.",
        "Posture": "Next attempt: Try a controlled descent and check your torso position from the same camera angle.",
        "Hip Load": "Next attempt: Explore comfortable hip and knee bending together; avoid forcing a particular loading pattern.",
        "Knee Track": "Next attempt: Check your knee movement during a slow squat and keep the same side-view camera position.",
    }
    if lower:
        focus = min(lower, key=lambda name: changes[name])
    else:
        focus = min(NAMES, key=lambda name: after["scores"][name])
    return {
        "changes": changes, "improved": better, "declined": lower, "similar": similar,
        "total_change": after["total"] - before["total"],
        "next_focus": focus,
        "next_advice": advice_by_metric[focus],
        "consistent_view": before["facing"] == after["facing"],
    }
