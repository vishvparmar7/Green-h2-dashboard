import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import os
import glob
from datetime import datetime, timedelta
import python_core as core

# --- PAGE CONFIG ---
st.set_page_config(
    page_title="Solar-Wind Green Hydrogen Chain Analysis",
    page_icon="💧",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --- CUSTOM CSS ---
st.markdown("""
<style>
    .main {
        background-color: #ffffff;
    }
    .stMetric {
        background-color: #f8f9fa;
        padding: 15px;
        border-radius: 5px;
        border-left: 5px solid #003366;
    }
    h1, h2, h3 {
        color: #003366;
    }
    .stButton>button {
        width: 100%;
        border-radius: 5px;
        height: 3em;
        background-color: #003366;
        color: white;
    }
    .stTabs [data-baseweb="tab-list"] {
        gap: 24px;
    }
    .stTabs [data-baseweb="tab"] {
        height: 50px;
        white-space: pre-wrap;
        background-color: #f8f9fa;
        border-radius: 4px 4px 0px 0px;
        gap: 1px;
        padding-top: 10px;
        padding-bottom: 10px;
    }
    .stTabs [aria-selected="true"] {
        background-color: #e9ecef;
        border-bottom: 3px solid #003366;
    }
    footer {visibility: hidden;}
    #MainMenu {visibility: hidden;}
</style>
""", unsafe_allow_html=True)

# --- SITE METADATA ---
SITE_METADATA = {
    "gujarat": {"name": "Gujarat", "country": "India", "lat": 23.2156, "lon": 72.6369},
    "rajasthan": {"name": "Rajasthan", "country": "India", "lat": 26.9124, "lon": 75.7873},
    "tamilnadu": {"name": "Tamil Nadu", "country": "India", "lat": 11.1271, "lon": 78.6569},
    "global_1": {"name": "Atacama Desert", "country": "Chile", "lat": -23.8634, "lon": -69.1328},
}

# --- DATA LOADING ---
@st.cache_data
def get_available_sites():
    data_dir = "data"
    if not os.path.exists(data_dir):
        return {}
    files = glob.glob(os.path.join(data_dir, "*.csv"))
    sites = {}
    for f in files:
        base = os.path.basename(f)
        parts = base.replace(".csv", "").split("_")
        if len(parts) >= 2:
            site_key = "_".join(parts[:-1])
            tech = parts[-1]
            if site_key not in sites:
                sites[site_key] = []
            sites[site_key].append(tech)
    return sites

@st.cache_data
def load_site_data(site_key, tech, solar_share=0.5):
    data_dir = "data"
    try:
        if tech == "Hybrid":
            pv_path = os.path.join(data_dir, f"{site_key}_pv.csv")
            wind_path = os.path.join(data_dir, f"{site_key}_wind.csv")
            if not os.path.exists(pv_path) or not os.path.exists(wind_path):
                return None, "Missing PV or Wind data for hybrid calculation"
            cf_pv = core.read_cf(pv_path)
            cf_wind = core.read_cf(wind_path)
            return solar_share * cf_pv + (1 - solar_share) * cf_wind, None
        else:
            path = os.path.join(data_dir, f"{site_key}_{tech.lower()}.csv")
            if not os.path.exists(path):
                return None, f"Data file not found: {path}"
            return core.read_cf(path), None
    except Exception as e:
        return None, str(e)

# --- SIDEBAR ---
with st.sidebar:
    st.header("Project Inputs")

    available_sites_dict = get_available_sites()
    if not available_sites_dict:
        st.error("No data files found in data/ folder. Please check your installation.")
        st.stop()

    site_options = list(available_sites_dict.keys())
    # Sort site options based on SITE_METADATA display names if available
    site_options.sort(key=lambda x: SITE_METADATA.get(x, {}).get("name", x))

    site_key = st.selectbox("Site Location", site_options,
                            format_func=lambda x: f"{SITE_METADATA.get(x, {}).get('name', x)} ({SITE_METADATA.get(x, {}).get('country', 'N/A')})")

    tech_available = available_sites_dict[site_key]
    tech_options = []
    if "pv" in tech_available: tech_options.append("PV")
    if "wind" in tech_available: tech_options.append("Wind")
    if "pv" in tech_available and "wind" in tech_available: tech_options.append("Hybrid")

    plant_type = st.radio("Plant Type", tech_options)

    solar_share = 0.5
    if plant_type == "Hybrid":
        solar_share = st.slider("Solar Share (fraction)", 0.0, 1.0, 0.5, 0.05,
                               help="Weight of Solar PV in the hybrid generation mix.")

    st.subheader("Capacities")
    re_cap = st.number_input("Renewable Capacity (kW)", 1.0, 1e9, 1000.0, 100.0)
    el_cap = st.number_input("Electrolyser Capacity (kW)", 1.0, 1e9, 800.0, 100.0)

    sizing_ratio = el_cap / re_cap
    st.info(f"Sizing Ratio: {sizing_ratio:.2f} (EL/RE)")

    st.subheader("Operation")
    min_load = st.slider("Min. Load (%)", 0, 50, 5, help="Minimum power required to start electrolysis.") / 100.0
    eff_mode = st.radio("Efficiency Model", ["Part-load efficiency", "Fixed efficiency"])
    is_fixed = (eff_mode == "Fixed efficiency")

    st.subheader("Economics")
    default_re_capex = 691.0 if plant_type != "Wind" else 1041.0
    re_capex = st.number_input("Renewable Capex (USD/kW)", 0.0, 10000.0, default_re_capex)
    el_capex = st.number_input("Electrolyser Capex (USD/kW)", 0.0, 10000.0, 2160.0)
    discount_rate = st.slider("Discount Rate (%)", 0.0, 20.0, 10.0) / 100.0
    lifetime = st.number_input("System Lifetime (years)", 1, 50, 25)

    with st.expander("Advanced Economics"):
        opex_el = st.number_input("EL O&M (% of Capex/y)", 0.0, 10.0, 3.0) / 100.0
        opex_re = st.number_input("RE O&M (% of Capex/y)", 0.0, 10.0, 1.5) / 100.0
        stack_share = st.number_input("Stack Replacement Cost (% of EL Capex)", 0, 100, 36) / 100.0
        stack_life = st.number_input("Stack Lifetime (hours)", 1000, 100000, 50000)

    if st.button("Reset to Defaults"):
        st.rerun()

# --- SIMULATION ---
cf_data, err = load_site_data(site_key, plant_type, solar_share)
if err:
    st.error(err)
    st.stop()

# Run main simulation
h2_ann, cf_el, curt_ann = core.run_year(cf_data, re_cap, el_cap, min_load, is_fixed)
lcoh_val = core.lcoh(h2_ann, re_cap, el_cap, cf_el, re_capex, el_capex, discount_rate, lifetime, opex_el, opex_re, stack_share, stack_life)

# --- MAIN PAGE ---
st.title("Solar-Wind Green Hydrogen Chain Analysis")
st.markdown("Team Variant Zero • Eureka 9.0 • SVNIT Chemical Engineering")

tabs = st.tabs(["Overview", "Hourly Operation", "Electrolyser Curve", "Cost (LCOH)", "Sensitivity", "Compare Sites", "About"])

# --- TAB 1: OVERVIEW ---
with tabs[0]:
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Annual H2 Production", f"{h2_ann/1000:.1f} t")
    c2.metric("LCOH", f"${lcoh_val:.2f}/kg")
    c3.metric("Electrolyser CF", f"{cf_el*100:.1f}%")
    c4.metric("Renewable CF", f"{cf_data.mean()*100:.1f}%")
    c5.metric("Curtailed Energy", f"{curt_ann/1000:.1f} MWh")

    st.subheader("Executive Summary")
    summary = f"""
    The proposed green hydrogen plant at **{SITE_METADATA.get(site_key, {}).get('name', site_key)}** using **{plant_type}** power
    achieves a Levelized Cost of Hydrogen (LCOH) of **${lcoh_val:.2f}/kg**.
    With a renewable capacity of **{re_cap:,.0f} kW** and an electrolyser of **{el_cap:,.0f} kW**,
    the system produces **{h2_ann/1000:,.2f} tonnes** of hydrogen annually.
    The electrolyzer operates at a capacity factor of **{cf_el*100:.1f}%**, with
    **{curt_ann/1000:,.1f} MWh** of energy curtailed due to capacity limits or minimum load constraints.
    """
    st.write(summary)

    # Map
    st.subheader("Site Locations & Estimated LCOH")
    map_data = []
    for s_k, meta in SITE_METADATA.items():
        if s_k in available_sites_dict:
            # Quick estimate for map using current settings
            s_cf, _ = load_site_data(s_k, plant_type, solar_share)
            if s_cf is not None:
                s_h2, s_cf_el, _ = core.run_year(s_cf, re_cap, el_cap, min_load, is_fixed)
                s_lcoh = core.lcoh(s_h2, re_cap, el_cap, s_cf_el, re_capex, el_capex, discount_rate, lifetime, opex_el, opex_re, stack_share, stack_life)
                map_data.append({
                    "Site": meta["name"],
                    "Country": meta["country"],
                    "lat": meta["lat"],
                    "lon": meta["lon"],
                    "LCOH": s_lcoh,
                    "H2 (t)": s_h2/1000
                })

    if map_data:
        df_map = pd.DataFrame(map_data)
        fig_map = px.scatter_geo(df_map, lat="lat", lon="lon", color="LCOH",
                                 hover_name="Site", size="H2 (t)",
                                 projection="natural earth",
                                 color_continuous_scale="Viridis_r",
                                 template="plotly_white")
        fig_map.update_geos(showcountries=True, countrycolor="LightGrey")
        fig_map.update_layout(margin=dict(l=0, r=0, t=30, b=0), height=400)
        st.plotly_chart(fig_map, use_container_width=True)

# --- TAB 2: HOURLY OPERATION ---
with tabs[1]:
    hourly_res = core.run_year(cf_data, re_cap, el_cap, min_load, is_fixed, return_hourly=True)

    # Time axis
    start_date = datetime(2023, 1, 1)
    time_index = [start_date + timedelta(hours=i) for i in range(8760)]

    col_a, col_b = st.columns([1, 3])
    with col_a:
        st.subheader("Time Range")
        week = st.slider("Select Week of Year", 1, 52, 1)
        plot_start = (week-1) * 168
        plot_end = week * 168

    # Power balance chart
    df_hourly = pd.DataFrame({
        "Time": time_index[plot_start:plot_end],
        "Renewable Power (kW)": hourly_res["p_re"][plot_start:plot_end],
        "Electrolyser Load (kW)": hourly_res["p_el"][plot_start:plot_end],
        "Curtailed (kW)": hourly_res["curtailed"][plot_start:plot_end]
    })

    fig_power = px.line(df_hourly, x="Time", y=["Renewable Power (kW)", "Electrolyser Load (kW)", "Curtailed (kW)"],
                        title=f"Power Balance - Week {week}",
                        color_discrete_map={
                            "Renewable Power (kW)": "#6699CC",
                            "Electrolyser Load (kW)": "#003366",
                            "Curtailed (kW)": "#CC3333"
                        }, template="plotly_white")
    st.plotly_chart(fig_power, use_container_width=True)

    # Monthly bar chart
    st.subheader("Monthly Hydrogen Production")
    df_m = pd.DataFrame({"h2": hourly_res["h2"], "Month": [t.strftime("%b") for t in time_index]})
    month_order = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    df_m_sum = df_m.groupby("Month").sum().reindex(month_order).reset_index()

    fig_month = px.bar(df_m_sum, x="Month", y="h2", labels={"h2": "Hydrogen (kg)"},
                       template="plotly_white", color_discrete_sequence=["#003366"])
    st.plotly_chart(fig_month, use_container_width=True)

    # Heatmap
    st.subheader("Electrolyser Load Heatmap")
    load_matrix = hourly_res["load"].reshape(365, 24)
    fig_heat = px.imshow(load_matrix.T, labels=dict(x="Day of Year", y="Hour of Day", color="Load Fraction"),
                         x=np.arange(1, 366), y=np.arange(24),
                         color_continuous_scale="Viridis", aspect="auto",
                         template="plotly_white")
    st.plotly_chart(fig_heat, use_container_width=True)

# --- TAB 3: ELECTROLYSER CURVE ---
with tabs[2]:
    st.subheader("Electrolyser Operating Characteristics")
    col_c1, col_c2 = st.columns(2)

    with col_c1:
        fig_sec = px.line(x=core.load_tab * 100, y=core.sec_tab,
                          labels={"x": "Electrolyser Load (%)", "y": "Specific Energy Consumption (kWh/kg)"},
                          title="SEC vs Load Curve", template="plotly_white")
        fig_sec.update_traces(line_color="#003366")
        st.plotly_chart(fig_sec, use_container_width=True)

    with col_c2:
        # Load histogram
        loads_active = hourly_res["load"][hourly_res["load"] > 0] * 100
        fig_hist = px.histogram(x=loads_active, nbins=50,
                                labels={"x": "Load (%)", "y": "Frequency (Hours)"},
                                title="Operating Load Distribution",
                                template="plotly_white", color_discrete_sequence=["#6699CC"])
        st.plotly_chart(fig_hist, use_container_width=True)

    st.info("Note: Polarization parameters are based on illustrative PEM electrolysis literature. Part-load efficiency is calculated using the Gibbs voltage and ohmic/activation overpotentials.")

# --- TAB 4: COST (LCOH) ---
with tabs[3]:
    st.subheader("LCOH Breakdown")
    breakdown = core.get_lcoh_breakdown(h2_ann, re_cap, el_cap, cf_el, re_capex, el_capex, discount_rate, lifetime, opex_el, opex_re, stack_share, stack_life)

    df_break = pd.DataFrame(list(breakdown.items()), columns=["Component", "USD/kg"])
    fig_break = px.bar(df_break, x="Component", y="USD/kg", color="Component",
                       template="plotly_white", color_discrete_sequence=px.colors.qualitative.Prism)
    st.plotly_chart(fig_break, use_container_width=True)

    st.subheader("Sizing Sensitivity: LCOH vs Sizing Ratio")
    ratios = np.linspace(0.3, 1.2, 10)
    sweep_lcoh = []
    for r in ratios:
        s_el_cap = re_cap * r
        s_h2, s_cf_el, _ = core.run_year(cf_data, re_cap, s_el_cap, min_load, is_fixed)
        s_lcoh = core.lcoh(s_h2, re_cap, s_el_cap, s_cf_el, re_capex, el_capex, discount_rate, lifetime, opex_el, opex_re, stack_share, stack_life)
        sweep_lcoh.append(s_lcoh)

    df_sweep = pd.DataFrame({"Sizing Ratio (EL/RE)": ratios, "LCOH (USD/kg)": sweep_lcoh})
    fig_sweep = px.line(df_sweep, x="Sizing Ratio (EL/RE)", y="LCOH (USD/kg)",
                        title="Optimization of Electrolyser Size", template="plotly_white")
    fig_sweep.add_vline(x=sizing_ratio, line_dash="dash", line_color="red", annotation_text="Current")
    st.plotly_chart(fig_sweep, use_container_width=True)

# --- TAB 5: SENSITIVITY ---
with tabs[4]:
    st.subheader("LCOH Sensitivity (±20%)")

    def get_lcoh_var(param, factor):
        kwargs = {"h2_kg": h2_ann, "re_kw": re_cap, "el_kw": el_cap, "cf_el": cf_el,
                  "re_capex": re_capex, "el_capex": el_capex, "r": discount_rate,
                  "N": lifetime, "opex_el": opex_el, "opex_re": opex_re,
                  "stack_share": stack_share, "stack_life": stack_life}

        if param == "EL Size":
             s_el = el_cap * factor
             s_h2, s_cf_el, _ = core.run_year(cf_data, re_cap, s_el, min_load, is_fixed)
             return core.lcoh(s_h2, re_cap, s_el, s_cf_el, re_capex, el_capex, discount_rate, lifetime, opex_el, opex_re, stack_share, stack_life)

        mapping = {"EL Capex": "el_capex", "RE Capex": "re_capex", "Discount Rate": "r"}
        kwargs[mapping[param]] *= factor
        return core.lcoh(**kwargs)

    params = ["EL Capex", "RE Capex", "Discount Rate", "EL Size"]
    sens_data = []
    for p in params:
        low = get_lcoh_var(p, 0.8)
        high = get_lcoh_var(p, 1.2)
        sens_data.append({"Parameter": p, "Low (-20%)": low - lcoh_val, "High (+20%)": high - lcoh_val, "Range": abs(high - low)})

    df_sens = pd.DataFrame(sens_data).sort_values("Range", ascending=True)

    fig_torn = go.Figure()
    fig_torn.add_trace(go.Bar(y=df_sens["Parameter"], x=df_sens["Low (-20%)"], name="Low (-20%)", orientation='h', marker_color='#6699CC'))
    fig_torn.add_trace(go.Bar(y=df_sens["Parameter"], x=df_sens["High (+20%)"], name="High (+20%)", orientation='h', marker_color='#003366'))
    fig_torn.update_layout(barmode='relative', title="Tornado Chart (Impact on LCOH)", template="plotly_white",
                           xaxis_title="Change in LCOH (USD/kg)")
    st.plotly_chart(fig_torn, use_container_width=True)

# --- TAB 6: COMPARE SITES ---
with tabs[5]:
    st.subheader("Multi-site Comparison")
    comp_results = []
    for sk in site_options:
        for t in ["PV", "Wind", "Hybrid"]:
            if t.lower() in available_sites_dict[sk] or t == "Hybrid":
                if t == "Hybrid" and ("pv" not in available_sites_dict[sk] or "wind" not in available_sites_dict[sk]):
                    continue
                s_cf, _ = load_site_data(sk, t, solar_share)
                if s_cf is not None:
                    s_h2, s_cf_el, _ = core.run_year(s_cf, re_cap, el_cap, min_load, is_fixed)
                    s_lcoh = core.lcoh(s_h2, re_cap, el_cap, s_cf_el, re_capex, el_capex, discount_rate, lifetime, opex_el, opex_re, stack_share, stack_life)
                    comp_results.append({
                        "Site": SITE_METADATA.get(sk, {}).get("name", sk),
                        "Tech": t,
                        "H2 (t/y)": s_h2/1000,
                        "EL CF (%)": s_cf_el*100,
                        "LCOH ($/kg)": s_lcoh
                    })

    df_comp = pd.DataFrame(comp_results)
    st.dataframe(df_comp.style.format({
        "H2 (t/y)": "{:.1f}",
        "EL CF (%)": "{:.1f}",
        "LCOH ($/kg)": "{:.2f}"
    }), use_container_width=True)

    csv_data = df_comp.to_csv(index=False).encode('utf-8')
    st.download_button("Download Comparison CSV", csv_data, "site_comparison.csv", "text/csv")

    fig_comp = px.bar(df_comp, x="Site", y="LCOH ($/kg)", color="Tech", barmode="group",
                      template="plotly_white", title="LCOH Comparison across Sites")
    st.plotly_chart(fig_comp, use_container_width=True)

# --- TAB 7: ABOUT ---
with tabs[6]:
    st.header("Project Overview")
    st.write("""
    This project, "Solar-Wind Green Hydrogen Chain Analysis", explores the techno-economic feasibility of
    producing green hydrogen using site-specific renewable energy profiles. By modeling the hourly
    interaction between variable renewable power and electrolyser performance (including part-load efficiency),
    we determine the optimal sizing and resulting levelized cost.
    """)

    st.subheader("Methodology")
    st.markdown("""
    - **Resource Assessment**: Hourly capacity factor data for Solar PV and Wind from Renewables.ninja.
    - **Electrolysis Modeling**: Proton Exchange Membrane (PEM) electrolyser with non-linear voltage-current characteristics.
    - **Efficiency**: Part-load efficiency degradation modeled via polarization curves.
    - **System Sizing**: Optimization of the sizing ratio between electrolyser and renewable nameplate capacity.
    - **Economic Analysis**: Levelized Cost of Hydrogen (LCOH) including CAPEX, OPEX, and stack replacement.
    - **Curtailment**: Accounting for energy lost when renewable power exceeds electrolyser capacity or falls below min-load.
    """)

    st.subheader("Assumptions Table")
    assump_data = [
        ["Solar Capex", f"{691}", "USD/kW"],
        ["Wind Capex", f"{1041}", "USD/kW"],
        ["Electrolyser Capex", f"{2160}", "USD/kW"],
        ["Discount Rate", f"{discount_rate*100}%", "-"],
        ["Project Lifetime", f"{lifetime}", "years"],
        ["Stack Replacement", "36% of EL Capex", "-"],
        ["Stack Life", f"{stack_life}", "hours"],
        ["Min. Load", f"{min_load*100}%", "of rated power"],
    ]
    st.table(pd.DataFrame(assump_data, columns=["Parameter", "Value", "Unit"]))

    st.subheader("Team & Mentors")
    st.write("**Team Variant Zero:** Vishv, Khushi Rani, Neev Vithlani")
    st.write("**Mentors:** Ayush Padhy, Aviral Singh")
    st.write("Chemical Engineering Department, SVNIT Surat")

    st.markdown("---")
    st.caption("Limitations: Illustrative polarization parameters; no battery/H2 storage included; separate from detailed Aspen Plus mass/energy balances.")
