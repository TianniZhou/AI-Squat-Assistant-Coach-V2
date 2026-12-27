# AI Squat Coach

**Making movement coaching more accessible through AI and computer vision**

AI Squat Coach is an independent project that helps users understand their squat position, receive simple movement suggestions, and compare two attempts using a mobile-friendly web app. My goal is to make movement feedback more accessible to people who may not have access to personal coaching.

[Live App (Streamlit)](https://ai-squat-assistant-coach-v2.streamlit.app/) · [Original Python project (V1)](https://github.com/TianniZhou/AI-Squat-Assistant-Coach) · [Earlier hackathon demo](https://www.loom.com/share/9f69a7f9557f461291ba136681fc4142)

## Development Journey

- **Python course final project:** Drawing on my experience as a competitive athlete, AI-assisted brainstorming, and biomechanics literature, I designed six scoring metrics and built a standalone Python program using MediaPipe Pose.
- **Model development:** I manually scored seven initial photos to build and calibrate the scoring framework. I then rated thirteen additional images, compared my ratings with the program's scores, reconsidered some of my own ratings, and made further adjustments to the scoring rules and penalty curves. This helped me recognize how subjective visual judgments can influence assessment. Both sets were used to refine the model, not as independent validation data.
- **Hack for Humanity PHL, October 2026:** I adapted my existing Python program into a mobile-friendly Streamlit app, allowing users to take or upload photos, receive feedback, and compare attempts without running code.
- **HCI-informed iteration:** Through my involvement in Temple University's Human-Computer Interaction Lab, I continued developing the project independently. More than 20 people informally tried the tool and provided feedback. I used their input to simplify the interface and make suggestions more specific and easier to follow. This was informal user testing, not a formal lab study.

## How It Works

1. Take or upload a full-body, side-view squat photo with a level, lowered camera.
2. Check the estimated body landmarks, especially both ankles, before using the overall and six metric scores. Use the retake button if the markers are misplaced.
3. Read a specific suggestion for each metric and try a comfortable adjustment.
4. Take a second photo under similar conditions. Compare scores, read updated suggestions, and see which metrics increased, decreased, or stayed similar.

## Scoring Framework

MediaPipe Pose estimates 33 body landmarks. My Python scoring algorithm uses averaged left/right shoulder, hip, knee, and ankle positions to calculate angles and normalized distances.

| Metric | Weight | What the model evaluates |
| --- | ---: | --- |
| Depth | 25% | Included knee angle |
| Balance | 15% | Estimated center-of-mass alignment relative to a modeled foot support point |
| Coordination | 20% | Relationship between torso inclination and knee angle |
| Posture | 15% | Depth-dependent shoulder–knee alignment |
| Hip Load Estimate | 10% | Ratio of horizontal distances from estimated center of mass to hip and knee |
| Knee Track | 15% | Depth-adjusted forward knee-to-ankle displacement |

The model uses geometry, simplified body-position estimates, piecewise functions, and nonlinear penalties. The six scores are combined into an overall score out of 100 using the weights above.

The scoring rules, weights, and thresholds are my own, informed by literature and iterative refinement. They are not established clinical standards.

## Getting Started

**Python 3.12 · MediaPipe 0.10.21 · OpenCV · NumPy · Streamlit**

Install dependencies and launch the web app:

```bash
pip install -r requirements.txt
streamlit run app.py
```

To run the standalone Python version:

```bash
python original_squat_coach.py
```

For Streamlit Community Cloud, select Python 3.12 and use `app.py` as the entry point.

### Project Files

- `original_squat_coach.py` — Scoring model, pose analysis, and standalone program
- `squat_engine.py` — Web image processing, coaching suggestions, and comparison
- `app.py` — Interactive web interface
- `requirements.txt` and `packages.txt` — Deployment dependencies

## Research Background

Selected references that informed the project:

- [Straub & Powers (2024) — Squat biomechanics](https://doi.org/10.26603/001c.94600)
- [Winter (2009) — Biomechanics and Motor Control of Human Movement](https://doi.org/10.1002/9780470549148)
- [Caterisano et al. (2002) — Squat depth and muscle activity](https://pubmed.ncbi.nlm.nih.gov/12173958/)
- [Maddox et al. (2020) — Trunk and lower-extremity coordination](https://doi.org/10.1016/j.jbiomech.2020.109830)
- [Barrack et al. (2021) — Relative hip and knee extensor demands](https://doi.org/10.1177/1747954121997957)
- [Fry et al. (2003) — Knee position and joint torques](https://pubmed.ncbi.nlm.nih.gov/14636100/)
- [Illmeier & Rechberger (2023) — Anterior knee displacement](https://doi.org/10.3390/jcm12082955)

These references provide scientific background, not validation of my model's equations or thresholds.

## Limitations & Next Steps

- The app analyzes static 2D photos, not movement over time. Camera position, body proportions, lighting, and landmark visibility can affect the results. A heuristic visibility check warns when one side of a required joint has low visibility and rejects the photo if both sides do. This check cannot guarantee correct landmark positions; users should inspect the skeleton and retake inaccurate photos.
- Balance and hip load are geometric estimates, not direct measurements of balance, muscle activity, or joint forces. A higher score means closer agreement with the current model, not necessarily better technique or lower injury risk.
- The initial sample was small and relied on my own judgment. Independent evaluation by qualified movement professionals and comparison with reference measurements are needed.
- The app uses pretrained pose estimation and rule-based scoring. It does not learn automatically from user photos or previous scores.

In the future, I hope to improve feedback through further user testing, explore opt-in data collection with informed consent and appropriate privacy protections, incorporate expert ratings, and investigate video analysis and more adaptive scoring.

**Developed by Tianni Zhou · Temple University**

*This is an experimental educational tool, not a substitute for professional coaching or medical assessment.*
