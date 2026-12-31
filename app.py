import sqlite3
import time
from datetime import datetime, timedelta
from html import escape
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st

import monitor

st.set_page_config(page_title="NucLife | Corrosion monitoring", layout="wide")
st.html(Path(__file__).with_name("style.css"))

SENSORS = {
    "AirTemp": ("Air temperature", "°C", "#00877d", 50),
    "SolutionTemp": ("Solution temperature", "°C", "#2875b5", 100),
    "RelativeHumidity": ("Relative humidity", "%", "#5977be", None),
    "pH": ("pH", "", "#9972be", None),
    "Conductivity": ("Conductivity", "mS/cm", "#b77a23", None),
}
WINDOWS = {"15D": 1296000, "7D": 604800, "1D": 86400, "1H": 3600, "Live": 600}


@st.cache_resource
def receiver():
    return monitor.Receiver()


board = receiver()
brand, nav, source = st.columns([1.2, 2, 1.5], vertical_alignment="center")
brand.html('<div class="brand"><span class="mark"><i></i><i></i><i></i><i></i></span>NucLife</div>')
view = nav.segmented_control("Dashboard", ["IoT monitor", "Metal sheet"], default="IoT monitor",
                             label_visibility="collapsed", selection_mode="single")
mode = source.segmented_control("Data source", ["Simulation", "Arduino USB"], default="Simulation",
                                label_visibility="collapsed")
demo = mode != "Arduino USB"


def local_time(timestamp):
    return datetime.fromtimestamp(timestamp).strftime("%b %d, %H:%M:%S")


def readout(field, series):
    label, unit, color, maximum = SENSORS[field]
    value = series[-1][1] if series else None
    precision = 2 if field == "pH" else 1
    number = "—" if value is None else f"{value:.{precision}f}"
    display = f'<div class="number">{number} <span class="unit">{unit}</span></div>'
    stamp = local_time(series[-1][0]) if series else "Awaiting reading"
    with st.container(border=True, key=f"reading-{field}"):
        if maximum:
            angle = 180 * max(0, min(value or 0, maximum)) / maximum
            st.html(f"""<div class="label">{label}</div>
                <div class="gauge"><div class="arc">
                <div class="ring" style="--angle:{angle}deg;--color:{color}"></div>{display}</div>
                <div class="limits"><span>0</span><span>{maximum}</span></div>
                <div class="note">{stamp}</div></div>""")
        else:
            st.html(f"""<div class="readout"><div class="label">{label}</div>
                {display}<div class="note">{stamp}</div></div>""")


def chart(series, color, unit, height, key, markers=False):
    dates = [datetime.fromtimestamp(t) for t, _ in series]
    values = [v for _, v in series]
    fig = go.Figure(go.Scatter(
        x=dates, y=values, mode="lines+markers" if markers or len(values) == 1 else "lines",
        line={"color": color, "width": 2}, marker={"size": 6},
        hovertemplate="%{x|%b %d, %H:%M:%S}<br>%{y:.3f} " + unit + "<extra></extra>",
    ))
    fig.update_layout(height=height, margin=dict(l=36, r=10, t=6, b=22),
                      paper_bgcolor="white", plot_bgcolor="white",
                      font=dict(size=11, color="#60767e"), showlegend=False)
    tick_format = "%H:%M" if dates[-1] - dates[0] < timedelta(days=1) else "%b %d"
    fig.update_xaxes(showgrid=False, nticks=4, fixedrange=True, automargin=True, tickformat=tick_format)
    fig.update_yaxes(gridcolor="#e8eff1", zeroline=False, nticks=4, fixedrange=True, automargin=True)
    st.plotly_chart(fig, key=key, theme=None, config={"displayModeBar": False})


def trend(field, series, now):
    label, unit, color, _ = SENSORS[field]
    with st.container(border=True, key=f"chart-{field}"):
        st.html(f'<div class="label">{label} <span class="unit">{unit}</span></div>')
        window = st.segmented_control(label, list(WINDOWS), default="Live", key=field,
                                      label_visibility="collapsed")
        points = [(t, value) for t, value in series if t >= now - WINDOWS[window or "Live"]]
        if points:
            chart(points, color, unit, 90, f"trend-{field}")
        else:
            st.html('<div class="note" style="height:90px;display:grid;place-items:center">'
                    'No readings in this period</div>')


@st.fragment(run_every=5)
def instruments():
    now = time.time()
    if demo:
        status = "Simulated readings"
        details = "Synthetic sensor data · Live shows the last 10 minutes"
        if board.port:
            details += f" · USB logging continues on {board.port}"
    else:
        status = board.status
        if board.port and board.last and now - board.last > 30:
            status = "No recent readings"
        details = f"{board.port or 'USB'} · {board.count} packets · {board.rejected} rejected"
        if board.last:
            details += f" · Last packet {local_time(board.last)}"
    st.html(f'<div class="status"><span class="badge {"demo" if demo else ""}">'
            f'{escape(status)}</span>{details}</div>')
    if not demo:
        port_col, action, refresh = st.columns([4, 1, 1], vertical_alignment="bottom")
        if board.port:
            if action.button("Disconnect", width="stretch"):
                board.disconnect()
                st.rerun()
        else:
            available = monitor.ports()
            port = port_col.selectbox("Serial port", list(available), format_func=available.get,
                                      index=None, placeholder="Select a USB serial port")
            if action.button("Connect", disabled=not port, type="primary", width="stretch"):
                board.connect(port)
                st.rerun()
            if refresh.button("Rescan", width="stretch"):
                st.rerun()
            if not available:
                st.caption("Plug in your board with a data cable, close Serial Monitor and rescan.")
    rows = monitor.history(demo, now)
    series = {name: [(row[0], row[i]) for row in rows if row[i] is not None]
              for i, name in enumerate(monitor.FIELDS, start=2)}
    small, gauges, left, right = st.columns([1.05, 1.55, 1.9, 1.9], vertical_alignment="center")
    with small:
        for field in ("RelativeHumidity", "pH", "Conductivity"):
            readout(field, series[field])
    with gauges:
        for field in ("AirTemp", "SolutionTemp"):
            readout(field, series[field])
    with left:
        for field in ("AirTemp", "SolutionTemp", "pH"):
            trend(field, series[field], now)
    with right:
        for field in ("RelativeHumidity", "Conductivity"):
            trend(field, series[field], now)


def metal():
    st.html('<div class="status"><span class="badge demo">Simulation · practice measurements</span></div>'
            if demo else '<div class="status"><span class="badge">Experiment · manual measurements</span></div>')
    rows = monitor.thickness_history(demo)
    entry, report = st.columns([1, 2.3], gap="large")
    with entry:
        with st.form("measurement", clear_on_submit=True):
            st.subheader("Record thickness")
            sheet = st.text_input("Sheet ID", max_chars=60)
            point = st.text_input("Measurement point", placeholder="e.g. A1", max_chars=60)
            mm = st.number_input("Thickness (mm)", min_value=0.001, value=None, step=0.001, format="%.3f")
            date = st.date_input("Measurement date", max_value=datetime.now().date())
            clock = st.time_input("Local time", step=60)
            submit = st.form_submit_button("Save measurement", type="primary", width="stretch")
        if submit:
            recorded = datetime.combine(date, clock).timestamp()
            if not sheet.strip() or not point.strip() or mm is None or recorded > time.time():
                st.error("Enter a sheet, a point, a thickness and a valid measurement time.")
            else:
                try:
                    with monitor.database(demo) as db:
                        db.execute("INSERT INTO thickness VALUES (?,?,?,?)",
                                   (sheet.strip(), point.strip(), recorded, mm))
                except sqlite3.IntegrityError:
                    st.error("A reading already exists at that point and time.")
                else:
                    st.session_state[f"point-{demo}"] = (sheet.strip(), point.strip())
                    st.rerun()
    with report:
        if not rows:
            st.info("Record the starting thickness at a marked point. Add a later reading at the same point to calculate loss.")
            return
        positions = list(dict.fromkeys((row[0], row[1]) for row in rows))
        selected = st.selectbox("Sheet and point", positions, format_func=lambda p: f"{p[0]} · {p[1]}",
                                key=f"point-{demo}")
        readings = [(t, value) for sheet, point, t, value in rows if (sheet, point) == selected]
        first, baseline = readings[0]
        last, current = readings[-1]
        loss = baseline - current
        elapsed = (last - first) / 86400
        values = st.columns(4)
        values[0].metric("Thickness", f"{current:.3f} mm")
        values[1].metric("Loss", f"{loss:.3f} mm" if elapsed else "—")
        values[2].metric("Loss (%)", f"{loss / baseline:.2%}" if elapsed else "—")
        values[3].metric("Rate (mm/yr)", f"{loss * 365.25 / elapsed:.3f}" if elapsed and loss > 0 else "—")
        with st.container(border=True):
            st.markdown("**Thickness over time**")
            chart(readings, "#007d79", "mm", 260, "thickness", markers=True)
            st.caption(f"Baseline {baseline:.3f} mm · {elapsed:.2f} days elapsed · "
                       "Annualized loss assumes a constant rate. Check gauge uncertainty before interpreting small changes.")
        if elapsed and loss < 0:
            st.warning("Thickness increased. Check the measurement point and instrument repeatability.")
        st.dataframe([{"Local time": datetime.fromtimestamp(t), "Thickness (mm)": value,
                       "Loss (mm)": round(baseline - value, 3)} for t, value in reversed(readings)],
                     hide_index=True, height=220)


if view == "Metal sheet":
    metal()
else:
    instruments()

