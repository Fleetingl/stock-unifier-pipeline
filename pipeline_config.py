import json
import os


DEFAULT_COLUMN_ALIASES = {
    "key": [r"^sku$", r"^item[_ ]?id$", r"^item$"],
    "description": [r"^description$", r"^item[_ ]?description$"],
    "vehicle": [r"^vehicle$", r"^model$", r"^product[_ ]?line$"],
    "consumption": [r"^daily[_ ]?consumption$", r"^average[_ ]?daily[_ ]?usage$", r"^usage$"],
    "inventory_total": [r"^on[_ ]?hand$", r"^stock[_ ]?total$", r"^inventory[_ ]?total$"],
    "inventory_available": [r"^available[_ ]?stock$", r"^stock[_ ]?available$", r"^available$"],
    "price": [r"^unit[_ ]?price$", r"^price$"],
    "warehouse": [r"^warehouse$", r"^storage[_ ]?area$"],
    "flow": [r"^flow$", r"^supply[_ ]?flow$"],
    "origin": [r"^origin$", r"^source$"],
    "supplier": [r"^supplier$", r"^vendor$"],
    "country": [r"^country$", r"^region$"],
    "lifecycle_date": [r"^lifecycle[_ ]?date$", r"^end[_ ]?of[_ ]?life$", r"^status[_ ]?date$"],
    "address": [r"^address$", r"^location$", r"^storage[_ ]?address$"],
    "sequence": [r"^sequence$", r"^order[_ ]?number$", r"^reference$"],
    "quantity": [r"^quantity$", r"^qty$", r"^amount$"],
    "classification": [r"^classification$", r"^category$", r"^class$"],
    "point": [r"^consumption[_ ]?point$", r"^point$"],
    "sector": [r"^sector$", r"^distribution[_ ]?sector$"],
    "sub_warehouse": [r"^sub[_ ]?warehouse$", r"^storage[_ ]?zone$"],
    "area": [r"^area$", r"^site$"],
    "zone": [r"^zone$", r"^section$"],
    "aisle": [r"^aisle$", r"^corridor$"],
    "level": [r"^level$", r"^tier$"],
    "position": [r"^position$", r"^slot$"],
    "status": [r"^status$", r"^state$"],
}

DEFAULT_FILE_PATTERNS = {
    "warehouse_layout": r"warehouse",
    "inventory": r"inventory",
    "packaging": r"packaging",
    "reference": r"reference",
    "consumption": r"consumption",
    "packaging_weight": r"packaging[_ -]?weight",
    "positions": r"positions",
}

DEFAULT_THRESHOLDS = {}

REQUIRED_THRESHOLD_KEYS = {
    "min_key_length",
    "consumption_epsilon",
    "max_coverage_days",
    "target_coverage_days",
    "fast_consumption_threshold",
    "aging_bands",
    "status_occupancy_percentages",
    "lifecycle_open_values",
    "movement_labels",
}

DEFAULT_STATUS_CODES = {
    "occupied": "occupied",
    "available": "available",
    "impacted": "impacted",
    "anomaly": "anomaly",
}


def _json_env(name, default):
    raw = os.environ.get(name)
    if not raw:
        return default
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{name} must contain valid JSON") from exc
    if not isinstance(value, dict):
        raise ValueError(f"{name} must contain a JSON object")
    return value


def get_column_aliases():
    aliases = dict(DEFAULT_COLUMN_ALIASES)
    aliases.update(_json_env("PIPELINE_COLUMN_ALIASES", {}))
    return aliases


def get_file_patterns():
    patterns = dict(DEFAULT_FILE_PATTERNS)
    patterns.update(_json_env("PIPELINE_FILE_PATTERNS", {}))
    return patterns


def get_thresholds():
    thresholds = dict(DEFAULT_THRESHOLDS)
    raw = os.environ.get("PIPELINE_THRESHOLDS")
    if raw:
        try:
            overrides = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError("PIPELINE_THRESHOLDS must contain valid JSON") from exc
        if not isinstance(overrides, dict):
            raise ValueError("PIPELINE_THRESHOLDS must contain a JSON object")
        thresholds.update(overrides)
    missing = sorted(REQUIRED_THRESHOLD_KEYS.difference(thresholds))
    if missing:
        raise ValueError(
            "PIPELINE_THRESHOLDS must define: " + ", ".join(missing)
        )
    return thresholds


def get_status_codes():
    return _json_env("PIPELINE_STATUS_CODES", DEFAULT_STATUS_CODES)
