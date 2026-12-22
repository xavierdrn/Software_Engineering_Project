def filter_access(gdf, accepted):
    """Task 6.1: keeps toilets whose 'access' value is in <accepted> ("all" = no filter).
    None in <accepted> keeps the objects without access tag."""
    if accepted == "all" or "access" not in gdf.columns:
        return gdf
    acc = gdf["access"].astype("string").str.strip().str.lower()
    keep = acc.isin([v for v in accepted if v is not None])
    if None in accepted:
        keep = keep | acc.isna() | (acc == "")
    return gdf[keep.fillna(False)]
