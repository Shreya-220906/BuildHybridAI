# Data sources (declare in submission)
| Used for | Source | Licence | In build |
|---|---|---|---|
| Cervical risk/test positivity, age | UCI Cervical Cancer (Risk Factors), Caracas – https://archive.ics.uci.edu/dataset/383 | CC BY 4.0 (Fernandes et al., 2017, DOI 10.24432/C5Z310) | real file used (summary quantiles only) |
| Glucose proxy / BMI | Pima Indians Diabetes (NIDDK) – https://www.kaggle.com/datasets/uciml/pima-indians-diabetes-database | verify licence on page | real file used (summary quantiles only) |
| HbA1c, BP, adult age | NHANES (CDC/NCHS) – https://wwwn.cdc.gov/nchs/nhanes/ | US-government public data | **APPROXIMATE fallback values** – NHANES host was unreachable from the build sandbox. Run `scripts/build_distributions.py` with DEMO_L/GHB_L/BPXO_L .xpt files to replace |
| Care journeys, barriers, outcomes | **Simulated** (app/ai/behaviour.py) | n/a | assumptions in code + evaluation.json |
All patients/names/phones are fabricated. Thresholds are demo values pending clinical validation. Cervical dataset has no VIA field (Schiller used as stand-in); populations are not Indian.
