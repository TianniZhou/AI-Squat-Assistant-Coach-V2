"""Mobile-friendly two-photo Streamlit UI for the original scoring model."""

import streamlit as st

from squat_engine import NAMES, COACH_NAMES, analyze_squat, compare_squats, score_label


st.set_page_config(page_title="AI Squat Coach", page_icon="🏋️", layout="centered")
st.markdown("""
<style>
.block-container {max-width: 900px; padding-top: 1.5rem;}
[data-testid="stMetricValue"] {font-size: 2rem;}
</style>
""", unsafe_allow_html=True)

st.title("🏋️ AI Squat Coach")
st.caption("Take a photo → Review feedback → Adjust → Retake → Compare")
st.write("An accessible squat practice prototype using pose estimation and biomechanics-informed scoring.")
st.caption("Scores reflect the experimental model, not a clinical assessment or a measurement of injury risk.")

if "widget_round" not in st.session_state:
    st.session_state.widget_round = 0
if "first_result" not in st.session_state:
    st.session_state.first_result = None
if "second_result" not in st.session_state:
    st.session_state.second_result = None

# An earlier deployed version may still have scores without the new suggestions
# in its session state. Start a new round rather than showing an incomplete result.
if any(
    result is not None and "suggestions" not in result
    for result in (st.session_state.first_result, st.session_state.second_result)
):
    st.session_state.first_result = None
    st.session_state.second_result = None
    st.session_state.widget_round += 1


def photo_input(prefix):
    round_id = st.session_state.widget_round
    camera = st.camera_input("Take a photo", key=f"{prefix}_{round_id}_camera")
    upload = st.file_uploader(
        "Or upload a photo", type=["jpg", "jpeg", "png"], key=f"{prefix}_{round_id}_upload"
    )
    # A newly captured camera image takes precedence over uploaded photo.
    return camera if camera is not None else upload


def retake_photo(which):
    """Clear only the selected attempt and any comparison that depends on it."""
    if which == "first":
        st.session_state.first_result = None
    st.session_state.second_result = None
    # New widget keys clear old camera captures and uploads.
    st.session_state.widget_round += 1
    st.rerun()


def show_analysis(result, which):
    # The photo contains the skeleton only. All scores appear directly below it.
    st.image(result["annotated_image"], caption="Estimated body landmarks", use_container_width=True)
    for warning in result.get("quality_warnings", []):
        st.warning(warning)
    st.caption(
        "Check that the yellow joint markers are correctly positioned, especially "
        "on both ankles. If any marker is clearly misplaced, retake the photo "
        "rather than relying on its scores."
    )
    if st.button(f"Retake {which} photo", key=f"retake_{which}", use_container_width=True):
        retake_photo(which)

    col1, col2, col3 = st.columns(3)
    col1.metric("Total score", f'{result["total"]}/100')
    col2.metric("Knee angle", f'{result["knee_angle"]:.0f}°')
    col3.metric("Torso angle", f'{result["torso_angle"]:.0f}°')

    st.write("**Your scores**")
    st.caption("GOOD: 80 or above · OK: 60 to below 80 · LOW: below 60")
    for name in NAMES:
        score = result["scores"][name]
        st.write(f"**{score_label(name, score)}:** {score:.1f}/100")


def show_suggestions(result, heading):
    # Keep scores and practical suggestions separate.
    st.write(f"**{heading}**")
    for name in NAMES:
        st.write(f"**{COACH_NAMES[name]}:** {result['suggestions'][name]}")
    st.caption("Try one small, comfortable change at a time. Balance and hip load are estimates, not direct measurements. These suggestions follow the model, not universal squat rules.")


def run_analysis(file, key):
    try:
        with st.spinner("Analyzing your squat..."):
            result = analyze_squat(file.getvalue())
        st.session_state[key] = result
        return True
    except ValueError as exc:
        st.error(str(exc))
        return False
    except Exception as exc:
        st.error("Analysis could not run. Please retry with a clear side-view photo.")
        # Keep technical errors in server logs rather than expose internals to users.
        import logging
        logging.getLogger(__name__).exception("Unexpected analysis error")
        return False


with st.expander("📷 Photo tips (important for accurate landmarks)", expanded=True):
    st.write("AI can misplace body landmarks, especially the ankle of the foot farther from the camera. Follow these tips for a clearer photo:")
    st.markdown(
        "- Take a **full-body side-view photo** at the bottom of your comfortable squat.\n"
        "- Ask the photographer to **crouch down, hold the phone around your hip height while you squat, and keep it level**. Do not aim down from above. Step back if needed to fit your full body in the frame.\n"
        "- From the side, your two shoulders should appear roughly level and your two feet should appear at roughly the same height, with some overlap being normal. Adjust the camera, not your natural squat stance.\n"
        "- Make sure your shoulders, hips, knees, ankles and shoes are in the frame. Use similar lighting, height, distance, angle and squat phase for both photos.\n"
        "- After analysis, check the yellow landmarks, especially both ankle markers. If they are clearly misplaced, tap **Retake first photo** or **Retake second photo**."
    )

if st.session_state.first_result is None:
    st.subheader("Step 1 · First squat photo")
    first_photo = photo_input("first")
    if st.button("Analyze first photo", type="primary", disabled=first_photo is None, use_container_width=True):
        if run_analysis(first_photo, "first_result"):
            st.rerun()
    if first_photo is not None and st.button("Choose another first photo", key="clear_first_input"):
        retake_photo("first")
else:
    st.subheader("Step 1 · Your first results")
    show_analysis(st.session_state.first_result, "first")
    show_suggestions(st.session_state.first_result, "Suggestions for your next squat")

    if st.session_state.second_result is None:
        st.info("Try a small adjustment using the suggestions above, then take another photo under similar conditions.")
        st.subheader("Step 2 · Second squat photo")
        second_photo = photo_input("second")
        if st.button("Analyze second photo & compare", type="primary", disabled=second_photo is None, use_container_width=True):
            if run_analysis(second_photo, "second_result"):
                st.rerun()
        if second_photo is not None and st.button("Choose another second photo", key="clear_second_input"):
            retake_photo("second")
    else:
        st.divider()
        st.subheader("Step 2 · Your second results")
        show_analysis(st.session_state.second_result, "second")

        st.divider()
        st.subheader("Step 3 · Compare your scores")
        before, after = st.session_state.first_result, st.session_state.second_result
        comparison = compare_squats(before, after)
        delta = comparison["total_change"]
        st.metric("Overall score change", f'{before["total"]} → {after["total"]}',
                  delta=f"{delta:+d} points", delta_color="off")
        if not comparison["consistent_view"]:
            st.warning("The two photos show opposite inferred facing directions. Retake from the same side for a more reliable comparison.")

        rows = [
            {
                "Metric": COACH_NAMES[name],
                "Before": round(before["scores"][name], 1),
                "After": round(after["scores"][name], 1),
                "Change": f'{comparison["changes"][name]:+0.1f}',
            }
            for name in NAMES
        ]
        st.dataframe(rows, hide_index=True, use_container_width=True)

        show_suggestions(after, "Suggestions for your second squat")
        st.write(f"**Comparison:** {comparison['summary']}")

        st.caption("Score changes indicate closer or farther alignment with the current model, not proof of improved technique, safety, or injury risk. Compare photos from the same angle and squat phase.")

    if st.button("🔄 Start over with two new photos", use_container_width=True):
        retake_photo("first")

st.caption("Demo MVP · No account needed · Uploaded photos are processed on the app server for this session. The app does not create permanent photo files.")
