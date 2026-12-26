# AI Squat Coach

**Making movement coaching more accessible through AI and computer vision**

<!-- Add your Loom demo URL here: [Project Demo](YOUR_LOOM_URL) -->

## Overview

AI Squat Coach is a mobile-friendly web application that combines computer vision and biomechanics-informed scoring to help users better understand their squat positioning and compare two attempts.

I developed the original scoring algorithm independently after reviewing biomechanics literature, then adapted it into an interactive web application during the Hack for Humanity PHL Hackathon. I continued refining the project through my involvement in Temple University's Human-Computer Interaction (HCI) Lab.

## How It Works

1. Take or upload a full-body, side-view squat photo.
2. Receive estimated body landmarks, six movement scores, and model-based feedback.
3. Review the feedback and capture a second photo under similar conditions.
4. Compare both sets of scores and identify a suggested focus for the next attempt.

## Biomechanical Scoring Framework

MediaPipe Pose estimates 33 body landmarks. My custom Python scoring algorithm uses averaged shoulder, hip, knee, and ankle landmarks to calculate joint angles, relative positions, and normalized distances.

| Metric | Weight | Calculation |
| --- | ---: | --- |
| Squat Depth | 25% | Included knee angle with piecewise linear scoring |
| Balance Proxy | 15% | Estimated center-of-mass alignment relative to a modeled support point |
| Trunk–Knee Alignment | 20% | Depth-dependent relationship between knee angle and torso inclination |
| Postural Alignment | 15% | Normalized shoulder–knee alignment with nonlinear penalties |
| Hip-to-Knee Loading Proxy | 10% | Ratio of horizontal distances between estimated COM and hip and knee landmarks |
| Anterior Knee Displacement | 15% | Knee-to-ankle displacement normalized by estimated foot length, with a depth adjustment |

The six scoring functions use vector geometry, simplified anthropometric estimates, body-segment normalization, piecewise functions, and nonlinear penalties. The scoring thresholds and weights were designed independently and have not been experimentally validated.

## Technologies & Getting Started

Python 3.12 · MediaPipe 0.10.21 · OpenCV · NumPy · Streamlit

Install dependencies and launch the app:

    pip install -r requirements.txt
    streamlit run app.py

For standalone image analysis:

    python original_squat_coach.py

For Streamlit Community Cloud, select Python 3.12 and use app.py as the entry point.

## Project Structure

- original_squat_coach.py — Original scoring model, image analysis, and feedback
- squat_engine.py — Web image processing and two-photo comparison
- app.py — Interactive Streamlit web interface
- requirements.txt — Python dependencies
- packages.txt — System dependencies for Linux deployment

## Research Background

Selected references and further reading:

- [Straub & Powers (2024) — Squat biomechanics](https://doi.org/10.26603/001c.94600)
- [Winter (2009) — Biomechanics and Motor Control of Human Movement](https://doi.org/10.1002/9780470549148)
- [Caterisano et al. (2002) — Squat depth and muscle activity](https://pubmed.ncbi.nlm.nih.gov/12173958/)
- [Maddox et al. (2020) — Trunk and lower-extremity coordination](https://doi.org/10.1016/j.jbiomech.2020.109830)
- [Barrack et al. (2021) — Relative hip and knee extensor demands](https://doi.org/10.1177/1747954121997957)
- [Fry et al. (2003) — Knee position and joint torques](https://pubmed.ncbi.nlm.nih.gov/14636100/)
- [Illmeier & Rechberger (2023) — Anterior knee displacement](https://doi.org/10.3390/jcm12082955)

These references provide scientific background, not validation of the model's specific equations or scoring thresholds.

## Limitations & Future Development

The prototype analyzes static 2-D images. Balance and joint-loading indicators are simplified geometric proxies, not direct measurements. Camera angle, body proportions, and landmark visibility may affect the results. A higher score indicates closer agreement with the current model, not necessarily better technique or lower injury risk.

Future development may include validation against reference measurements and professional assessments, video-based analysis, and more adaptive feedback.

**Developed by Tianni Zhou · Temple University**

*An experimental educational tool, not a substitute for professional coaching or medical assessment.*
