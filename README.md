# Axiom

Axiom is a Streamlit dashboard for comparing two stocks, adjusting their portfolio weights, and exploring risk metrics and historical performance.

## Run locally

Install Python 3.9 or newer. In a terminal opened in the project folder, run these commands on macOS or Linux:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

On Windows, use `py -m venv .venv` to create the environment and `.venv\Scripts\Activate.ps1` to activate it in PowerShell. Then run the same install and launch commands.

Open the local URL printed in the terminal. Axiom uses an internet connection to fetch historical prices from Yahoo Finance. Press Ctrl+C in the terminal to stop the app.
