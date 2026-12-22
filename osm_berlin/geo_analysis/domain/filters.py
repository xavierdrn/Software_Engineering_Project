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

def _split_values(series):
    """'italian;pizza' -> ['italian', 'pizza'] (empty list if missing)"""
    return series.fillna("").astype(str).str.split(";").apply(lambda v: [x.strip() for x in v if x.strip()])


def category_options(gdf, col, n=10):
    """The n most frequent values of a (multi-valued) attribute, for the dependent menu"""
    if col is None or col not in gdf.columns:
        return []
    return _split_values(gdf[col]).explode().dropna().value_counts().head(n).index.tolist()


def filter_category(gdf, col, category):
    """Keeps objects that have <category> among their values (cuisine=italian;pizza counts for both)"""
    if category == "All" or col is None or col not in gdf.columns:
        return gdf
    return gdf[_split_values(gdf[col]).apply(lambda v: category in v)]
