"""Adapter of the data_acquisition context: residents per postal code (plz_einwohner.csv)."""
import pandas as pd


def preprop_resid(dfr):
    """Preprocessing plz_einwohner.csv: only PLZ and residents, only Berlin range"""
    d = dfr.loc[:, ["plz", "einwohner"]].rename(columns={"plz": "PLZ", "einwohner": "Einwohner"})
    return d[(d["PLZ"] > 10000) & (d["PLZ"] < 14200)].reset_index(drop=True)


def load_residents(file, folder="datasets/"):
    """Residents per PLZ as DataFrame with the columns PLZ and Einwohner"""
    return preprop_resid(pd.read_csv(folder + file, sep=",", decimal="."))
