# Career Skill Calendar — Complete Release

A mobile-friendly Streamlit application for daily learning and preparation for a backend-heavy Full Stack / Software Engineer role.

## Included

- Adaptive 45-day DSA roadmap
- 87 curated LeetCode tasks
- Extra time for Graphs, Union Find, Trees, Backtracking, and Dynamic Programming
- Direct DSA video links and LeetCode links
- 45-lesson AWS Machine Learning track
- Direct AWS ML videos, official documentation, labs, and hands-on exercises
- Complete 30-lesson Full Stack curriculum
- 80% backend / 20% frontend distribution
- Java, Spring Boot, PostgreSQL, Redis, Kafka, Docker, Kubernetes, AWS, System Design, React, Next.js, testing, and TanStack Query
- Career lessons on alternate weekdays
- Weekend portfolio projects
- Dinner and walking protected from 8:00–9:00 PM
- Late-night 15–30 minute DSA theory block
- Flexible Full Stack block that can exceed the planned time and can be resumed
- Custom videos, articles, documentation, and practice links on every major item
- Task rollover to another date
- Daily notes and confidence check-ins
- CSV persistence, backup, and restore
- No AI coach or API key required

## Run locally

### macOS / Linux

```bash
cd career_skill_calendar_complete
chmod +x run_local.sh
./run_local.sh
```

Or run manually:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py --server.address 0.0.0.0
```

### Windows

Double-click `run_local.bat`, or run:

```cmd
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py --server.address 0.0.0.0
```

Open `http://localhost:8501` on the computer. For a phone on the same Wi-Fi, open the Network URL displayed by Streamlit.

## Streamlit hosting

Push the folder to GitHub and select `app.py` in Streamlit Community Cloud. Local CSV storage may reset after a redeployment. Use the Progress page to download backups.

For durable hosting, use Docker with the `data` folder mounted to a persistent volume.

## Data

All data is preloaded in the `data` folder. See `data/README_DATA.md` for file descriptions.


## Focused daily-video fix

- Resource forms are uniquely namespaced across pages and repeated calendar blocks.
- Today's Arrays & Hash Maps resource is now a focused NeetCode hash-map lesson.
- Today's introductory AWS ML resource is now a short AWS overview instead of the full multi-hour course.
- Longer courses remain suitable as optional deep-dive material, not daily-block defaults.


## Focused-video policy

Daily DSA, AWS ML, Full Stack, and Career lessons now use direct topic-specific videos rather than playlists or multi-hour crash courses. The app displays an approximate video duration on each button. Curated video time is kept within the lesson estimate plus about 20 minutes. Weekend project resources may be longer because they are deep-dive build sessions.


## Update an existing installation without losing progress

Copy these items into your existing app folder:

- `app.py`
- `migrate_focused_videos.py`
- `data/focused_video_catalog.csv`

Then run:

```bash
python migrate_focused_videos.py
streamlit run app.py
```

The migration updates only video titles, URLs, and approximate durations. Existing statuses, percentages, dates, notes, daily plans, and custom resources remain unchanged.
