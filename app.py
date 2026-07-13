from __future__ import annotations

import io
import os
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd
import streamlit as st
from filelock import FileLock

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)
LOCK_FILE = DATA_DIR / ".write.lock"

FILES = {
    "roadmap": DATA_DIR / "roadmap.csv",
    "leetcode": DATA_DIR / "leetcode_tasks.csv",
    "dsa": DATA_DIR / "dsa_resources.csv",
    "aws": DATA_DIR / "aws_ml_track.csv",
    "fullstack": DATA_DIR / "fullstack_track.csv",
    "career": DATA_DIR / "career_track.csv",
    "projects": DATA_DIR / "weekend_projects.csv",
    "daily": DATA_DIR / "daily_plan.csv",
    "notes": DATA_DIR / "daily_notes.csv",
    "resources": DATA_DIR / "task_resources.csv",
    "settings": DATA_DIR / "settings.csv",
}

SCHEMAS = {
    "roadmap": [
        "topic_order", "topic", "recommended_days", "max_days", "weak_area",
        "status", "days_spent", "confidence", "problems_solved", "problems_total",
        "started_on", "completed_on", "notes",
    ],
    "leetcode": [
        "task_id", "topic", "task_type", "title", "difficulty", "resource_url",
        "status", "completed_on", "notes",
    ],
    "dsa": [
        "topic_order", "topic", "video_title", "video_url", "video_minutes", "article_title",
        "article_url", "practice_title", "practice_url", "theory_checklist", "notes",
    ],
    "aws": [
        "lesson_order", "phase", "topic", "goal", "estimated_minutes", "video_title",
        "video_url", "video_minutes", "docs_title", "docs_url", "lab_title", "lab_url", "hands_on",
        "status", "progress_percent", "started_on", "completed_on", "notes",
    ],
    "fullstack": [
        "lesson_order", "area", "subtrack", "topic", "goal", "estimated_minutes",
        "video_title", "video_url", "video_minutes", "docs_title", "docs_url", "hands_on", "status",
        "progress_percent", "started_on", "completed_on", "notes",
    ],
    "career": [
        "lesson_order", "category", "topic", "goal", "estimated_minutes",
        "video_title", "video_url", "video_minutes", "docs_url", "status", "progress_percent",
        "completed_on", "notes",
    ],
    "projects": [
        "project_order", "title", "goal", "skills", "video_url", "docs_url",
        "status", "progress_percent", "notes",
    ],
    "daily": [
        "plan_date", "block_order", "start_time", "end_time", "category", "title",
        "item_type", "item_id", "status", "notes", "rolled_from",
    ],
    "notes": [
        "note_date", "energy", "difficulty", "confidence", "continue_topic", "wins",
        "blockers", "notes", "updated_at",
    ],
    "resources": [
        "resource_id", "parent_type", "parent_id", "resource_type", "title", "url",
        "notes", "created_at",
    ],
    "settings": ["key", "value"],
}

STATUSES = ["Planned", "In Progress", "Completed", "Skipped"]
RESOURCE_TYPES = ["Video", "Documentation", "Article", "Course", "Practice", "Other"]

st.set_page_config(
    page_title="Career Skill Calendar",
    page_icon="📅",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
    .block-container {max-width: 1120px; padding-top: .8rem; padding-bottom: 5rem;}
    .hero {border:1px solid rgba(128,128,128,.22); border-radius:18px; padding:16px; margin-bottom:14px;}
    .mini-card {border:1px solid rgba(128,128,128,.20); border-radius:14px; padding:12px; margin-bottom:9px;}
    .muted {font-size:.82rem; opacity:.72;}
    div[data-testid="stMetric"] {border:1px solid rgba(128,128,128,.18); border-radius:14px; padding:9px;}
    div[data-testid="stLinkButton"] a {min-height:44px; display:flex; align-items:center; justify-content:center;}
    @media (max-width: 768px) {
        .block-container {padding-left:.65rem; padding-right:.65rem; padding-top:.4rem;}
        h1 {font-size:1.55rem !important;}
        h2 {font-size:1.25rem !important;}
        h3 {font-size:1.05rem !important;}
        .hero {padding:13px; border-radius:14px;}
        .mini-card {padding:10px; border-radius:12px;}
        button {min-height:44px;}
        div[data-testid="stHorizontalBlock"] {gap:.35rem;}
        [data-testid="stMetricValue"] {font-size:1.15rem;}
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ------------------------------------------------------------------
# CSV persistence
# ------------------------------------------------------------------
def empty_df(columns: list[str]) -> pd.DataFrame:
    return pd.DataFrame(columns=columns)


def read_table(name: str) -> pd.DataFrame:
    path = FILES[name]
    columns = SCHEMAS[name]
    if not path.exists() or path.stat().st_size == 0:
        return empty_df(columns)
    try:
        frame = pd.read_csv(path, dtype=str, keep_default_na=False)
    except pd.errors.EmptyDataError:
        return empty_df(columns)
    for column in columns:
        if column not in frame.columns:
            frame[column] = ""
    return frame[columns]


def write_table(name: str, frame: pd.DataFrame) -> None:
    path = FILES[name]
    columns = SCHEMAS[name]
    for column in columns:
        if column not in frame.columns:
            frame[column] = ""
    temp = path.with_suffix(path.suffix + ".tmp")
    with FileLock(str(LOCK_FILE), timeout=10):
        frame[columns].to_csv(temp, index=False)
        os.replace(temp, path)


def next_id(frame: pd.DataFrame, column: str) -> str:
    if frame.empty:
        return "1"
    values = pd.to_numeric(frame[column], errors="coerce").dropna()
    return str(int(values.max()) + 1 if not values.empty else 1)


def valid_url(value: str) -> bool:
    parsed = urlparse(value.strip())
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def settings_map() -> dict[str, str]:
    frame = read_table("settings")
    return dict(zip(frame["key"], frame["value"]))


# ------------------------------------------------------------------
# Progress helpers
# ------------------------------------------------------------------
def sorted_numeric(frame: pd.DataFrame, column: str) -> pd.DataFrame:
    result = frame.copy()
    result["_sort"] = pd.to_numeric(result[column], errors="coerce")
    return result.sort_values("_sort").drop(columns="_sort")


def current_topic() -> pd.Series:
    roadmap = sorted_numeric(read_table("roadmap"), "topic_order")
    active = roadmap[roadmap["status"] == "Active"]
    if not active.empty:
        return active.iloc[0]
    remaining = roadmap[roadmap["status"] != "Completed"]
    return remaining.iloc[0] if not remaining.empty else roadmap.iloc[-1]


def current_track_lesson(name: str, id_column: str = "lesson_order") -> pd.Series | None:
    frame = sorted_numeric(read_table(name), id_column)
    if frame.empty:
        return None
    remaining = frame[frame["status"] != "Completed"]
    return remaining.iloc[0] if not remaining.empty else frame.iloc[-1]


def row_by_id(name: str, id_column: str, value: str) -> pd.Series | None:
    frame = read_table(name)
    found = frame[frame[id_column] == str(value)]
    return found.iloc[0] if not found.empty else None


def update_roadmap_counts() -> None:
    roadmap = read_table("roadmap")
    tasks = read_table("leetcode")
    for idx, row in roadmap.iterrows():
        topic_tasks = tasks[tasks["topic"] == row["topic"]]
        total = len(topic_tasks)
        solved = len(topic_tasks[topic_tasks["status"] == "Completed"])
        roadmap.loc[idx, "problems_total"] = str(total)
        roadmap.loc[idx, "problems_solved"] = str(solved)
    write_table("roadmap", roadmap)


def complete_current_topic(confidence: int) -> None:
    roadmap = sorted_numeric(read_table("roadmap"), "topic_order")
    active = roadmap.index[roadmap["status"] == "Active"].tolist()
    if not active:
        return
    idx = active[0]
    roadmap.loc[idx, "status"] = "Completed"
    roadmap.loc[idx, "confidence"] = str(confidence)
    roadmap.loc[idx, "completed_on"] = str(date.today())
    later = roadmap[pd.to_numeric(roadmap["topic_order"]) > int(roadmap.loc[idx, "topic_order"])]
    if not later.empty:
        next_idx = later.index[0]
        roadmap.loc[next_idx, "status"] = "Active"
        roadmap.loc[next_idx, "started_on"] = str(date.today())
    write_table("roadmap", roadmap)


def save_track_progress(name: str, id_column: str, item_id: str, status: str, progress: int, notes: str) -> None:
    frame = read_table(name)
    mask = frame[id_column] == str(item_id)
    if not mask.any():
        return
    frame.loc[mask, "status"] = status
    frame.loc[mask, "progress_percent"] = str(progress)
    frame.loc[mask, "notes"] = notes.strip()
    if "started_on" in frame.columns and status == "In Progress" and not frame.loc[mask, "started_on"].iloc[0]:
        frame.loc[mask, "started_on"] = str(date.today())
    if status == "Completed":
        frame.loc[mask, "progress_percent"] = "100"
        if "completed_on" in frame.columns:
            frame.loc[mask, "completed_on"] = str(date.today())
    write_table(name, frame)


# ------------------------------------------------------------------
# Resource manager
# ------------------------------------------------------------------
def resources_for(parent_type: str, parent_id: str) -> pd.DataFrame:
    frame = read_table("resources")
    return frame[
        (frame["parent_type"] == str(parent_type)) &
        (frame["parent_id"] == str(parent_id))
    ].sort_values("created_at")


def add_resource(parent_type: str, parent_id: str, resource_type: str, title: str, url: str, notes: str) -> None:
    frame = read_table("resources")
    row = {
        "resource_id": next_id(frame, "resource_id"),
        "parent_type": str(parent_type),
        "parent_id": str(parent_id),
        "resource_type": resource_type,
        "title": title.strip(),
        "url": url.strip(),
        "notes": notes.strip(),
        "created_at": datetime.now().isoformat(timespec="seconds"),
    }
    frame = pd.concat([frame, pd.DataFrame([row])], ignore_index=True)
    write_table("resources", frame)


def delete_resource(resource_id: str) -> None:
    frame = read_table("resources")
    write_table("resources", frame[frame["resource_id"] != str(resource_id)])


def render_resource_manager(parent_type: str, parent_id: str, key_prefix: str) -> None:
    existing = resources_for(parent_type, parent_id)
    if not existing.empty:
        st.markdown("**Your additional resources**")
        for _, resource in existing.iterrows():
            with st.container(border=True):
                left, right = st.columns([4, 1])
                with left:
                    st.markdown(f"**{resource['title']}**")
                    st.caption(resource["resource_type"])
                    if resource["notes"]:
                        st.write(resource["notes"])
                    st.link_button("Open resource", resource["url"], use_container_width=True)
                with right:
                    if st.button("Delete", key=f"{key_prefix}_delete_{resource['resource_id']}", use_container_width=True):
                        delete_resource(resource["resource_id"])
                        st.rerun()
    form_key = f"{key_prefix}_{parent_type}_{parent_id}_resource_form"
    with st.expander("Add another video or link"):
        with st.form(form_key, clear_on_submit=True):
            resource_type = st.selectbox("Type", RESOURCE_TYPES, key=f"{form_key}_type")
            title = st.text_input("Resource title", key=f"{form_key}_title")
            url = st.text_input("URL", placeholder="https://...", key=f"{form_key}_url")
            notes = st.text_area("Optional notes", key=f"{form_key}_notes")
            if st.form_submit_button("Add resource", use_container_width=True):
                if not title.strip():
                    st.error("Enter a resource title.")
                elif not valid_url(url):
                    st.error("Enter a valid http:// or https:// URL.")
                else:
                    add_resource(parent_type, parent_id, resource_type, title, url, notes)
                    st.success("Resource added.")
                    st.rerun()


# ------------------------------------------------------------------
# Calendar generation
# ------------------------------------------------------------------
def career_day(day: date) -> bool:
    return day.weekday() in {0, 2, 4}


def generate_day(plan_date: date) -> bool:
    daily = read_table("daily")
    if not daily[daily["plan_date"] == str(plan_date)].empty:
        return False

    cfg = settings_map()
    topic = current_topic()
    aws = current_track_lesson("aws")
    fullstack = current_track_lesson("fullstack")
    career = current_track_lesson("career") if career_day(plan_date) else None

    rows = [
        {
            "plan_date": str(plan_date), "block_order": "1",
            "start_time": cfg["leetcode_start"], "end_time": cfg["leetcode_end"],
            "category": "LeetCode", "title": f"Practice: {topic['topic']}",
            "item_type": "dsa", "item_id": topic["topic_order"],
            "status": "Planned", "notes": "", "rolled_from": "",
        },
        {
            "plan_date": str(plan_date), "block_order": "2",
            "start_time": cfg["aws_start"], "end_time": cfg["aws_end"],
            "category": "AWS ML", "title": f"Lesson {aws['lesson_order']}: {aws['topic']}" if aws is not None else "AWS ML",
            "item_type": "aws", "item_id": aws["lesson_order"] if aws is not None else "",
            "status": "Planned", "notes": "", "rolled_from": "",
        },
        {
            "plan_date": str(plan_date), "block_order": "3",
            "start_time": cfg["break_start"], "end_time": cfg["break_end"],
            "category": "Break", "title": "Screen break",
            "item_type": "none", "item_id": "", "status": "Planned", "notes": "", "rolled_from": "",
        },
        {
            "plan_date": str(plan_date), "block_order": "4",
            "start_time": cfg["dinner_walk_start"], "end_time": cfg["dinner_walk_end"],
            "category": "Dinner + Walking", "title": "Dinner and walking",
            "item_type": "none", "item_id": "", "status": "Planned", "notes": "", "rolled_from": "",
        },
    ]

    if career is not None:
        rows.append({
            "plan_date": str(plan_date), "block_order": "5",
            "start_time": cfg["career_start"], "end_time": cfg["career_end"],
            "category": "Career", "title": career["topic"],
            "item_type": "career", "item_id": career["lesson_order"],
            "status": "Planned", "notes": "", "rolled_from": "",
        })
    else:
        rows.append({
            "plan_date": str(plan_date), "block_order": "5",
            "start_time": cfg["career_start"], "end_time": cfg["career_end"],
            "category": "Reflection", "title": "Write what you learned and one blocker",
            "item_type": "none", "item_id": "", "status": "Planned", "notes": "", "rolled_from": "",
        })

    rows.extend([
        {
            "plan_date": str(plan_date), "block_order": "6",
            "start_time": cfg["dsa_start"], "end_time": cfg["dsa_end"],
            "category": "DSA Theory", "title": f"Theory: {topic['topic']}",
            "item_type": "dsa", "item_id": topic["topic_order"],
            "status": "Planned", "notes": "", "rolled_from": "",
        },
        {
            "plan_date": str(plan_date), "block_order": "7",
            "start_time": cfg["fullstack_start"], "end_time": cfg["fullstack_end"],
            "category": "Full Stack", "title": f"{fullstack['topic']}" if fullstack is not None else "Full Stack",
            "item_type": "fullstack", "item_id": fullstack["lesson_order"] if fullstack is not None else "",
            "status": "Planned", "notes": "Flexible: stop and resume when needed.", "rolled_from": "",
        },
    ])

    daily = pd.concat([daily, pd.DataFrame(rows)], ignore_index=True)
    write_table("daily", daily)
    return True


def rollover_incomplete(source: date, target: date) -> int:
    daily = read_table("daily")
    source_rows = daily[
        (daily["plan_date"] == str(source)) &
        (daily["status"].isin(["Planned", "In Progress"]))
    ]
    target_rows = daily[daily["plan_date"] == str(target)]
    count = 0
    for _, row in source_rows.iterrows():
        duplicate = target_rows[
            (target_rows["category"] == row["category"]) &
            (target_rows["item_type"] == row["item_type"]) &
            (target_rows["item_id"] == row["item_id"])
        ]
        if duplicate.empty:
            new_row = row.copy()
            new_row["plan_date"] = str(target)
            new_row["status"] = "Planned"
            new_row["rolled_from"] = str(source)
            daily = pd.concat([daily, pd.DataFrame([new_row])], ignore_index=True)
            count += 1
    write_table("daily", daily)
    return count


def backup_bytes() -> bytes:
    memory = io.BytesIO()
    with zipfile.ZipFile(memory, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in DATA_DIR.glob("*.csv"):
            archive.writestr(path.name, path.read_bytes())
    return memory.getvalue()


# ------------------------------------------------------------------
# Shared renderers
# ------------------------------------------------------------------
def render_dsa_resources(topic_order: str, show_problems: bool = True, key_scope: str = "dsa") -> None:
    roadmap_row = row_by_id("roadmap", "topic_order", topic_order)
    resource = row_by_id("dsa", "topic_order", topic_order)
    if roadmap_row is None:
        return
    if resource is not None:
        v, a, p = st.columns(3)
        v.link_button(f"Watch video (~{resource['video_minutes']} min)", resource["video_url"], use_container_width=True)
        a.link_button("Open roadmap", resource["article_url"], use_container_width=True)
        p.link_button("Open study plans", resource["practice_url"], use_container_width=True)
        st.caption(resource["theory_checklist"])
    if show_problems:
        tasks = read_table("leetcode")
        remaining = tasks[(tasks["topic"] == roadmap_row["topic"]) & (tasks["status"] != "Completed")].head(2)
        if not remaining.empty:
            st.markdown("**Next problems**")
            for _, task in remaining.iterrows():
                cols = st.columns([4, 1])
                cols[0].write(f"{task['title']} · {task['difficulty']}")
                cols[1].link_button("Open", task["resource_url"], use_container_width=True)
    render_resource_manager("dsa", topic_order, f"{key_scope}_dsa_{topic_order}")


def render_aws_lesson(lesson_id: str, key_scope: str = "aws") -> None:
    row = row_by_id("aws", "lesson_order", lesson_id)
    if row is None:
        return
    st.markdown(f"**Lesson {row['lesson_order']}: {row['topic']}**")
    st.write(row["goal"])
    st.caption(f"{row['phase']} · Estimated {row['estimated_minutes']} minutes")
    v, d, l = st.columns(3)
    v.link_button(f"Watch video (~{row['video_minutes']} min)", row["video_url"], use_container_width=True)
    d.link_button("Open docs", row["docs_url"], use_container_width=True)
    l.link_button("Open lab", row["lab_url"], use_container_width=True)
    st.info(row["hands_on"])
    render_resource_manager("aws", lesson_id, f"{key_scope}_aws_{lesson_id}")


def render_fullstack_lesson(lesson_id: str, key_scope: str = "fullstack") -> None:
    row = row_by_id("fullstack", "lesson_order", lesson_id)
    if row is None:
        return
    st.markdown(f"**{row['topic']}**")
    st.write(row["goal"])
    st.caption(f"{row['area']} · {row['subtrack']} · Estimated {row['estimated_minutes']} minutes")
    v, d = st.columns(2)
    v.link_button(f"Watch video (~{row['video_minutes']} min)", row["video_url"], use_container_width=True)
    d.link_button("Open docs", row["docs_url"], use_container_width=True)
    st.info(row["hands_on"])
    render_resource_manager("fullstack", lesson_id, f"{key_scope}_fullstack_{lesson_id}")


def render_career_lesson(lesson_id: str, key_scope: str = "career") -> None:
    row = row_by_id("career", "lesson_order", lesson_id)
    if row is None:
        return
    st.markdown(f"**{row['topic']}**")
    st.write(row["goal"])
    st.caption(f"{row['category']} · Estimated {row['estimated_minutes']} minutes")
    v, d = st.columns(2)
    v.link_button(f"Watch video (~{row['video_minutes']} min)", row["video_url"], use_container_width=True)
    d.link_button("Open guide", row["docs_url"], use_container_width=True)
    render_resource_manager("career", lesson_id, f"{key_scope}_career_{lesson_id}")


# ------------------------------------------------------------------
# Navigation
# ------------------------------------------------------------------
update_roadmap_counts()
st.title("Career Skill Calendar")
st.caption("Adaptive DSA, AWS ML, backend-heavy Full Stack, career preparation, walking, rest, and flexible progress tracking.")

page = st.radio(
    "Navigation",
    ["Today", "Calendar", "Roadmap", "Problems", "AWS ML", "Full Stack", "Career", "Projects", "Progress", "Settings"],
    horizontal=True,
    label_visibility="collapsed",
)


# ------------------------------------------------------------------
# Today
# ------------------------------------------------------------------
if page == "Today":
    generate_day(date.today())
    daily = read_table("daily")
    today_rows = sorted_numeric(daily[daily["plan_date"] == str(date.today())], "block_order")
    topic = current_topic()

    st.markdown(
        f"""
        <div class="hero">
            <div class="muted">CURRENT DSA TOPIC</div>
            <div style="font-size:1.35rem;font-weight:700;">{topic['topic']}</div>
            <div class="muted">Recommended {topic['recommended_days']} days · Can extend to {topic['max_days']} days · Confidence {topic['confidence']}/5</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c1, c2, c3 = st.columns(3)
    c1.metric("Problems", f"{topic['problems_solved']}/{topic['problems_total']}")
    c2.metric("Days spent", topic["days_spent"])
    completed_today = len(today_rows[today_rows["status"] == "Completed"])
    c3.metric("Completed today", f"{completed_today}/{len(today_rows)}")

    st.subheader("Today's plan")
    for idx, block in today_rows.iterrows():
        label = f"{block['start_time']}–{block['end_time']} · {block['title']}"
        with st.expander(label, expanded=block["category"] in {"LeetCode", "AWS ML"}):
            st.caption(block["category"])
            if block["rolled_from"]:
                st.caption(f"Rolled over from {block['rolled_from']}")

            if block["item_type"] == "dsa":
                render_dsa_resources(block["item_id"], show_problems=block["category"] == "LeetCode", key_scope=f"today_{idx}")
            elif block["item_type"] == "aws":
                render_aws_lesson(block["item_id"], key_scope=f"today_{idx}")
            elif block["item_type"] == "fullstack":
                render_fullstack_lesson(block["item_id"], key_scope=f"today_{idx}")
            elif block["item_type"] == "career":
                render_career_lesson(block["item_id"], key_scope=f"today_{idx}")
            elif block["category"] == "Dinner + Walking":
                st.write("Keep this hour protected for dinner and walking. Adjust the walk length based on energy and weather.")

            with st.form(f"today_block_{idx}"):
                status = st.selectbox("Status", STATUSES, index=STATUSES.index(block["status"]))
                notes = st.text_area("Block notes", value=block["notes"])
                if st.form_submit_button("Save block", use_container_width=True):
                    all_daily = read_table("daily")
                    all_daily.loc[idx, "status"] = status
                    all_daily.loc[idx, "notes"] = notes
                    write_table("daily", all_daily)
                    st.success("Saved.")
                    st.rerun()

    st.subheader("End-of-day check-in")
    with st.form("daily_checkin"):
        energy = st.slider("Energy", 1, 5, 3)
        difficulty = st.slider("Topic difficulty", 1, 5, 3)
        confidence = st.slider("Confidence after studying", 1, 5, int(topic["confidence"] or 1))
        continue_topic = st.radio("Continue this topic tomorrow?", ["Yes", "No"], horizontal=True)
        wins = st.text_area("Wins")
        blockers = st.text_area("Blockers")
        if st.form_submit_button("Save check-in", type="primary", use_container_width=True):
            notes_df = read_table("notes")
            notes_df = notes_df[notes_df["note_date"] != str(date.today())]
            notes_df = pd.concat([notes_df, pd.DataFrame([{
                "note_date": str(date.today()), "energy": str(energy),
                "difficulty": str(difficulty), "confidence": str(confidence),
                "continue_topic": continue_topic, "wins": wins, "blockers": blockers,
                "notes": "", "updated_at": datetime.now().isoformat(timespec="seconds"),
            }])], ignore_index=True)
            write_table("notes", notes_df)

            roadmap = read_table("roadmap")
            mask = roadmap["status"] == "Active"
            if mask.any():
                roadmap.loc[mask, "confidence"] = str(confidence)
                roadmap.loc[mask, "days_spent"] = roadmap.loc[mask, "days_spent"].apply(lambda x: str(int(x or 0) + 1))
                write_table("roadmap", roadmap)
            if continue_topic == "No" and confidence >= 3:
                complete_current_topic(confidence)
            st.success("Check-in saved.")
            st.rerun()

    if st.button("Roll unfinished blocks to tomorrow", use_container_width=True):
        moved = rollover_incomplete(date.today(), date.today() + timedelta(days=1))
        st.success(f"Moved {moved} unfinished blocks.")


# ------------------------------------------------------------------
# Calendar
# ------------------------------------------------------------------
elif page == "Calendar":
    selected = st.date_input("Date", date.today())
    generate_day(selected)
    daily = read_table("daily")
    selected_rows = sorted_numeric(daily[daily["plan_date"] == str(selected)], "block_order")
    st.header(selected.strftime("%A, %B %d"))

    for idx, block in selected_rows.iterrows():
        with st.expander(f"{block['start_time']}–{block['end_time']} · {block['title']}"):
            st.caption(block["category"])
            if block["item_type"] == "dsa":
                render_dsa_resources(block["item_id"], show_problems=block["category"] == "LeetCode", key_scope=f"calendar_{selected}_{idx}")
            elif block["item_type"] == "aws":
                render_aws_lesson(block["item_id"], key_scope=f"calendar_{selected}_{idx}")
            elif block["item_type"] == "fullstack":
                render_fullstack_lesson(block["item_id"], key_scope=f"calendar_{selected}_{idx}")
            elif block["item_type"] == "career":
                render_career_lesson(block["item_id"], key_scope=f"calendar_{selected}_{idx}")
            status = st.selectbox("Status", STATUSES, index=STATUSES.index(block["status"]), key=f"cal_status_{idx}")
            if st.button("Save status", key=f"cal_save_{idx}", use_container_width=True):
                daily.loc[idx, "status"] = status
                write_table("daily", daily)
                st.rerun()

    st.subheader("Flexible rescheduling")
    target = st.date_input("Move unfinished blocks to", selected + timedelta(days=1), key="move_target")
    if st.button("Move unfinished blocks", use_container_width=True):
        moved = rollover_incomplete(selected, target)
        st.success(f"Moved {moved} blocks.")

    st.subheader("Add a custom block")
    with st.form("custom_block", clear_on_submit=True):
        start = st.time_input("Start")
        end = st.time_input("End")
        category = st.text_input("Category", "Personal")
        title = st.text_input("Title")
        notes = st.text_area("Notes")
        if st.form_submit_button("Add block", use_container_width=True):
            if end <= start:
                st.error("End time must be after start time.")
            elif not title.strip():
                st.error("Enter a title.")
            else:
                all_daily = read_table("daily")
                day_rows = all_daily[all_daily["plan_date"] == str(selected)]
                order = str(len(day_rows) + 1)
                new = {
                    "plan_date": str(selected), "block_order": order,
                    "start_time": start.strftime("%H:%M"), "end_time": end.strftime("%H:%M"),
                    "category": category.strip(), "title": title.strip(), "item_type": "none",
                    "item_id": "", "status": "Planned", "notes": notes.strip(), "rolled_from": "",
                }
                all_daily = pd.concat([all_daily, pd.DataFrame([new])], ignore_index=True)
                write_table("daily", all_daily)
                st.success("Custom block added.")
                st.rerun()


# ------------------------------------------------------------------
# Roadmap
# ------------------------------------------------------------------
elif page == "Roadmap":
    update_roadmap_counts()
    roadmap = sorted_numeric(read_table("roadmap"), "topic_order")
    st.header("Adaptive 45-Day DSA Roadmap")
    st.write("Each concept remains active until you mark it complete. Graphs and dynamic programming have extra recommended time.")

    for _, row in roadmap.iterrows():
        icon = "✅" if row["status"] == "Completed" else ("🔥" if row["status"] == "Active" else "🔒")
        with st.expander(f"{icon} {row['topic']}", expanded=row["status"] == "Active"):
            a, b, c, d = st.columns(4)
            a.metric("Recommended", f"{row['recommended_days']} days")
            b.metric("Maximum", f"{row['max_days']} days")
            c.metric("Problems", f"{row['problems_solved']}/{row['problems_total']}")
            d.metric("Confidence", f"{row['confidence']}/5")
            if row["weak_area"] == "Yes":
                st.info("Extra practice is intentionally allocated to this topic.")
            render_dsa_resources(row["topic_order"], show_problems=False, key_scope=f"roadmap_{row['topic_order']}")
            if row["status"] == "Active":
                c1, c2 = st.columns(2)
                if c1.button("Add another practice day", key=f"extend_{row['topic_order']}", use_container_width=True):
                    frame = read_table("roadmap")
                    mask = frame["topic_order"] == row["topic_order"]
                    frame.loc[mask, "days_spent"] = str(int(row["days_spent"] or 0) + 1)
                    write_table("roadmap", frame)
                    st.rerun()
                if c2.button("Mark topic complete", key=f"complete_{row['topic_order']}", use_container_width=True):
                    complete_current_topic(int(row["confidence"] or 3))
                    st.rerun()


# ------------------------------------------------------------------
# Problems
# ------------------------------------------------------------------
elif page == "Problems":
    roadmap = sorted_numeric(read_table("roadmap"), "topic_order")
    topic_name = st.selectbox("Topic", roadmap["topic"].tolist(), index=max(0, roadmap["topic"].tolist().index(current_topic()["topic"])))
    tasks = read_table("leetcode")
    view = tasks[tasks["topic"] == topic_name]
    st.header(topic_name)

    topic_row = roadmap[roadmap["topic"] == topic_name].iloc[0]
    render_dsa_resources(topic_row["topic_order"], show_problems=False, key_scope="problems_header")

    for idx, task in view.iterrows():
        icon = "✅" if task["status"] == "Completed" else ("🟡" if task["status"] == "In Progress" else "⬜")
        with st.expander(f"{icon} {task['title']} · {task['difficulty']}"):
            st.link_button("Open LeetCode", task["resource_url"], use_container_width=True)
            with st.form(f"problem_form_{task['task_id']}"):
                status = st.selectbox("Status", STATUSES, index=STATUSES.index(task["status"]))
                notes = st.text_area("Notes", value=task["notes"])
                if st.form_submit_button("Save problem", use_container_width=True):
                    all_tasks = read_table("leetcode")
                    mask = all_tasks["task_id"] == task["task_id"]
                    all_tasks.loc[mask, "status"] = status
                    all_tasks.loc[mask, "notes"] = notes
                    all_tasks.loc[mask, "completed_on"] = str(date.today()) if status == "Completed" else ""
                    write_table("leetcode", all_tasks)
                    update_roadmap_counts()
                    st.rerun()
            render_resource_manager("leetcode", task["task_id"], f"problem_{task['task_id']}")


# ------------------------------------------------------------------
# AWS ML
# ------------------------------------------------------------------
elif page == "AWS ML":
    lessons = sorted_numeric(read_table("aws"), "lesson_order")
    current = current_track_lesson("aws")
    completed = len(lessons[lessons["status"] == "Completed"])
    st.header("AWS Machine Learning Track")
    st.caption("45 lessons with direct videos, official AWS documentation, hands-on labs, notes, and resumable progress.")
    a, b, c = st.columns(3)
    a.metric("Completed", f"{completed}/{len(lessons)}")
    b.metric("Current lesson", current["lesson_order"] if current is not None else "-")
    c.metric("Progress", f"{completed / len(lessons):.0%}" if len(lessons) else "0%")
    st.progress(completed / len(lessons) if len(lessons) else 0)

    if current is not None:
        st.markdown(f"### Current: Lesson {current['lesson_order']} — {current['topic']}")
        render_aws_lesson(current["lesson_order"], key_scope="aws_current")
        with st.form("aws_current_progress"):
            progress = st.slider("Progress", 0, 100, int(current["progress_percent"] or 0), step=5)
            status = st.selectbox("Status", STATUSES, index=STATUSES.index(current["status"]))
            notes = st.text_area("Notes and resume point", value=current["notes"])
            if st.form_submit_button("Save current lesson", type="primary", use_container_width=True):
                if progress == 100:
                    status = "Completed"
                elif progress > 0 and status == "Planned":
                    status = "In Progress"
                save_track_progress("aws", "lesson_order", current["lesson_order"], status, progress, notes)
                st.rerun()

    phases = ["All"] + sorted(lessons["phase"].unique().tolist())
    selected_phase = st.selectbox("Filter by phase", phases)
    view = lessons if selected_phase == "All" else lessons[lessons["phase"] == selected_phase]
    for _, row in view.iterrows():
        icon = "✅" if row["status"] == "Completed" else ("🟡" if row["status"] == "In Progress" else "⬜")
        with st.expander(f"{icon} {row['lesson_order']}. {row['topic']} · {row['estimated_minutes']} min"):
            render_aws_lesson(row["lesson_order"], key_scope=f"aws_list_{row['lesson_order']}")
            with st.form(f"aws_form_{row['lesson_order']}"):
                progress = st.slider("Progress", 0, 100, int(row["progress_percent"] or 0), step=5)
                status = st.selectbox("Status", STATUSES, index=STATUSES.index(row["status"]))
                notes = st.text_area("Notes", value=row["notes"])
                if st.form_submit_button("Save", use_container_width=True):
                    if progress == 100:
                        status = "Completed"
                    elif progress > 0 and status == "Planned":
                        status = "In Progress"
                    save_track_progress("aws", "lesson_order", row["lesson_order"], status, progress, notes)
                    st.rerun()


# ------------------------------------------------------------------
# Full Stack
# ------------------------------------------------------------------
elif page == "Full Stack":
    lessons = sorted_numeric(read_table("fullstack"), "lesson_order")
    current = current_track_lesson("fullstack")
    backend = lessons[lessons["area"] == "Backend"]
    frontend = lessons[lessons["area"] == "Frontend"]
    st.header("Full Stack Track")
    st.caption("The complete 30-lesson curriculum: 80% backend and 20% frontend. Lessons can exceed 20 minutes and can be resumed.")
    a, b, c = st.columns(3)
    a.metric("Overall", f"{len(lessons[lessons['status'] == 'Completed'])}/{len(lessons)}")
    b.metric("Backend", f"{len(backend[backend['status'] == 'Completed'])}/{len(backend)}")
    c.metric("Frontend", f"{len(frontend[frontend['status'] == 'Completed'])}/{len(frontend)}")

    if current is not None:
        st.markdown(f"### Current: {current['topic']}")
        render_fullstack_lesson(current["lesson_order"], key_scope="fullstack_current")
        with st.form("fullstack_current_progress"):
            progress = st.slider("Progress", 0, 100, int(current["progress_percent"] or 0), step=5)
            status = st.selectbox("Status", STATUSES, index=STATUSES.index(current["status"]))
            notes = st.text_area("Notes and resume point", value=current["notes"])
            if st.form_submit_button("Save current lesson", type="primary", use_container_width=True):
                if progress == 100:
                    status = "Completed"
                elif progress > 0 and status == "Planned":
                    status = "In Progress"
                save_track_progress("fullstack", "lesson_order", current["lesson_order"], status, progress, notes)
                st.rerun()

    filter_value = st.selectbox("Filter", ["All", "Backend", "Frontend", "In Progress", "Completed"])
    if filter_value in {"Backend", "Frontend"}:
        view = lessons[lessons["area"] == filter_value]
    elif filter_value in {"In Progress", "Completed"}:
        view = lessons[lessons["status"] == filter_value]
    else:
        view = lessons

    for _, row in view.iterrows():
        icon = "✅" if row["status"] == "Completed" else ("🟡" if row["status"] == "In Progress" else "⬜")
        with st.expander(f"{icon} {row['lesson_order']}. {row['topic']} · {row['estimated_minutes']} min"):
            render_fullstack_lesson(row["lesson_order"], key_scope=f"fullstack_list_{row['lesson_order']}")
            with st.form(f"fullstack_form_{row['lesson_order']}"):
                progress = st.slider("Progress", 0, 100, int(row["progress_percent"] or 0), step=5)
                status = st.selectbox("Status", STATUSES, index=STATUSES.index(row["status"]))
                notes = st.text_area("Notes", value=row["notes"])
                if st.form_submit_button("Save", use_container_width=True):
                    if progress == 100:
                        status = "Completed"
                    elif progress > 0 and status == "Planned":
                        status = "In Progress"
                    save_track_progress("fullstack", "lesson_order", row["lesson_order"], status, progress, notes)
                    st.rerun()


# ------------------------------------------------------------------
# Career
# ------------------------------------------------------------------
elif page == "Career":
    lessons = sorted_numeric(read_table("career"), "lesson_order")
    current = current_track_lesson("career")
    st.header("Career and Interview Track")
    st.caption("Scheduled on alternate weekdays. Complete one lesson at a time.")
    if current is not None:
        st.markdown(f"### Current: {current['topic']}")
        render_career_lesson(current["lesson_order"], key_scope="career_current")
    for _, row in lessons.iterrows():
        icon = "✅" if row["status"] == "Completed" else ("🟡" if row["status"] == "In Progress" else "⬜")
        with st.expander(f"{icon} {row['lesson_order']}. {row['topic']}"):
            render_career_lesson(row["lesson_order"], key_scope=f"career_list_{row['lesson_order']}")
            with st.form(f"career_form_{row['lesson_order']}"):
                progress = st.slider("Progress", 0, 100, int(row["progress_percent"] or 0), step=5)
                status = st.selectbox("Status", STATUSES, index=STATUSES.index(row["status"]))
                notes = st.text_area("Notes", value=row["notes"])
                if st.form_submit_button("Save", use_container_width=True):
                    if progress == 100:
                        status = "Completed"
                    elif progress > 0 and status == "Planned":
                        status = "In Progress"
                    save_track_progress("career", "lesson_order", row["lesson_order"], status, progress, notes)
                    st.rerun()


# ------------------------------------------------------------------
# Projects
# ------------------------------------------------------------------
elif page == "Projects":
    projects = sorted_numeric(read_table("projects"), "project_order")
    st.header("Weekend Projects")
    st.write("Use these projects to turn weekly learning into practical portfolio work.")
    for _, row in projects.iterrows():
        icon = "✅" if row["status"] == "Completed" else ("🟡" if row["status"] == "In Progress" else "⬜")
        with st.expander(f"{icon} Project {row['project_order']}: {row['title']}"):
            st.write(row["goal"])
            st.caption(row["skills"])
            v, d = st.columns(2)
            v.link_button("Watch resource", row["video_url"], use_container_width=True)
            d.link_button("Open docs", row["docs_url"], use_container_width=True)
            with st.form(f"project_form_{row['project_order']}"):
                progress = st.slider("Progress", 0, 100, int(row["progress_percent"] or 0), step=5)
                status = st.selectbox("Status", STATUSES, index=STATUSES.index(row["status"]))
                notes = st.text_area("Notes", value=row["notes"])
                if st.form_submit_button("Save", use_container_width=True):
                    save_track_progress("projects", "project_order", row["project_order"], status, progress, notes)
                    st.rerun()
            render_resource_manager("project", row["project_order"], f"project_{row['project_order']}")


# ------------------------------------------------------------------
# Progress
# ------------------------------------------------------------------
elif page == "Progress":
    update_roadmap_counts()
    roadmap = read_table("roadmap")
    tasks = read_table("leetcode")
    aws = read_table("aws")
    fullstack = read_table("fullstack")
    career = read_table("career")
    daily = read_table("daily")

    values = [
        ("DSA topics", len(roadmap[roadmap["status"] == "Completed"]), len(roadmap)),
        ("LeetCode", len(tasks[tasks["status"] == "Completed"]), len(tasks)),
        ("AWS ML", len(aws[aws["status"] == "Completed"]), len(aws)),
        ("Full Stack", len(fullstack[fullstack["status"] == "Completed"]), len(fullstack)),
        ("Career", len(career[career["status"] == "Completed"]), len(career)),
    ]
    cols = st.columns(5)
    for col, (label, done, total) in zip(cols, values):
        col.metric(label, f"{done}/{total}")

    st.subheader("Roadmap status")
    st.dataframe(
        roadmap[["topic", "status", "days_spent", "confidence", "problems_solved", "problems_total", "weak_area"]],
        use_container_width=True,
        hide_index=True,
    )

    if not daily.empty:
        status_counts = daily.groupby("status").size().reset_index(name="count")
        st.subheader("Calendar block status")
        st.dataframe(status_counts, use_container_width=True, hide_index=True)

    st.download_button(
        "Download complete CSV backup",
        backup_bytes(),
        file_name=f"career_skill_backup_{date.today()}.zip",
        mime="application/zip",
        use_container_width=True,
    )


# ------------------------------------------------------------------
# Settings and restore
# ------------------------------------------------------------------
elif page == "Settings":
    st.header("Schedule Settings")
    settings = read_table("settings")
    cfg = settings_map()

    def parsed_time(key: str):
        return datetime.strptime(cfg[key], "%H:%M").time()

    with st.form("settings_form"):
        l1, l2 = st.columns(2)
        leetcode_start = l1.time_input("LeetCode start", parsed_time("leetcode_start"))
        leetcode_end = l2.time_input("LeetCode end", parsed_time("leetcode_end"))
        a1, a2 = st.columns(2)
        aws_start = a1.time_input("AWS ML start", parsed_time("aws_start"))
        aws_end = a2.time_input("AWS ML end", parsed_time("aws_end"))
        d1, d2 = st.columns(2)
        dinner_start = d1.time_input("Dinner + walking start", parsed_time("dinner_walk_start"))
        dinner_end = d2.time_input("Dinner + walking end", parsed_time("dinner_walk_end"))
        t1, t2 = st.columns(2)
        dsa_start = t1.time_input("Late-night DSA start", parsed_time("dsa_start"))
        dsa_end = t2.time_input("Late-night DSA end", parsed_time("dsa_end"))
        f1, f2 = st.columns(2)
        fullstack_start = f1.time_input("Full Stack start", parsed_time("fullstack_start"))
        fullstack_end = f2.time_input("Full Stack planned end", parsed_time("fullstack_end"))
        if st.form_submit_button("Save schedule", type="primary", use_container_width=True):
            updates = {
                "leetcode_start": leetcode_start.strftime("%H:%M"),
                "leetcode_end": leetcode_end.strftime("%H:%M"),
                "aws_start": aws_start.strftime("%H:%M"),
                "aws_end": aws_end.strftime("%H:%M"),
                "dinner_walk_start": dinner_start.strftime("%H:%M"),
                "dinner_walk_end": dinner_end.strftime("%H:%M"),
                "dsa_start": dsa_start.strftime("%H:%M"),
                "dsa_end": dsa_end.strftime("%H:%M"),
                "fullstack_start": fullstack_start.strftime("%H:%M"),
                "fullstack_end": fullstack_end.strftime("%H:%M"),
            }
            for key, value in updates.items():
                settings.loc[settings["key"] == key, "value"] = value
            write_table("settings", settings)
            st.success("Schedule updated. Existing generated days are unchanged; new days use the new times.")

    st.subheader("Restore a backup")
    uploaded = st.file_uploader("Upload a backup ZIP", type=["zip"])
    if uploaded and st.button("Restore backup", use_container_width=True):
        try:
            with zipfile.ZipFile(uploaded) as archive:
                allowed = {path.name for path in DATA_DIR.glob("*.csv")}
                available = set(archive.namelist())
                restored = 0
                with FileLock(str(LOCK_FILE), timeout=10):
                    for name in allowed & available:
                        (DATA_DIR / name).write_bytes(archive.read(name))
                        restored += 1
            st.success(f"Restored {restored} CSV files.")
            st.rerun()
        except zipfile.BadZipFile:
            st.error("The uploaded file is not a valid ZIP backup.")

    st.subheader("Hosting note")
    st.info(
        "This app uses local CSV files. It is reliable on your computer, a home server, Docker with a mounted data volume, "
        "or a VM with persistent storage. Streamlit Community Cloud can reset local files during redeployments, so download backups regularly."
    )
