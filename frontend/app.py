
import hashlib
from datetime import time
from zoneinfo import available_timezones

import streamlit as st

from api_client import JobHunterAPI, APIError
from session_manager import initialize_session


st.set_page_config(
    page_title="Multi-Agent Job Hunter",
    page_icon="🎯",
    layout="wide",
)


# ==================================================
# SESSION MANAGEMENT
# ==================================================

defaults = {
    "session_token": None,
    "user_data": None,
    "search_results": None,
    "telegram_link": None,
    "processed_cv_hash": None,
    "failed_cv_hash": None,
    "cv_error": None,
    "preferences_initialized": False,
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


def get_api():
    return JobHunterAPI(
        st.session_state.session_token
    )


def refresh_user():
    st.session_state.user_data = (
        get_api().get_user_data()
    )
    return st.session_state.user_data


def clean_lines(value):
    return list(dict.fromkeys(
        line.strip()
        for line in value.splitlines()
        if line.strip()
    ))


def show_error(exc):
    st.error(str(exc))

try:
    if (
        not st.session_state.get("session_token")
        or st.session_state.get("user_data") is None
    ):
        token, user_data = initialize_session()
        st.session_state.session_token = token
        st.session_state.user_data = user_data

except (APIError, KeyError) as exc:
    st.error(f"Application initialization failed: {exc}")
    st.stop()

if not isinstance(st.session_state.user_data, dict):
    st.error("Session initialization did not return user data.")
    st.stop()




# ==================================================
# SIDEBAR
# ==================================================

with st.sidebar:

    st.title("🎯 Job Hunter")

    st.caption(
        "Multi-Agent AI Job Discovery"
    )

    st.divider()

    page = st.radio(
        "Navigation",
        ["Job Hunter", "Automation"],
        label_visibility="collapsed",
    )

    st.divider()

    user = st.session_state.user_data or {}

    st.caption("ACCOUNT STATUS")

    st.write(
        "✅ CV processed"
        if user.get("candidate_profile")
        else "⚪ CV not uploaded"
    )

    st.write(
        "✅ Preferences saved"
        if user.get("job_preferences")
        else "⚪ Preferences not saved"
    )

    st.write(
        "✅ Telegram connected"
        if (user.get("telegram") or {}).get("connected")
        else "⚪ Telegram not connected"
    )

    st.write(
        "🟢 Automation enabled"
        if (user.get("schedule") or {}).get("is_active")
        else "⚪ Automation paused"
    )

    if st.button(
        "Refresh account",
        use_container_width=True,
    ):
        try:
            refresh_user()
            st.rerun()
        except APIError as exc:
            show_error(exc)

    st.divider()

    st.caption(
        "Powered by n8n, AI Agents and Himalayas"
    )


# ==================================================
# PROFILE DISPLAY
# ==================================================

def render_profile(profile):

    st.markdown(
        f"### {profile.get('full_name') or 'Candidate'}"
    )

    st.write(
        profile.get("professional_title")
        or "Professional profile"
    )

    st.caption(
        profile.get("current_location")
        or "Location not specified"
    )

    col1, col2, col3 = st.columns(3)

    experience = profile.get("years_of_experience")

    col1.metric(
        "Years of experience",
        experience if experience is not None else "N/A",
    )

    col2.metric(
        "Technical skills",
        len(profile.get("technical_skills") or []),
    )

    col3.metric(
        "Languages",
        len(profile.get("languages") or []),
    )

    st.markdown("**Professional summary**")

    st.write(
        profile.get("professional_summary")
        or "Not available"
    )

    skills = profile.get("technical_skills") or []

    if skills:

        st.markdown("**Technical skills**")

        st.dataframe(
            skills,
            use_container_width=True,
            hide_index=True,
        )

    experiences = (
        profile.get("professional_experience") or []
    )

    if experiences:

        st.markdown("**Professional experience**")

        for item in experiences:

            st.markdown(
                f"**{item.get('job_title') or 'Position'}**"
                f" — {item.get('company') or ''}"
            )

            st.caption(
                f"{item.get('start_date') or '?'}"
                f" — {item.get('end_date') or 'Present'}"
            )

            for responsibility in (
                item.get("responsibilities") or []
            ):
                st.write(f"• {responsibility}")

    education = profile.get("education") or []

    if education:

        st.markdown("**Education**")

        for item in education:

            st.write(
                f"{item.get('degree') or 'Degree'}"
                f" — {item.get('institution') or ''}"
            )

    st.markdown("**Suggested job titles**")

    for role in profile.get("suggested_job_titles") or []:
        st.write(f"• {role}")


# ==================================================
# PREFERENCES STATE
# ==================================================

def initialize_preferences(profile, preferences):

    if st.session_state.preferences_initialized:
        return

    suggested_roles = (
        profile.get("suggested_job_titles") or []
    )

    values = {
        "pref_roles": "\n".join(
            preferences.get(
                "target_roles",
                suggested_roles[:5],
            )
        ),
        "pref_regions": "\n".join(
            preferences.get(
                "target_regions",
                ["Europe"],
            )
        ),
        "pref_work_modes": preferences.get(
            "work_modes",
            ["remote", "hybrid", "onsite"],
        ),
        "pref_employment": preferences.get(
            "employment_types",
            ["full-time"],
        ),
        "pref_seniority": preferences.get(
            "seniority",
            ["junior", "mid-level"],
        ),
        "pref_salary": int(
            preferences.get("minimum_salary") or 0
        ),
        "pref_currency": preferences.get(
            "salary_currency",
            "EUR",
        ),
        "pref_sponsorship": {
            None: "Not specified",
            True: "Yes, required",
            False: "No, not required",
        }.get(
            preferences.get("requires_visa_sponsorship"),
            "Not specified",
        ),
        "pref_excluded": "\n".join(
            preferences.get(
                "excluded_keywords",
                ["internship", "unpaid"],
            )
        ),
    }

    for key, value in values.items():
        if key not in st.session_state:
            st.session_state[key] = value

    st.session_state.preferences_initialized = True


# ==================================================
# JOB CARD
# ==================================================

def render_job(entry):

    job = entry.get("job") or {}
    evidence = entry.get("evidence") or {}

    score = entry.get("compatibility_score")
    eligibility = (
        entry.get("eligibility_status") or "UNKNOWN"
    )

    with st.container(border=True):

        st.subheader(
            job.get("title") or "Job opportunity"
        )

        st.caption(
            job.get("company")
            or "Company not specified"
        )

        locations = job.get(
            "location_restrictions"
        ) or []

        if locations:
            st.write(
                "📍 " + ", ".join(map(str, locations))
            )

        col1, col2 = st.columns(2)

        col1.metric(
            "Compatibility",
            f"{score}%" if score is not None else "N/A",
        )

        col2.metric(
            "Eligibility",
            eligibility,
        )

        if score is not None:
            st.progress(
                max(0.0, min(float(score) / 100, 1.0))
            )

        if evidence.get("summary"):
            st.write(evidence["summary"])

        with st.expander("Why this result?"):

            sections = [
                (
                    "matched_requirements",
                    "Matched requirements",
                ),
                (
                    "missing_requirements",
                    "Missing requirements",
                ),
                (
                    "concerns",
                    "Concerns",
                ),
                (
                    "unknown_information",
                    "Unknown information",
                ),
            ]

            for key, title in sections:

                items = evidence.get(key) or []

                if items:

                    st.markdown(f"**{title}**")

                    for item in items:
                        st.write(f"• {item}")

            criteria = entry.get(
                "eligibility_criteria"
            ) or {}

            if criteria:
                st.markdown("**Eligibility assessment**")
                st.json(criteria)

        url = job.get("application_url")

        if (
            isinstance(url, str)
            and url.startswith(("https://", "http://"))
        ):
            st.link_button(
                "View job opportunity",
                url,
            )


# ==================================================
# SEARCH RESULTS
# ==================================================

def render_results(results):

    execution = results.get("selected_execution")

    if not execution:
        st.info(
            "Your job matches will appear here "
            "after your first search."
        )
        return

    statistics = execution.get("statistics") or {}

    st.caption(
        f"Search status: {execution.get('status')}"
    )

    cols = st.columns(4)

    cols[0].metric(
        "Evaluated",
        statistics.get("total_processed", 0),
    )

    cols[1].metric(
        "Recommended",
        statistics.get("total_recommended", 0),
    )

    cols[2].metric(
        "Uncertain",
        statistics.get("total_uncertain", 0),
    )

    cols[3].metric(
        "Ineligible",
        statistics.get("total_ineligible", 0),
    )

    if (
        execution.get("status") == "COMPLETED"
        and not results.get("recommended_jobs")
    ):
        st.info(
            "No jobs met all mandatory eligibility "
            "requirements and the compatibility threshold "
            "in this search. Review the other categories "
            "for more details."
        )

    categories = [
        ("Recommended", "recommended_jobs"),
        ("Additional eligible", "additional_eligible_jobs"),
        ("Uncertain", "uncertain_jobs"),
        ("Ineligible", "ineligible_jobs"),
        ("Excluded", "excluded_jobs"),
    ]

    tabs = st.tabs([
        f"{label} ({len(results.get(key) or [])})"
        for label, key in categories
    ])

    for tab, (label, key) in zip(tabs, categories):

        with tab:

            jobs = results.get(key) or []

            if not jobs:
                st.caption(f"No {label.lower()} jobs.")

            for entry in jobs:
                render_job(entry)


# ==================================================
# PAGE 1: JOB HUNTER
# ==================================================

if page == "Job Hunter":

    st.title("Find your next opportunity")

    st.caption(
        "Upload your CV, define your preferences "
        "and let our AI agents find relevant jobs."
    )

    # --------------------------------------------------
    # STEP 1: CV UPLOAD
    # --------------------------------------------------

    st.header("1. Upload your CV")

    uploaded_file = st.file_uploader(
        "Upload a PDF CV",
        type=["pdf"],
        key="cv_upload",
        help="Maximum file size: 5 MB",
    )

    cv_ready = bool(
        st.session_state.user_data.get(
            "candidate_profile"
        )
    )

    if uploaded_file is not None:

        content = uploaded_file.getvalue()

        file_hash = hashlib.sha256(
            content
        ).hexdigest()

        if uploaded_file.size > 5 * 1024 * 1024:

            st.error("Maximum CV size is 5 MB.")
            cv_ready = False

        elif file_hash != (
            st.session_state.processed_cv_hash
        ):

            cv_ready = False

            retry = False

            if (
                st.session_state.failed_cv_hash
                == file_hash
            ):
                st.error(
                    st.session_state.cv_error
                    or "CV processing failed."
                )

                retry = st.button(
                    "Retry CV processing"
                )

            if (
                st.session_state.failed_cv_hash
                != file_hash
                or retry
            ):

                with st.status(
                    "Processing your CV...",
                    expanded=True,
                ) as status:

                    try:

                        st.write(
                            "Uploading your CV to the backend..."
                        )

                        st.write(
                            "Extracting your professional "
                            "experience and technical skills..."
                        )

                        get_api().upload_cv(
                            uploaded_file.name,
                            content,
                        )

                        refresh_user()

                        if not st.session_state.user_data.get(
                            "candidate_profile"
                        ):
                            raise APIError(
                                "No candidate profile was returned."
                            )

                        st.session_state.processed_cv_hash = (
                            file_hash
                        )

                        st.session_state.failed_cv_hash = None
                        st.session_state.cv_error = None

                        cv_ready = True

                        status.update(
                            label="CV processed successfully",
                            state="complete",
                            expanded=False,
                        )

                    except APIError as exc:

                        st.session_state.failed_cv_hash = (
                            file_hash
                        )

                        st.session_state.cv_error = str(exc)

                        status.update(
                            label="CV processing failed",
                            state="error",
                        )

                        st.error(str(exc))

        else:

            cv_ready = True

    user = st.session_state.user_data or {}

    profile = user.get("candidate_profile") or {}
    preferences = user.get("job_preferences") or {}

    if cv_ready and profile:

        st.success("Your professional profile is ready.")

        with st.expander(
            "View extracted professional profile"
        ):
            render_profile(profile)

    elif uploaded_file is None:

        st.info(
            "Upload your CV to enable job searching."
        )

    # --------------------------------------------------
    # STEP 2: JOB PREFERENCES
    # --------------------------------------------------

    st.divider()

    st.header("2. Job preferences")

    initialize_preferences(
        profile,
        preferences,
    )

    col1, col2 = st.columns(2)

    with col1:

        st.text_area(
            "Target job titles",
            key="pref_roles",
            placeholder="AI Engineer\nLLM Engineer",
            help="One job title per line, maximum 5.",
            height=120,
        )

    with col2:

        st.text_area(
            "Target regions or countries",
            key="pref_regions",
            placeholder="Europe\nGermany",
            help="One region or country per line.",
            height=120,
        )

    col1, col2 = st.columns(2)

    with col1:

        st.multiselect(
            "Work modes",
            ["remote", "hybrid", "onsite"],
            key="pref_work_modes",
        )

    with col2:

        st.multiselect(
            "Seniority",
            [
                "entry-level",
                "junior",
                "mid-level",
                "senior",
                "lead",
                "executive",
            ],
            key="pref_seniority",
        )

    with st.expander("Advanced preferences"):

        st.multiselect(
            "Employment types",
            [
                "full-time",
                "part-time",
                "contract",
                "freelance",
                "internship",
            ],
            key="pref_employment",
        )

        col1, col2 = st.columns(2)

        with col1:

            st.number_input(
                "Minimum annual salary",
                min_value=0,
                step=1000,
                key="pref_salary",
                help="0 means no minimum salary.",
            )

        with col2:

            st.selectbox(
                "Currency",
                ["EUR", "USD", "GBP", "CAD", "TRY"],
                key="pref_currency",
            )

        st.selectbox(
            "Do you require visa sponsorship?",
            [
                "Not specified",
                "Yes, required",
                "No, not required",
            ],
            key="pref_sponsorship",
        )

        st.text_area(
            "Excluded keywords",
            key="pref_excluded",
            help="One keyword per line.",
        )

    roles = clean_lines(
        st.session_state.pref_roles
    )

    regions = clean_lines(
        st.session_state.pref_regions
    )

    valid_preferences = (
        1 <= len(roles) <= 5
        and len(regions) > 0
    )

    if not cv_ready:

        st.caption(
            "Job search will be enabled once "
            "your CV is processed successfully."
        )

    elif not valid_preferences:

        st.caption(
            "Enter 1–5 job titles and at least "
            "one target region."
        )

    # --------------------------------------------------
    # STEP 3: SEARCH
    # --------------------------------------------------

    search_clicked = st.button(
        "🔍 Find matching jobs",
        type="primary",
        use_container_width=True,
        disabled=not (
            cv_ready and valid_preferences
        ),
    )

    if search_clicked:

        sponsorship_mapping = {
            "Not specified": None,
            "Yes, required": True,
            "No, not required": False,
        }

        payload = {
            "target_roles": roles,
            "target_regions": regions,
            "work_modes":
                st.session_state.pref_work_modes,
            "employment_types":
                st.session_state.pref_employment,
            "seniority":
                st.session_state.pref_seniority,
            "minimum_salary":
                st.session_state.pref_salary or None,
            "salary_currency":
                st.session_state.pref_currency,
            "requires_visa_sponsorship":
                sponsorship_mapping[
                    st.session_state.pref_sponsorship
                ],
            "excluded_keywords": clean_lines(
                st.session_state.pref_excluded
            ),
        }

        with st.status(
            "Searching for matching jobs...",
            expanded=True,
        ) as status:

            try:

                st.write("Saving your preferences...")

                get_api().save_preferences(payload)

                refresh_user()

                st.write(
                    "Running job discovery and AI evaluation. "
                    "This may take a minute or two..."
                )

                search_response = get_api().search_jobs()

                execution_id = search_response.get(
                    "execution_id"
                )

                st.write("Retrieving search results...")

                st.session_state.search_results = (
                    get_api().get_results(execution_id)
                )

                status.update(
                    label="Job search completed",
                    state="complete",
                    expanded=False,
                )

            except APIError as exc:

                status.update(
                    label="Search request failed",
                    state="error",
                )

                st.error(str(exc))

                st.caption(
                    "Check search history before retrying "
                    "because the backend may still be running."
                )

    # --------------------------------------------------
    # RESULTS AND HISTORY
    # --------------------------------------------------

    st.divider()

    heading, refresh_col = st.columns([4, 1])

    heading.header("3. Search results")

    refresh_clicked = refresh_col.button(
        "Refresh results",
        use_container_width=True,
    )

    if (
        st.session_state.search_results is None
        or refresh_clicked
    ):

        try:

            st.session_state.search_results = (
                get_api().get_results()
            )

        except APIError as exc:
            show_error(exc)

    results = st.session_state.search_results or {}

    history = results.get("history") or []

    if history:

        with st.expander("Search history"):

            executions = {
                item["execution_id"]: item
                for item in history
            }

            execution_ids = list(executions)

            current_execution = (
                results.get("selected_execution") or {}
            ).get("execution_id")

            def history_label(execution_id):

                item = executions[execution_id]

                return (
                    f"{item.get('started_at', '')[:19]}"
                    f" | {item.get('trigger_type', '')}"
                    f" | {item.get('status', '')}"
                )

            selected_id = st.selectbox(
                "Previous searches",
                execution_ids,
                index=(
                    execution_ids.index(current_execution)
                    if current_execution in execution_ids
                    else 0
                ),
                format_func=history_label,
            )

            if st.button("Load selected search"):

                try:

                    st.session_state.search_results = (
                        get_api().get_results(selected_id)
                    )

                    st.rerun()

                except APIError as exc:
                    show_error(exc)

    render_results(
        st.session_state.search_results or {}
    )


# ==================================================
# PAGE 2: AUTOMATION
# ==================================================

elif page == "Automation":

    st.title("Automate your job search")

    st.caption(
        "Receive personalized job recommendations "
        "automatically through Telegram."
    )

    user = st.session_state.user_data or {}

    telegram = user.get("telegram") or {}
    schedule = user.get("schedule") or {}

    # --------------------------------------------------
    # TELEGRAM CONNECTION
    # --------------------------------------------------

    st.header("Telegram connection")

    if telegram.get("connected"):

        st.success(
            f"Connected to Telegram "
            f"@{telegram.get('username') or 'user'}"
        )

    else:

        st.info(
            "Connect Telegram to receive "
            "automatic job recommendations."
        )

        if st.button(
            "Generate Telegram connection link",
            type="primary",
        ):

            try:

                st.session_state.telegram_link = (
                    get_api().connect_telegram()
                )

            except APIError as exc:
                show_error(exc)

        link = st.session_state.telegram_link

        if link:

            st.link_button(
                "Open Telegram Bot",
                link["connection_url"],
            )

            st.caption(
                "Press Start in Telegram. "
                "Your connection link expires in 15 minutes."
            )

        if st.button("Check connection"):

            try:

                with st.spinner("Checking Telegram connection..."):
                    updated_user = refresh_user()

                updated_telegram = (
                    updated_user.get("telegram") or {}
                )

                if updated_telegram.get("connected"):

                    st.session_state.telegram_link = None
                    st.rerun()

                else:

                    st.warning(
                        "Telegram is not connected yet. "
                        "Please complete the connection in Telegram "
                        "and try again."
                    )

            except APIError as exc:
                st.error(f"Connection check failed: {exc}")

    # --------------------------------------------------
    # SCHEDULE CONFIGURATION
    # --------------------------------------------------

    st.divider()

    st.header("Search schedule")

    prerequisites_ready = bool(
        user.get("candidate_profile")
        and user.get("job_preferences")
        and telegram.get("connected")
    )

    if not prerequisites_ready:

        st.warning(
            "Complete your CV, save job preferences "
            "and connect Telegram before enabling automation."
        )

    timezones = sorted(
        available_timezones() | {"UTC"}
    )

    saved_timezone = schedule.get(
        "timezone",
        "UTC",
    )

    day_names = {
        1: "Monday",
        2: "Tuesday",
        3: "Wednesday",
        4: "Thursday",
        5: "Friday",
        6: "Saturday",
        7: "Sunday",
    }

    with st.form("schedule_form"):

        col1, col2 = st.columns(2)

        with col1:

            timezone = st.selectbox(
                "Timezone",
                timezones,
                index=(
                    timezones.index(saved_timezone)
                    if saved_timezone in timezones
                    else timezones.index("UTC")
                ),
            )

        with col2:

            saved_time = (
                schedule.get("delivery_time")
                or "09:00"
            )

            delivery_time = st.time_input(
                "Delivery time",
                value=time.fromisoformat(saved_time),
            )

        active_days = st.multiselect(
            "Active days",
            list(day_names),
            default=schedule.get(
                "active_days",
                [1, 2, 3, 4, 5],
            ),
            format_func=lambda day: day_names[day],
        )

        is_active = st.toggle(
            "Enable automatic job searches",
            value=(
                schedule.get("is_active", False)
                and prerequisites_ready
            ),
            disabled=not prerequisites_ready,
        )

        submitted = st.form_submit_button(
            "Save schedule",
            type="primary",
        )

    if submitted:

        if not active_days:

            st.error("Select at least one active day.")

        else:

            payload = {
                "timezone": timezone,
                "delivery_time": delivery_time.strftime(
                    "%H:%M"
                ),
                "active_days": active_days,
                "is_active": is_active,
            }

            try:

                get_api().save_schedule(payload)

                refresh_user()

                st.success(
                    "Schedule saved successfully."
                )

                st.rerun()

            except APIError as exc:
                show_error(exc)

    if schedule:

        st.divider()

        col1, col2 = st.columns(2)

        col1.metric(
            "Automation",
            "Enabled"
            if schedule.get("is_active")
            else "Paused",
        )

        col2.metric(
            "Active days",
            len(schedule.get("active_days") or []),
        )

        st.write(
            "**Next scheduled search:**",
            schedule.get("next_run_at")
            or "Not scheduled",
        )

        st.write(
            "**Last automated search:**",
            schedule.get("last_run_at")
            or "Never",
        )

    st.caption(
        "Automatic delivery requires the backend "
        "scheduler to be running."
    )
