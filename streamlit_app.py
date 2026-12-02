import os

import requests
import streamlit as st


API_URL = os.getenv(
    "RELEASE_API_URL",
    "http://localhost:8000",
)

st.set_page_config(
    page_title="Intelligent Release Advisor",
    page_icon="🚀",
    layout="wide",
)

st.title("Intelligent Software Release Advisor")

st.caption(
    "LangGraph | LangSmith | Policy-driven Agentic AI"
)

try:

    response = requests.get(
        f"{API_URL}/api/releases",
        timeout=10,
    )

    response.raise_for_status()
    releases = response.json()

except requests.RequestException as exc:

    st.error(f"API unavailable: {exc}")
    st.stop()


if not releases:
    st.warning("No releases available.")
    st.stop()


release_map = {
    item["release_id"]: item
    for item in releases
}


release_id = st.sidebar.selectbox(
    "Select release",
    options=list(release_map),
    format_func=lambda key: (
        f"{key} — "
        f"{release_map[key]['service_name']}"
    ),
)

selected = release_map[release_id]

st.sidebar.write("Version:", selected["version"])

if st.sidebar.button(
    "Assess Release",
    type="primary",
    use_container_width=True,
):

    st.session_state.pop("assessment", None)

    with st.spinner("Running release assessment..."):

        try:

            response = requests.post(
                f"{API_URL}/api/releases/"
                f"{release_id}/assess",
                timeout=180,
            )

            response.raise_for_status()

            st.session_state["assessment"] = (
                response.json()
            )

        except requests.RequestException as exc:

            st.error(f"Assessment failed: {exc}")


result = st.session_state.get("assessment")

if not result or result["release_id"] != release_id:

    st.info("Select a release and run an assessment.")
    st.stop()


metrics = result["metrics"]

cols = st.columns(4)

cols[0].metric(
    "Duration",
    f"{metrics['duration_seconds']}s",
)

cols[1].metric(
    "Specialist executions",
    metrics["specialist_executions"],
)

cols[2].metric(
    "Reflection attempts",
    metrics["reflection_attempts"],
)

cols[3].metric(
    "Validation",
    "PASSED" if metrics["validation_passed"]
    else "FAILED",
)


if not result["completed"]:

    st.error("Assessment withheld. Manual review required.")

    for error in result["errors"]:
        st.write(error)

    st.stop()


report = result["report"]
decision = report["recommendation"]

st.divider()

if decision == "GO":
    st.success("GO — Subject to human review")

elif decision == "CONDITIONAL_GO":
    st.warning("CONDITIONAL GO — Conditions outstanding")

else:
    st.error("NO GO — Release blocked")


cols = st.columns(3)

cols[0].metric("Risk", report["risk_level"])
cols[1].metric("Blockers", len(report["blockers"]))
cols[2].metric("Conditions", len(report["conditions"]))

st.subheader("Executive Summary")
st.write(report["executive_summary"])


blockers, conditions, actions, positives = st.tabs([
    "Blockers",
    "Conditions",
    "Required Actions",
    "Positive Findings",
])


def display_findings(findings):

    if not findings:
        st.info("No findings.")
        return

    for item in findings:

        with st.expander(
            f"{item['policy_id']} — {item['title']}"
        ):

            st.write(item["description"])
            st.write("Risk:", item["risk_level"])
            st.write(
                "Evidence:",
                ", ".join(item["evidence_ids"]),
            )
            st.write(
                "Recommended action:",
                item["recommended_action"],
            )


with blockers:
    display_findings(report["blockers"])

with conditions:
    display_findings(report["conditions"])

with actions:

    for action in report["required_actions"]:
        st.markdown(f"- {action}")

with positives:

    for finding in report["positive_findings"]:
        st.markdown(f"- {finding}")


st.divider()

st.caption(
    "Advisory assessment only. Human approval is required."
)

st.download_button(
    "Download Assessment",
    data=response_json if False else __import__("json").dumps(
        report, indent=2
    ),
    file_name=f"{release_id}-assessment.json",
    mime="application/json",
)