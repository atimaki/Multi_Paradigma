"""Independently runnable Streamlit application."""

from datetime import UTC, datetime, time, timedelta
import os

import streamlit as st

from frontend.api_client import BackendClient

st.set_page_config(page_title="Tárgyaló-foglaló", page_icon="📅", layout="wide")
st.title("Tárgyaló-foglaló")
st.caption("A felület kizárólag a saját FastAPI szolgáltatáson keresztül kezeli az adatokat.")

client = BackendClient(os.getenv("BACKEND_URL", "http://127.0.0.1:8000"))

try:
    all_reservations = client.get("/reservations")
    statistics = client.get("/statistics")
except RuntimeError as exc:
    st.error(str(exc))
    st.stop()

with st.sidebar:
    st.header("Új foglalás")
    with st.form("new-reservation"):
        room = st.selectbox("Tárgyaló", ["Aqua", "Amber", "Jade"])
        title = st.text_input("Megnevezés", max_chars=120)
        owner = st.text_input("Szervező", max_chars=80)
        date = st.date_input("Dátum", datetime.now(UTC).date() + timedelta(days=1))
        start_time = st.time_input("Kezdés", time(9, 0))
        end_time = st.time_input("Befejezés", time(10, 0))
        submitted = st.form_submit_button("Foglalás", use_container_width=True)
    if submitted:
        starts_at = datetime.combine(date, start_time, UTC)
        ends_at = datetime.combine(date, end_time, UTC)
        try:
            client.post(
                "/reservations",
                json={
                    "room": room,
                    "title": title,
                    "owner": owner,
                    "starts_at": starts_at.isoformat(),
                    "ends_at": ends_at.isoformat(),
                },
            )
            st.success("A foglalás sikeresen létrejött.")
            st.rerun()
        except RuntimeError as exc:
            st.error(str(exc))

metric1, metric2 = st.columns(2)
metric1.metric("Foglalások", statistics["total"])
metric2.metric("Összes foglalt idő", f"{statistics['total_hours']} óra")

st.subheader("Foglalások")
selected_room = st.selectbox(
    "Tárgyaló szűrő", ["Összes", "Aqua", "Amber", "Jade"]
)
visible = [
    reservation
    for reservation in all_reservations
    if selected_room == "Összes" or reservation["room"] == selected_room
]
if visible:
    st.dataframe(
        visible,
        column_config={"starts_at": st.column_config.DatetimeColumn("Kezdés")},
        hide_index=True,
        use_container_width=True,
    )
else:
    st.info("Nincs megjeleníthető foglalás ehhez a szűrőhöz.")

st.subheader("Foglalások tárgyalónként")
if statistics["by_room"]:
    st.bar_chart(statistics["by_room"], horizontal=True)
else:
    st.info("A diagramhoz még nincs adat.")

