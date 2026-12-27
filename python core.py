import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# Electrolyser curve (illustrative parameters from the team guide)
F, R, T = 96485.0, 8.314, 353.15
alpha, i0, R_ohm, i_lim, V_rev = 0.5, 1e-5, 0.10, 4.0, 1.18
eta_F = 0.97
V_rated = 1.85

def volt(i):  # current density (A/cm2) -> cell voltage (V)
    return V_rev + (R*T/(alpha*F))*np.log(i/i0) + R_ohm*i - 0.03*np.log(1 - i/i_lim)

i_grid = np.linspace(0.02, 3.5, 2000)
i_rated = np.interp(V_rated, volt(i_grid), i_grid)
i = np.linspace(0.02, i_rated, 300)
V = volt(i)
load_tab = (i*V) / (i*V).max()
sec_tab = 39.4 * (V/1.481) / eta_F  # kWh per kg H2

def sec(load):
    return np.interp(load, load_tab, sec_tab)

def read_cf(path):
    df = pd.read_csv(path, comment="#")
    cf = df["electricity"].to_numpy(dtype=float)
    if len(cf) != 8760 or np.isnan(cf).any() or cf.min() < 0 or cf.max() > 1.001:
        raise ValueError(f"{path}: need 8760 values between 0 and 1 (capacity must be 1 kW)")
    return cf

def run_year(cf, re_kw, el_kw, min_load=0.05, fixed=False, return_hourly=False):
    p_re = cf * re_kw
    p_el = np.minimum(p_re, el_kw)
    p_el = np.where(p_el < min_load*el_kw, 0.0, p_el)
    load = p_el / el_kw
    s = np.full_like(load, sec(1.0)) if fixed else sec(load)
    h2 = np.where(p_el > 0, p_el / s, 0.0)
    if return_hourly:
        return h2
    curtailed = (p_re - p_el).sum()  # includes power below minimum load
    cf_el = p_el.sum() / (el_kw * len(cf))
    return h2.sum(), cf_el, curtailed

def lcoh(h2_kg, re_kw, el_kw, cf_el, re_capex=691, el_capex=2160,
         r=0.10, N=25, opex_el=0.03, opex_re=0.015,
         stack_share=0.36, stack_life=50000):
    crf = r*(1+r)**N / ((1+r)**N - 1)
    capex = re_kw*re_capex + el_kw*el_capex
    opex = el_kw*el_capex*opex_el + re_kw*re_capex*opex_re
    stack = el_kw*el_capex*stack_share * (cf_el*8760)/stack_life
    return (capex*crf + opex + stack) / h2_kg

def main(site="gujarat", tech="pv", re_kw=1000, el_kw=800):
    os.makedirs("figures", exist_ok=True)
    cf = read_cf(f"data/{site}_{tech}.csv")
    h2, cf_el, curt = run_year(cf, re_kw, el_kw)
    h2_fixed = run_year(cf, re_kw, el_kw, fixed=True)[0]
    print(f"Site: {site} ({tech}), renewable {re_kw} kW, electrolyser {el_kw} kW")
    print(f"Renewable CF: {cf.mean():.3f} | Electrolyser CF: {cf_el:.3f}")
    print(f"Annual H2: {h2:,.0f} kg | Curtailed: {curt:,.0f} kWh")
    print(f"Fixed vs part-load: {(h2_fixed-h2)/h2*100:.2f} %")
    print(f"LCOH: {lcoh(h2, re_kw, el_kw, cf_el):.2f} USD/kg")

    plt.plot(load_tab*100, sec_tab)
    plt.xlabel("Load (%)"); plt.ylabel("SEC (kWh/kg)")
    plt.tight_layout(); plt.savefig("figures/sec_curve.pdf"); plt.close()

    hourly = run_year(cf, re_kw, el_kw, return_hourly=True)
    idx = pd.date_range("2019-01-01", periods=8760, freq="h")
    pd.Series(hourly, index=idx.strftime("%m")).groupby(level=0).sum().plot(kind="bar")
    plt.xlabel("Month (2019, UTC)"); plt.ylabel("Hydrogen (kg)")
    plt.tight_layout(); plt.savefig(f"figures/monthly_h2_{site}_{tech}.pdf"); plt.close()

if __name__ == "__main__":
    main()