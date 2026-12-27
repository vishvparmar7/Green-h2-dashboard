# Solar-Wind Green Hydrogen Chain Analysis Dashboard

A clean, professional Streamlit dashboard for techno-economic analysis of green hydrogen production. Developed by Team Variant Zero (SVNIT Chemical Engineering).

## Features
- Site-specific hourly simulation using Renewables.ninja data.
- Electrolyser part-load efficiency modeling.
- LCOH calculation and cost breakdown.
- Sensitivity analysis and multi-site comparison.

## Local Installation
1. Ensure you have Python 3.9+ installed.
2. Clone this repository or download the files.
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Place your capacity factor CSVs in the `data/` folder following the naming convention: `<site>_pv.csv` and `<site>_wind.csv`.
5. Run the app:
   ```bash
   streamlit run app.py
   ```

## Folder Structure
- `app.py`: Main Streamlit application.
- `python_core.py`: Simulation physics and economic engine.
- `data/`: Contains hourly capacity factor CSVs.
- `.streamlit/config.toml`: Theme and server configuration.

## Deployment
This app can be deployed for free on [Streamlit Community Cloud](https://streamlit.io/cloud):
1. Push the code to a GitHub repository.
2. Connect your GitHub account to Streamlit Cloud.
3. Select the repository and `app.py` as the main file.
4. Deploy!

---
**Team Variant Zero** | Eureka 9.0 | SVNIT Chemical Engineering
