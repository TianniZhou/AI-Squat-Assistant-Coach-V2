# AI Squat Coach

**Making movement coaching more accessible through AI and computer vision**

<!-- Add your Loom demo link and, optionally, your deployed Streamlit link here. -->
<!-- Example: [Project Demo](YOUR_LOOM_URL) -->

## Overview

AI Squat Coach is a mobile-friendly web prototype that combines computer vision and biomechanics-informed scoring to help users understand their squat positioning and compare two attempts using ordinary photos.

I independently designed the scoring framework and adapted it into an interactive application during the Hack for Humanity PHL Hackathon. The project explores how human movement science and AI can support accessible, interpretable feedback.

## How it works

1. Take or upload a full-body, side-view squat photo.
2. Receive estimated body landmarks, six metric scores and model-based feedback.
3. Review the feedback and take another photo under similar conditions.
4. Compare the scores and identify a suggested focus for the next attempt.

## Biomechanical scoring framework

MediaPipe Pose estimates 33 body landmarks. My custom Python algorithm averages the left and right shoulder, hip, knee and ankle landmarks, then uses vector geometry, normalized body-segment distances and geometric proxies to generate six weighted scores.

| Metric | Weight | Method |
| --- | ---: | --- |
| Squat Depth | 25% | Included knee angle and piecewise linear scoring |
| Balance Proxy | 15% | Estimated horizontal COM alignment relative to a modeled support point |
| Trunk–Knee Alignment | 20% | Depth-dependent relationship between torso inclination and knee angle |
| Postural Alignment | 15% | Normalized shoulder–knee offset with nonlinear penalties |
| Hip-to-Knee Loading Proxy | 10% | Ratio of estimated COM-to-hip and COM-to-knee horizontal distances |
| Anterior Knee Displacement | 15% | Normalized knee-to-ankle displacement with a depth-dependent adjustment |

The six original scoring functions, thresholds and weights are author-defined. The overall score reflects agreement with the current model, not a clinically validated measure of movement quality.

See [Model Methods & Research Background](METHODS.md) for the equations, scientific references, assumptions and proposed validation approach.

## Getting started

Requires **Python 3.12**. Create a virtual environment, then install the pinned dependencies and run the app:

    pip install -r requirements.txt
    streamlit run app.py

For the standalone image-analysis script:

    python original_squat_coach.py

For Streamlit Community Cloud, select Python 3.12 and set the entry point to app.py. The repository includes packages.txt for Linux deployment.

## Project structure

- original_squat_coach.py — Original scoring model, shared image analysis and feedback
- squat_engine.py — Web image decoding and two-photo comparison
- app.py — Mobile-friendly Streamlit interface
- METHODS.md — Equations, scientific background and limitations
- tests/ — Reproducible software regression tests using synthetic landmarks
- TESTING.md — Verification results and manual real-photo checklist
- requirements.txt / requirements-lock.txt — Tested dependencies and exact environment snapshot

## Testing and limitations

Run the software tests:

    python -m unittest discover -s tests -v

See [Software Verification](TESTING.md) for test details. The tests check agreement with the original numeric model, feedback directions, invalid inputs, image processing and the Streamlit comparison view. Synthetic test results are software verification, **not clinical validation**.

The prototype analyzes static 2-D images; it cannot directly measure dynamic coordination, center of pressure, actual joint forces, muscle activation or injury risk. Camera angle, occlusion and body proportions can affect scores. Future research will compare measurements with reference data and professional assessments, evaluate repeatability, and explore video-based feedback.

**Developed by Tianni Zhou · Temple University**

*Experimental educational prototype; not a substitute for professional coaching, medical assessment or individualized rehabilitation advice.*
