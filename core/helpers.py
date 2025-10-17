"""Helper functions for VA Command Generator."""

import pandas as pd
from typing import Dict, Optional, Callable, List


def extract_metadata_from_dataframe(meta_df: pd.DataFrame) -> Dict[str, str]:
    """
    Extract metadata from meta dataframe into a flattened dictionary.

    Args:
        meta_df: Pandas DataFrame from meta sheet

    Returns:
        Dictionary with flattened metadata (lowercased keys)
    """
    meta_data = {}

    # If the sheet looks like a two-column key/value table (common for meta sheets),
    # treat the first column as the key and the second column as the value.
    try:
        if hasattr(meta_df, 'shape') and meta_df.shape[1] == 2:
            # Use iloc to be robust to column names (e.g., 'Unnamed: 0')
            for _, row in meta_df.iterrows():
                k = row.iloc[0]
                v = row.iloc[1]
                if pd.notna(k) and pd.notna(v):
                    key = str(k).strip().lower()
                    val = str(v).strip()
                    if key:
                        meta_data[key] = val
            # if we found entries in the two-column pass, return them
            # if we found entries in the two-column pass, keep them — but don't return yet.
            # Some meta sheets use the header / first-row in odd ways, so we'll run
            # a couple of lightweight fallbacks to ensure keys like 'security ref'
            # aren't missed before returning.
            # (we don't return immediately to allow fallback scans to augment meta_data)

        # Fallback: when the sheet has headers and each header maps to a value
        if hasattr(meta_df, 'to_dict'):
            df_dict = meta_df.to_dict('records')
            for row in df_dict:
                for key, value in row.items():
                    if pd.notna(value):
                        meta_data[str(key).lower()] = str(value).strip()

        # Additional lightweight fallbacks for awkward sheets:
        # 1) If a two-column sheet used column headers as keys and the first row
        #    contains the corresponding values, capture those.
        try:
            if hasattr(meta_df, 'columns') and len(meta_df.columns) >= 1:
                # look at the first non-empty row (usually index 0)
                if len(meta_df) > 0:
                    first_row = meta_df.iloc[0]
                    for col in meta_df.columns:
                        try:
                            if pd.notna(col) and pd.notna(first_row[col]):
                                k = str(col).strip().lower()
                                v = str(first_row[col]).strip()
                                if k and v:
                                    # don't overwrite existing cleaned values
                                    meta_data.setdefault(k, v)
                        except Exception:
                            # ignore per-column access errors
                            continue
        except Exception:
            pass

        # 2) Scan the whole sheet for a security-like token if no security key found yet.
        if not any(('security' in k or 'sec' in k) for k in meta_data.keys()):
            try:
                # flatten all cell values
                flat_vals = []
                for row in meta_df.values:
                    for cell in row:
                        if pd.notna(cell):
                            flat_vals.append(str(cell).strip())

                for v in flat_vals:
                    vl = v.lower()
                    if 'sec' in vl or 'security' in vl or ('-' in v and len(v) > 6 and 'pkg' not in vl):
                        # store under a normalized key if not present
                        meta_data.setdefault('security ref', v)
                        break
            except Exception:
                pass

    except Exception:
        # Keep extractor tolerant — return whatever we've collected so far.
        pass

    # print(meta_data)
    return meta_data


def extract_package_ref_from_meta(meta_data: Dict[str, str], search_term: str = None) -> Optional[str]:
    """
    Extract reference from flattened meta data using a named search_term.

    Supported: 'packageRef', 'entityRef', 'securityRef'
    """

    def looks_like_entity(s: str) -> bool:
        s = str(s).strip().lower()
        return (
            bool(s) and "-" in s and len(s) > 6
            and not s.endswith("ref") and not s.startswith("entity")
            and "pkg" not in s and "sec" not in s
        )

    def looks_like_security(s: str) -> bool:
        s = str(s).strip().lower()
        return (
            bool(s) and ("sec" in s or "security" in s or "-sec-" in s)
            and not s.endswith("ref") and not s.startswith("security")
        )

    def looks_like_entity_key(k: str) -> bool:
        s = str(k).strip().lower()
        return (
            bool(s) and len(s) > 6
            and ("-" in s or "_" in s)
            and "pkg" not in s and "sec" not in s and "security" not in s
        )

    def scan(meta: Dict[str, str], key_matchers: List[Callable], key_pred: Callable, val_pred: Callable, upper=False):
        # 1. explicit key matchers
        for k, v in meta.items():
            if any(m(str(k).lower()) for m in key_matchers):
                if v and (val_pred(v) or not str(v).lower().endswith("ref")):
                    return str(v).strip().upper() if upper else str(v).strip()
        # 2. key predicate
        for k in meta.keys():
            if key_pred and key_pred(k):
                return str(k).strip().upper() if upper else str(k).strip()
        # 3. value predicate
        for v in meta.values():
            if v and val_pred(v):
                return str(v).strip().upper() if upper else str(v).strip()
        return None

    scanners = {
        "packageref": lambda: scan(
            meta_data,
            key_matchers=[],  # package is almost always value-based
            key_pred=lambda k: False,
            val_pred=lambda v: "pkg" in str(v).lower() and not str(v).lower().endswith("ref")
        ),
        "entityref": lambda: scan(
            meta_data,
            key_matchers=[lambda k: "entity ref" in k or k in ("entity_ref", "entity ref")],
            key_pred=looks_like_entity_key,
            val_pred=looks_like_entity,
            upper=True
        ),
        "securityref": lambda: scan(
            meta_data,
            key_matchers=[lambda k: "security" in k or "sec" in k],
            key_pred=lambda k: "sec" in str(k).lower() and "-" in str(k),
            val_pred=looks_like_security
        ),
    }

    if not meta_data or not search_term:
        return None
    return scanners.get(search_term.lower(), lambda: None)()
