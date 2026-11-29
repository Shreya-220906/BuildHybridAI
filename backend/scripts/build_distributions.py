"""Build app/db/seed/distributions.json (quantile tables) from public datasets. Raw files are NOT shipped (data minimisation).
Inputs in data/raw/:
  cervical-cancer.csv  UCI 'Cervical Cancer (Risk Factors)' (CC BY 4.0)  https://archive.ics.uci.edu/dataset/383
  pima-indians-diabetes.data.csv  Pima Indians Diabetes (NIDDK)           https://www.kaggle.com/datasets/uciml/pima-indians-diabetes-database
  DEMO_L.xpt GHB_L.xpt BPXO_L.xpt  NHANES (CDC/NCHS)                       https://wwwn.cdc.gov/nchs/nhanes/   (optional; cycle-dependent names)
If NHANES files are absent the HbA1c/BP tables keep the APPROXIMATE fallback in the output (flagged in _provenance)."""
import json, os, sys
import pandas as pd
ROOT = os.path.dirname(os.path.dirname(__file__))
OUT = os.path.join(ROOT, "app", "db", "seed", "distributions.json")
Q = [0.01, 0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95, 0.99]
qs = lambda s: {str(q): round(float(s.dropna().quantile(q)), 3) for q in Q}  # noqa

FALLBACK = {  # APPROXIMATE typical US-adult (30+) ranges, hand-entered; replace by running with real NHANES files
    "hba1c": dict(zip(map(str, Q), [4.6, 4.9, 5.0, 5.3, 5.5, 5.8, 6.4, 7.2, 10.0])),
    "sbp": dict(zip(map(str, Q), [94, 101, 105, 112, 122, 134, 148, 158, 182])),
    "dbp": dict(zip(map(str, Q), [50, 55, 59, 66, 73, 80, 88, 93, 104])),
    "age_adult": dict(zip(map(str, Q), [30, 32, 35, 42, 52, 63, 72, 76, 80])),
}


def main():
    raw = os.path.join(ROOT, "data", "raw")
    out = dict(FALLBACK)
    prov = {"hba1c/sbp/dbp/age_adult": "APPROXIMATE fallback (NHANES files not provided to this build)"}
    nh = [os.path.join(raw, f) for f in ("DEMO_L.xpt", "GHB_L.xpt", "BPXO_L.xpt")]
    if all(os.path.exists(p) for p in nh):
        d = pd.read_sas(nh[0]).merge(pd.read_sas(nh[1]), on="SEQN").merge(pd.read_sas(nh[2]), on="SEQN")
        d = d[d["RIDAGEYR"] >= 30]
        out.update(hba1c=qs(d["LBXGH"]), sbp=qs(d["BPXOSY1"]), dbp=qs(d["BPXODI1"]), age_adult=qs(d["RIDAGEYR"]))
        prov["hba1c/sbp/dbp/age_adult"] = "NHANES 2021-2023 (CDC/NCHS), adults 30+"
    p = pd.read_csv(os.path.join(raw, "pima-indians-diabetes.data.csv"), header=None)
    out["glucose_pima"] = qs(p[1].replace(0, pd.NA)); out["bmi_pima"] = qs(p[5].replace(0, pd.NA))
    prov["glucose_pima/bmi_pima"] = "Pima Indians Diabetes (NIDDK); glucose = 2h OGTT plasma glucose, used only as a proxy for random glucose"
    c = pd.read_csv(os.path.join(raw, "cervical-cancer.csv"), na_values="?")
    out["cervical_age"] = qs(c["Age"])
    out["cervical_rates"] = {"schiller_pos": round(float(c["Schiller"].mean()), 4), "cytology_pos": round(float(c["Citology"].mean()), 4),
                             "hinselmann_pos": round(float(c["Hinselmann"].mean()), 4), "biopsy_pos": round(float(c["Biopsy"].mean()), 4), "n": int(len(c))}
    prov["cervical_*"] = "UCI Cervical Cancer (Risk Factors), Hospital Universitario de Caracas, CC BY 4.0. Schiller used as stand-in for VIA (dataset has no VIA field)"
    out["_provenance"] = prov
    json.dump(out, open(OUT, "w"), indent=1)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
