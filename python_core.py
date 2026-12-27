import os
import numpy as np
import pandas as pd

# --- CONSTANTS ---
F, R, T = 96485.0, 8.314, 353.15
alpha, i0, R_ohm, i_lim, V_rev = 0.5, 1e-5, 0.10, 4.0, 1.18
eta_F = 0.97
V_rated = 1.85

# --- CALCULATION TABLES ---
def _volt(i):  # current density (A/cm2) -> cell voltage (V)
    return V_rev + (R*T/(alpha*F))*np.log(i/i0) + R_ohm*i - 0.03*np.log(1 - i/i_lim)

_i_grid = np.linspace(0.02, 3.5, 2000)
_i_rated = np.interp(V_rated, _volt(_i_grid), _i_grid)
_i = np.linspace(0.02, _i_rated, 300)
_V = _volt(_i)

load_tab = (_i*_V) / (_i*_V).max()
sec_tab = 39.4 * (_V/1.481) / eta_F  # kWh per kg H2

def sec(load):
    """Interpolate SEC (kWh/kg H2) for a given fractional load (0-1)."""
    return np.interp(load, load_tab, sec_tab)

def read_cf(path):
    """Read Renewables.ninja CSV and return 8760 hourly capacity factors."""
    df = pd.read_csv(path, comment="#")
    if "electricity" not in df.columns:
         # Some versions might have different column names
         if "cf" in df.columns:
             cf = df["cf"].to_numpy(dtype=float)
         else:
             # Fallback: assume first numeric column after index
             cf = df.select_dtypes(include=[np.number]).iloc[:, 0].to_numpy(dtype=float)
    else:
        cf = df["electricity"].to_numpy(dtype=float)

    if len(cf) != 8760:
        # If data is longer (e.g. leap year), take first 8760
        cf = cf[:8760]

    if len(cf) < 8760:
        raise ValueError(f"{path}: need 8760 values, found {len(cf)}")

    return np.clip(cf, 0, 1)

def run_year(cf, re_kw, el_kw, min_load=0.05, fixed=False, return_hourly=False):
    """Run a year of simulation."""
    p_re = cf * re_kw
    p_el = np.minimum(p_re, el_kw)
    p_el = np.where(p_el < min_load*el_kw, 0.0, p_el)

    load = np.where(el_kw > 0, p_el / el_kw, 0.0)

    if fixed:
        # Fixed efficiency at rated load
        s = np.full_like(load, sec(1.0))
    else:
        s = sec(load)

    h2 = np.where(p_el > 0, p_el / s, 0.0)

    if return_hourly:
        return {
            "h2": h2,
            "p_re": p_re,
            "p_el": p_el,
            "curtailed": p_re - p_el,
            "load": load
        }

    curtailed = (p_re - p_el).sum()
    cf_el = p_el.sum() / (el_kw * 8760) if el_kw > 0 else 0.0
    return h2.sum(), cf_el, curtailed

def lcoh(h2_kg, re_kw, el_kw, cf_el, re_capex=691, el_capex=2160,
         r=0.10, N=25, opex_el=0.03, opex_re=0.015,
         stack_share=0.36, stack_life=50000):
    """Calculate Levelized Cost of Hydrogen (USD/kg)."""
    if h2_kg <= 0:
        return np.inf

    crf = r*(1+r)**N / ((1+r)**N - 1)

    capex_re = re_kw * re_capex
    capex_el = el_kw * el_capex

    opex_re_ann = capex_re * opex_re
    opex_el_ann = capex_el * opex_el

    # Stack replacement costs (simplified linear model)
    hours_ann = cf_el * 8760
    stack_cost_total = capex_el * stack_share
    # Assuming replacement cost is amortized or simplified per kg
    # Here we follow the original logic: linear fraction of total stack cost per year
    stack_ann = stack_cost_total * (hours_ann / stack_life)

    annual_cost = (capex_re + capex_el) * crf + opex_re_ann + opex_el_ann + stack_ann

    return annual_cost / h2_kg

def get_lcoh_breakdown(h2_kg, re_kw, el_kw, cf_el, re_capex=691, el_capex=2160,
         r=0.10, N=25, opex_el=0.03, opex_re=0.015,
         stack_share=0.36, stack_life=50000):
    """Return LCOH components."""
    if h2_kg <= 0:
        return {"total": 0, "re_capex": 0, "el_capex": 0, "opex": 0, "stack": 0}

    crf = r*(1+r)**N / ((1+r)**N - 1)

    re_cap_ann = (re_kw * re_capex) * crf / h2_kg
    el_cap_ann = (el_kw * el_capex) * crf / h2_kg
    opex_ann = (re_kw * re_capex * opex_re + el_kw * el_capex * opex_el) / h2_kg
    stack_ann = (el_kw * el_capex * stack_share * (cf_el * 8760) / stack_life) / h2_kg

    return {
        "RE Capex": re_cap_ann,
        "Electrolyser Capex": el_cap_ann,
        "O&M": opex_ann,
        "Stack Replacement": stack_ann
    }

if __name__ == "__main__":
    # Test block
    print("Core simulation module loaded.")
    print(f"SEC at 100% load: {sec(1.0):.2f} kWh/kg")
    print(f"SEC at 20% load: {sec(0.2):.2f} kWh/kg")
