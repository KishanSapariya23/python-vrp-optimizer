import argparse
import colorsys
import json
from datetime import datetime
from math import radians, sin, cos, sqrt, atan2
import os
from pathlib import Path
import webbrowser

import folium
import pandas as pd
import requests
from ortools.constraint_solver import pywrapcp, routing_enums_pb2

from web_dashboard import (
    build_business_interpretation,
    build_route_dashboard_html,
    build_standalone_html,
    calculate_kpis,
    classify_traffic_delay,
    is_active_route,
)


DEFAULT_CSV_PATH = "libraries.csv"
DEFAULT_NUM_VEHICLES = 5
DEFAULT_VEHICLE_CAPACITY = 35
DEPOT_ID = 0
DEFAULT_ROUTE_BALANCE_COEFFICIENT = 100
DEFAULT_OSRM_BASE_URL = "https://router.project-osrm.org"
DEFAULT_MAPBOX_BASE_URL = "https://api.mapbox.com"
DEFAULT_REQUEST_TIMEOUT_SECONDS = 20
DEFAULT_OSRM_GEOMETRY_FALLBACK_BASE_URLS = [
    "https://routing.openstreetmap.de/routed-car",
    "https://router.project-osrm.org",
]
DEFAULT_AUTO_OPEN_MAP = True
DEFAULT_MAPBOX_ACCESS_TOKEN = os.getenv("MAPBOX_ACCESS_TOKEN", "").strip()
DEFAULT_TRAFFIC_PROVIDER = "mapbox" if DEFAULT_MAPBOX_ACCESS_TOKEN else "osrm"
DEFAULT_COLUMN_MAP = {
    "id": "id",
    "name": "name",
    "lat": "lat",
    "lon": "lon",
    "demand": "demand",
}
DEFAULT_DEPOT_SELECTOR = {"by": "id", "value": 0}
DEFAULT_FORCE_DEPOT_ZERO_DEMAND = True
DEFAULT_VEHICLE_CAPACITIES_OVERRIDE = None
DEFAULT_ENABLE_CAPACITY_CONSTRAINT = True
DEFAULT_MAX_ROUTE_DISTANCE_M = None
DEFAULT_MAX_STOPS_PER_VEHICLE = None
DEFAULT_ALLOW_NODE_DROPPING = False
DEFAULT_DROP_NODE_PENALTY = 1_000_000
DEFAULT_SEARCH_TIME_LIMIT_SECONDS = 10
DEFAULT_FIRST_SOLUTION_STRATEGY = "PATH_CHEAPEST_ARC"
DEFAULT_LOCAL_SEARCH_METAHEURISTIC = "GUIDED_LOCAL_SEARCH"

CSV_PATH = DEFAULT_CSV_PATH
NUM_VEHICLES = DEFAULT_NUM_VEHICLES
VEHICLE_CAPACITY = DEFAULT_VEHICLE_CAPACITY
ROUTE_BALANCE_COEFFICIENT = DEFAULT_ROUTE_BALANCE_COEFFICIENT
OSRM_BASE_URL = DEFAULT_OSRM_BASE_URL
MAPBOX_BASE_URL = DEFAULT_MAPBOX_BASE_URL
REQUEST_TIMEOUT_SECONDS = DEFAULT_REQUEST_TIMEOUT_SECONDS
OSRM_GEOMETRY_FALLBACK_BASE_URLS = list(DEFAULT_OSRM_GEOMETRY_FALLBACK_BASE_URLS)
AUTO_OPEN_MAP = DEFAULT_AUTO_OPEN_MAP
MAPBOX_ACCESS_TOKEN = DEFAULT_MAPBOX_ACCESS_TOKEN
TRAFFIC_PROVIDER = DEFAULT_TRAFFIC_PROVIDER
COLUMN_MAP = dict(DEFAULT_COLUMN_MAP)
DEPOT_SELECTOR = dict(DEFAULT_DEPOT_SELECTOR)
FORCE_DEPOT_ZERO_DEMAND = DEFAULT_FORCE_DEPOT_ZERO_DEMAND
VEHICLE_CAPACITIES_OVERRIDE = DEFAULT_VEHICLE_CAPACITIES_OVERRIDE
ENABLE_CAPACITY_CONSTRAINT = DEFAULT_ENABLE_CAPACITY_CONSTRAINT
MAX_ROUTE_DISTANCE_M = DEFAULT_MAX_ROUTE_DISTANCE_M
MAX_STOPS_PER_VEHICLE = DEFAULT_MAX_STOPS_PER_VEHICLE
ALLOW_NODE_DROPPING = DEFAULT_ALLOW_NODE_DROPPING
DROP_NODE_PENALTY = DEFAULT_DROP_NODE_PENALTY
SEARCH_TIME_LIMIT_SECONDS = DEFAULT_SEARCH_TIME_LIMIT_SECONDS
FIRST_SOLUTION_STRATEGY = DEFAULT_FIRST_SOLUTION_STRATEGY
LOCAL_SEARCH_METAHEURISTIC = DEFAULT_LOCAL_SEARCH_METAHEURISTIC


def parse_cli_args():
    parser = argparse.ArgumentParser(
        description="Solve a configurable multi-vehicle routing problem from CSV."
    )
    parser.add_argument(
        "--config",
        type=str,
        default=None,
        help="Path to JSON config file with data mapping and solver constraints.",
    )
    parser.add_argument(
        "--csv",
        type=str,
        default=None,
        help="Optional CSV path override.",
    )
    parser.add_argument(
        "--dataset",
        type=str,
        default=None,
        help=(
            "Dataset selector (name fragment, config filename, or CSV filename). "
            "Useful when running without editing code."
        ),
    )
    parser.add_argument(
        "--all-data",
        action="store_true",
        help="Run every discovered dataset in project root and DATA folder.",
    )
    parser.add_argument(
        "--no-open-map",
        action="store_true",
        help="Generate map files without auto-opening a browser window.",
    )
    return parser.parse_args()


def reset_runtime_config():
    """Reset mutable runtime globals so each dataset run starts cleanly."""
    global CSV_PATH
    global NUM_VEHICLES
    global VEHICLE_CAPACITY
    global ROUTE_BALANCE_COEFFICIENT
    global OSRM_BASE_URL
    global MAPBOX_BASE_URL
    global REQUEST_TIMEOUT_SECONDS
    global OSRM_GEOMETRY_FALLBACK_BASE_URLS
    global AUTO_OPEN_MAP
    global MAPBOX_ACCESS_TOKEN
    global TRAFFIC_PROVIDER
    global COLUMN_MAP
    global DEPOT_SELECTOR
    global FORCE_DEPOT_ZERO_DEMAND
    global VEHICLE_CAPACITIES_OVERRIDE
    global ENABLE_CAPACITY_CONSTRAINT
    global MAX_ROUTE_DISTANCE_M
    global MAX_STOPS_PER_VEHICLE
    global ALLOW_NODE_DROPPING
    global DROP_NODE_PENALTY
    global SEARCH_TIME_LIMIT_SECONDS
    global FIRST_SOLUTION_STRATEGY
    global LOCAL_SEARCH_METAHEURISTIC

    CSV_PATH = DEFAULT_CSV_PATH
    NUM_VEHICLES = DEFAULT_NUM_VEHICLES
    VEHICLE_CAPACITY = DEFAULT_VEHICLE_CAPACITY
    ROUTE_BALANCE_COEFFICIENT = DEFAULT_ROUTE_BALANCE_COEFFICIENT
    OSRM_BASE_URL = DEFAULT_OSRM_BASE_URL
    MAPBOX_BASE_URL = DEFAULT_MAPBOX_BASE_URL
    REQUEST_TIMEOUT_SECONDS = DEFAULT_REQUEST_TIMEOUT_SECONDS
    OSRM_GEOMETRY_FALLBACK_BASE_URLS = list(DEFAULT_OSRM_GEOMETRY_FALLBACK_BASE_URLS)
    AUTO_OPEN_MAP = DEFAULT_AUTO_OPEN_MAP
    MAPBOX_ACCESS_TOKEN = DEFAULT_MAPBOX_ACCESS_TOKEN
    TRAFFIC_PROVIDER = DEFAULT_TRAFFIC_PROVIDER
    COLUMN_MAP = dict(DEFAULT_COLUMN_MAP)
    DEPOT_SELECTOR = dict(DEFAULT_DEPOT_SELECTOR)
    FORCE_DEPOT_ZERO_DEMAND = DEFAULT_FORCE_DEPOT_ZERO_DEMAND
    VEHICLE_CAPACITIES_OVERRIDE = DEFAULT_VEHICLE_CAPACITIES_OVERRIDE
    ENABLE_CAPACITY_CONSTRAINT = DEFAULT_ENABLE_CAPACITY_CONSTRAINT
    MAX_ROUTE_DISTANCE_M = DEFAULT_MAX_ROUTE_DISTANCE_M
    MAX_STOPS_PER_VEHICLE = DEFAULT_MAX_STOPS_PER_VEHICLE
    ALLOW_NODE_DROPPING = DEFAULT_ALLOW_NODE_DROPPING
    DROP_NODE_PENALTY = DEFAULT_DROP_NODE_PENALTY
    SEARCH_TIME_LIMIT_SECONDS = DEFAULT_SEARCH_TIME_LIMIT_SECONDS
    FIRST_SOLUTION_STRATEGY = DEFAULT_FIRST_SOLUTION_STRATEGY
    LOCAL_SEARCH_METAHEURISTIC = DEFAULT_LOCAL_SEARCH_METAHEURISTIC


def to_optional_int(value, key_name):
    if value is None:
        return None
    converted = int(value)
    if converted < 0:
        raise ValueError(f"{key_name} must be >= 0, got {value}.")
    return converted


def resolve_config_path(config_path):
    config_file = Path(config_path).expanduser()
    if config_file.is_absolute():
        return config_file

    candidate_paths = [
        Path.cwd() / config_file,
        Path.cwd() / "DATA" / config_file,
    ]
    for candidate in candidate_paths:
        if candidate.exists():
            return candidate.resolve()
    return candidate_paths[0]


def resolve_csv_path(csv_path, config_file_path=None):
    csv_file = Path(csv_path).expanduser()
    if csv_file.is_absolute():
        return csv_file

    candidate_paths = []
    if config_file_path is not None:
        candidate_paths.append(config_file_path.parent / csv_file)
    candidate_paths.extend(
        [
            Path.cwd() / csv_file,
            Path.cwd() / "DATA" / csv_file,
        ]
    )

    for candidate in candidate_paths:
        if candidate.exists():
            return candidate.resolve()
    return candidate_paths[0] if candidate_paths else csv_file


def find_available_dataset_files(extension):
    matches = []
    search_dirs = [Path.cwd() / "DATA", Path.cwd()]
    for search_dir in search_dirs:
        if search_dir.exists():
            matches.extend(sorted(search_dir.glob(f"*.{extension}")))
    return matches


def load_json_config(config_path):
    config_file = Path(config_path)
    if not config_file.exists():
        raise FileNotFoundError(f"Config file not found: {config_file.resolve()}")

    with config_file.open("r", encoding="utf-8") as handle:
        config = json.load(handle)

    if not isinstance(config, dict):
        raise ValueError("Config file must contain a JSON object.")
    return config


def slugify_name(value):
    slug = "".join(char if char.isalnum() else "_" for char in str(value).strip())
    slug = slug.strip("_").lower()
    while "__" in slug:
        slug = slug.replace("__", "_")
    return slug or "dataset"


def discover_dataset_runs():
    """
    Build runnable dataset targets from config files and loose CSV files.

    Priority:
    1) config-driven datasets (*.json with dataset.csv_path)
    2) CSV files not already referenced by discovered configs
    """
    dataset_runs = []
    used_csv_paths = set()
    seen_signatures = set()
    seen_names = set()

    for config_path in find_available_dataset_files("json"):
        if not config_path.name.lower().endswith(".json"):
            continue
        if "example" in config_path.name.lower():
            continue

        try:
            config = load_json_config(config_path)
        except (json.JSONDecodeError, ValueError):
            continue

        dataset_cfg = config.get("dataset")
        if not isinstance(dataset_cfg, dict):
            continue

        csv_path_value = dataset_cfg.get("csv_path")
        if not csv_path_value:
            continue

        resolved_csv_path = resolve_csv_path(csv_path_value, config_path)
        csv_signature = (
            str(resolved_csv_path.resolve()).lower()
            if resolved_csv_path.exists()
            else str(csv_path_value).lower()
        )
        if resolved_csv_path.exists():
            used_csv_paths.add(str(resolved_csv_path.resolve()).lower())

        dataset_name = config_path.stem
        if dataset_name.lower().endswith("_config"):
            dataset_name = dataset_name[:-7]
        dataset_name_key = dataset_name.lower()
        if dataset_name_key in seen_names:
            continue

        run_signature = ("config", dataset_name_key, csv_signature)
        if run_signature in seen_signatures:
            continue
        seen_signatures.add(run_signature)
        seen_names.add(dataset_name_key)

        dataset_runs.append(
            {
                "name": dataset_name,
                "config_path": config_path.resolve(),
                "csv_override": None,
                "search_blob": " ".join(
                    [
                        dataset_name.lower(),
                        config_path.name.lower(),
                        str(csv_path_value).lower(),
                    ]
                ),
            }
        )

    for csv_path in find_available_dataset_files("csv"):
        resolved_csv_path = csv_path.resolve()
        csv_key = str(resolved_csv_path).lower()
        if csv_key in used_csv_paths:
            continue

        dataset_name = csv_path.stem
        dataset_name_key = dataset_name.lower()
        if dataset_name_key in seen_names:
            continue

        run_signature = ("csv", dataset_name_key, csv_key)
        if run_signature in seen_signatures:
            continue
        seen_signatures.add(run_signature)
        seen_names.add(dataset_name_key)

        dataset_runs.append(
            {
                "name": dataset_name,
                "config_path": None,
                "csv_override": str(resolved_csv_path),
                "search_blob": " ".join(
                    [
                        dataset_name.lower(),
                        csv_path.name.lower(),
                    ]
                ),
            }
        )

    dataset_runs.sort(key=lambda item: item["name"].lower())
    return dataset_runs


def filter_dataset_runs(dataset_runs, query):
    lowered = query.strip().lower()
    if not lowered:
        return dataset_runs
    return [run for run in dataset_runs if lowered in run["search_blob"]]


def build_run_plan(args):
    """
    Resolve what to run.

    - If --config/--csv is provided: run a single explicit dataset.
    - Else if --dataset is provided: run matching discovered datasets.
    - Else default to all discovered datasets (for quick IDE Run-button usage).
    """
    if args.config or args.csv:
        config_path = resolve_config_path(args.config) if args.config else None
        dataset_name_source = (
            Path(args.config).stem
            if args.config
            else Path(args.csv).stem
            if args.csv
            else "dataset"
        )
        return [
            {
                "name": dataset_name_source.replace("_config", ""),
                "config_path": config_path,
                "csv_override": args.csv,
                "search_blob": dataset_name_source.lower(),
            }
        ]

    discovered_runs = discover_dataset_runs()
    if not discovered_runs:
        return [
            {
                "name": "default",
                "config_path": None,
                "csv_override": None,
                "search_blob": "default",
            }
        ]

    if args.dataset:
        filtered_runs = filter_dataset_runs(discovered_runs, args.dataset)
        if not filtered_runs:
            available = ", ".join(run["name"] for run in discovered_runs)
            raise ValueError(
                f"No datasets matched --dataset '{args.dataset}'. Available: {available}"
            )
        return filtered_runs

    if args.all_data:
        return discovered_runs

    return discovered_runs


def build_vehicle_capacities():
    if VEHICLE_CAPACITIES_OVERRIDE is not None:
        if len(VEHICLE_CAPACITIES_OVERRIDE) != NUM_VEHICLES:
            raise ValueError(
                "vehicles.capacities length must match vehicles.count. "
                f"Got {len(VEHICLE_CAPACITIES_OVERRIDE)} vs {NUM_VEHICLES}."
            )
        return VEHICLE_CAPACITIES_OVERRIDE
    return [VEHICLE_CAPACITY] * NUM_VEHICLES


def apply_runtime_config(config, csv_override=None, disable_auto_open=False):
    global CSV_PATH
    global NUM_VEHICLES
    global VEHICLE_CAPACITY
    global ROUTE_BALANCE_COEFFICIENT
    global AUTO_OPEN_MAP
    global MAPBOX_ACCESS_TOKEN
    global TRAFFIC_PROVIDER
    global COLUMN_MAP
    global DEPOT_SELECTOR
    global FORCE_DEPOT_ZERO_DEMAND
    global VEHICLE_CAPACITIES_OVERRIDE
    global ENABLE_CAPACITY_CONSTRAINT
    global MAX_ROUTE_DISTANCE_M
    global MAX_STOPS_PER_VEHICLE
    global ALLOW_NODE_DROPPING
    global DROP_NODE_PENALTY
    global SEARCH_TIME_LIMIT_SECONDS
    global FIRST_SOLUTION_STRATEGY
    global LOCAL_SEARCH_METAHEURISTIC

    dataset_cfg = config.get("dataset", {})
    vehicles_cfg = config.get("vehicles", {})
    routing_cfg = config.get("routing", {})
    constraints_cfg = config.get("constraints", {})
    output_cfg = config.get("output", {})
    search_cfg = config.get("search", {})

    CSV_PATH = str(csv_override or dataset_cfg.get("csv_path", CSV_PATH))

    user_column_map = dataset_cfg.get("column_map")
    if user_column_map is not None:
        if not isinstance(user_column_map, dict):
            raise ValueError("dataset.column_map must be an object.")
        COLUMN_MAP = {**COLUMN_MAP, **user_column_map}

    user_depot_selector = dataset_cfg.get("depot_selector")
    if user_depot_selector is not None:
        if not isinstance(user_depot_selector, dict):
            raise ValueError("dataset.depot_selector must be an object.")
        depot_by = user_depot_selector.get("by")
        if depot_by not in {"id", "row_index", "name"}:
            raise ValueError(
                "dataset.depot_selector.by must be one of: id, row_index, name."
            )
        if "value" not in user_depot_selector:
            raise ValueError("dataset.depot_selector.value is required.")
        DEPOT_SELECTOR = {
            "by": depot_by,
            "value": user_depot_selector.get("value"),
        }

    FORCE_DEPOT_ZERO_DEMAND = bool(
        dataset_cfg.get("force_depot_zero_demand", FORCE_DEPOT_ZERO_DEMAND)
    )

    if "count" in vehicles_cfg:
        NUM_VEHICLES = int(vehicles_cfg["count"])
        if NUM_VEHICLES <= 0:
            raise ValueError("vehicles.count must be a positive integer.")

    if "capacity" in vehicles_cfg:
        VEHICLE_CAPACITY = int(vehicles_cfg["capacity"])
        if VEHICLE_CAPACITY <= 0:
            raise ValueError("vehicles.capacity must be a positive integer.")

    if "capacities" in vehicles_cfg:
        capacities = vehicles_cfg["capacities"]
        if capacities is None:
            VEHICLE_CAPACITIES_OVERRIDE = None
        else:
            if not isinstance(capacities, list) or len(capacities) == 0:
                raise ValueError("vehicles.capacities must be a non-empty array.")
            VEHICLE_CAPACITIES_OVERRIDE = [int(capacity) for capacity in capacities]
            if any(capacity <= 0 for capacity in VEHICLE_CAPACITIES_OVERRIDE):
                raise ValueError("Every value in vehicles.capacities must be > 0.")
            NUM_VEHICLES = len(VEHICLE_CAPACITIES_OVERRIDE)

    if "route_balance_coefficient" in routing_cfg:
        ROUTE_BALANCE_COEFFICIENT = int(routing_cfg["route_balance_coefficient"])
        if ROUTE_BALANCE_COEFFICIENT < 0:
            raise ValueError("routing.route_balance_coefficient must be >= 0.")

    if "mapbox_access_token" in routing_cfg:
        MAPBOX_ACCESS_TOKEN = str(routing_cfg["mapbox_access_token"]).strip()

    if "traffic_provider" in routing_cfg:
        TRAFFIC_PROVIDER = str(routing_cfg["traffic_provider"]).strip().lower()
        if TRAFFIC_PROVIDER not in {"auto", "mapbox", "osrm", "haversine"}:
            raise ValueError(
                "routing.traffic_provider must be one of: auto, mapbox, osrm, haversine."
            )

    if TRAFFIC_PROVIDER == "auto":
        TRAFFIC_PROVIDER = "mapbox" if MAPBOX_ACCESS_TOKEN else "osrm"

    if "time_limit_seconds" in search_cfg:
        SEARCH_TIME_LIMIT_SECONDS = int(search_cfg["time_limit_seconds"])
        if SEARCH_TIME_LIMIT_SECONDS <= 0:
            raise ValueError("search.time_limit_seconds must be > 0.")

    if "first_solution_strategy" in search_cfg:
        FIRST_SOLUTION_STRATEGY = str(search_cfg["first_solution_strategy"]).strip().upper()

    if "local_search_metaheuristic" in search_cfg:
        LOCAL_SEARCH_METAHEURISTIC = str(
            search_cfg["local_search_metaheuristic"]
        ).strip().upper()

    ENABLE_CAPACITY_CONSTRAINT = bool(
        constraints_cfg.get("capacity_enabled", ENABLE_CAPACITY_CONSTRAINT)
    )
    MAX_ROUTE_DISTANCE_M = to_optional_int(
        constraints_cfg.get("max_route_distance_m", MAX_ROUTE_DISTANCE_M),
        "constraints.max_route_distance_m",
    )
    MAX_STOPS_PER_VEHICLE = to_optional_int(
        constraints_cfg.get("max_stops_per_vehicle", MAX_STOPS_PER_VEHICLE),
        "constraints.max_stops_per_vehicle",
    )
    ALLOW_NODE_DROPPING = bool(
        constraints_cfg.get("allow_node_dropping", ALLOW_NODE_DROPPING)
    )
    DROP_NODE_PENALTY = int(constraints_cfg.get("drop_node_penalty", DROP_NODE_PENALTY))
    if DROP_NODE_PENALTY <= 0:
        raise ValueError("constraints.drop_node_penalty must be > 0.")

    AUTO_OPEN_MAP = bool(output_cfg.get("auto_open_map", AUTO_OPEN_MAP))
    if disable_auto_open:
        AUTO_OPEN_MAP = False


def validate_and_prepare_dataframe(raw_df):
    lat_col = COLUMN_MAP.get("lat")
    lon_col = COLUMN_MAP.get("lon")
    demand_col = COLUMN_MAP.get("demand")
    id_col = COLUMN_MAP.get("id")
    name_col = COLUMN_MAP.get("name")

    missing_columns = []
    required_mapping = {
        "lat": lat_col,
        "lon": lon_col,
        "demand": demand_col,
    }
    for canonical_name, source_col in required_mapping.items():
        if source_col is None:
            missing_columns.append(f"{canonical_name}=<not mapped>")
        elif source_col not in raw_df.columns:
            missing_columns.append(f"{canonical_name}={source_col}")
    if missing_columns:
        raise ValueError(
            "Missing required mapped columns in CSV: "
            f"{missing_columns}"
        )

    df = pd.DataFrame(index=raw_df.index)
    if id_col is not None and id_col in raw_df.columns:
        df["id"] = raw_df[id_col]
    else:
        df["id"] = list(range(len(raw_df)))

    if name_col is not None and name_col in raw_df.columns:
        df["name"] = raw_df[name_col].fillna("").astype(str)
    else:
        df["name"] = df["id"].apply(lambda value: f"Stop {value}")
    df["name"] = df["name"].replace("", pd.NA).fillna(df["id"].apply(lambda value: f"Stop {value}"))

    df["lat"] = pd.to_numeric(raw_df[lat_col], errors="coerce")
    df["lon"] = pd.to_numeric(raw_df[lon_col], errors="coerce")
    demand_series = pd.to_numeric(raw_df[demand_col], errors="coerce")

    if df["lat"].isna().any() or df["lon"].isna().any() or demand_series.isna().any():
        raise ValueError(
            "lat/lon/demand columns contain non-numeric or missing values after mapping."
        )

    if (demand_series < 0).any():
        raise ValueError("Negative demand values are not supported in this model.")

    df["demand"] = demand_series.astype(int)
    return df.reset_index(drop=True)


def resolve_depot_row_index(df):
    selector_mode = str(DEPOT_SELECTOR.get("by", "id")).strip().lower()
    selector_value = DEPOT_SELECTOR.get("value", 0)

    if selector_mode == "row_index":
        row_index = int(selector_value)
        if row_index < 0 or row_index >= len(df):
            raise ValueError(
                f"dataset.depot_selector row_index out of range: {row_index}."
            )
        return row_index

    if selector_mode == "name":
        matches = df.index[df["name"].astype(str) == str(selector_value)].tolist()
    else:
        matches = df.index[df["id"] == selector_value].tolist()
        if not matches:
            matches = df.index[df["id"].astype(str) == str(selector_value)].tolist()

    if not matches:
        raise ValueError(
            "Could not find depot row using dataset.depot_selector "
            f"{DEPOT_SELECTOR}."
        )
    if len(matches) > 1:
        print(
            "Warning: Multiple depot matches found; using the first match at row "
            f"{matches[0]}."
        )
    return int(matches[0])


def move_depot_to_first(df):
    depot_row_idx = resolve_depot_row_index(df)
    if depot_row_idx == 0:
        ordered_df = df.copy()
    else:
        ordered_df = pd.concat(
            [df.iloc[[depot_row_idx]], df.drop(index=depot_row_idx)],
            ignore_index=True,
        )

    if FORCE_DEPOT_ZERO_DEMAND:
        ordered_df.loc[0, "demand"] = 0
    if not str(ordered_df.loc[0, "name"]).strip():
        ordered_df.loc[0, "name"] = "Depot"

    return ordered_df.reset_index(drop=True)


def resolve_first_solution_strategy():
    strategy_name = FIRST_SOLUTION_STRATEGY.upper()
    if not hasattr(routing_enums_pb2.FirstSolutionStrategy, strategy_name):
        raise ValueError(
            "Invalid search.first_solution_strategy: "
            f"{strategy_name}. See OR-Tools FirstSolutionStrategy enum names."
        )
    return getattr(routing_enums_pb2.FirstSolutionStrategy, strategy_name)


def resolve_local_search_metaheuristic():
    strategy_name = LOCAL_SEARCH_METAHEURISTIC.upper()
    if not hasattr(routing_enums_pb2.LocalSearchMetaheuristic, strategy_name):
        raise ValueError(
            "Invalid search.local_search_metaheuristic: "
            f"{strategy_name}. See OR-Tools LocalSearchMetaheuristic enum names."
        )
    return getattr(routing_enums_pb2.LocalSearchMetaheuristic, strategy_name)


def haversine_km(lat1, lon1, lat2, lon2):
    """Return great-circle distance in kilometers."""
    r = 6371.0
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = (
        sin(dlat / 2) ** 2
        + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    )
    c = 2 * atan2(sqrt(a), sqrt(1 - a))
    return r * c


def build_haversine_distance_matrix(df: pd.DataFrame):
    """Build integer distance matrix in meters using straight-line distance."""
    coords = list(zip(df["lat"], df["lon"]))
    n = len(coords)
    matrix = []
    for i in range(n):
        row = []
        for j in range(n):
            if i == j:
                row.append(0)
            else:
                km = haversine_km(coords[i][0], coords[i][1], coords[j][0], coords[j][1])
                row.append(int(km * 1000))  # meters
        matrix.append(row)
    return matrix


def format_osrm_coordinates(coords):
    return ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in coords)


def format_mapbox_coordinates(coords):
    return ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in coords)


def to_int_matrix(matrix):
    """Convert matrix values to integers, treating nulls as zero."""
    return [[0 if value is None else int(value) for value in row] for row in matrix]


def fetch_mapbox_matrix(coords, profile, annotations):
    """Fetch a matrix from Mapbox for the given profile and annotation fields."""
    coord_string = format_mapbox_coordinates(coords)
    url = f"{MAPBOX_BASE_URL}/directions-matrix/v1/mapbox/{profile}/{coord_string}"

    response = requests.get(
        url,
        params={
            "annotations": annotations,
            "access_token": MAPBOX_ACCESS_TOKEN,
        },
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    payload = response.json()
    if payload.get("code") != "Ok":
        raise ValueError(f"Mapbox matrix error: {payload}")
    return payload


def build_mapbox_matrices(df: pd.DataFrame):
    """
    Build live + static duration matrices and distance matrix from Mapbox.

    - live_duration_matrix_s: driving-traffic duration matrix in seconds
    - static_duration_matrix_s: driving duration matrix in seconds
    - distance_matrix_m: distance matrix in meters (from driving-traffic call)
    """
    if not MAPBOX_ACCESS_TOKEN:
        raise ValueError("MAPBOX_ACCESS_TOKEN is not set.")

    coords = list(zip(df["lat"], df["lon"]))
    traffic_payload = fetch_mapbox_matrix(
        coords=coords,
        profile="driving-traffic",
        annotations="duration,distance",
    )
    static_payload = fetch_mapbox_matrix(
        coords=coords,
        profile="driving",
        annotations="duration",
    )

    live_durations = traffic_payload.get("durations")
    static_durations = static_payload.get("durations")
    distances = traffic_payload.get("distances")
    if not live_durations or not static_durations or not distances:
        raise ValueError("Mapbox response missing durations/distances.")

    return {
        "live_duration_matrix_s": to_int_matrix(live_durations),
        "static_duration_matrix_s": to_int_matrix(static_durations),
        "distance_matrix_m": to_int_matrix(distances),
    }


def build_osrm_distance_matrix(df: pd.DataFrame):
    """Build road distance matrix in meters using OSRM."""
    coords = list(zip(df["lat"], df["lon"]))
    coord_string = format_osrm_coordinates(coords)
    url = f"{OSRM_BASE_URL}/table/v1/driving/{coord_string}"

    response = requests.get(
        url,
        params={"annotations": "distance"},
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    payload = response.json()
    distances = payload.get("distances")
    if not distances:
        raise ValueError("OSRM response did not include distances.")

    return [
        [0 if value is None else int(value) for value in row]
        for row in distances
    ]


def build_routing_matrices(df: pd.DataFrame):
    """
    Return matrices and metadata for optimization + reporting.

    - cost_matrix: objective used by OR-Tools
    - distance_matrix_m: distance reporting (meters)
    - cost_unit: 'seconds' (traffic mode) or 'meters'
    - provider: matrix provider used
    - live_duration_matrix_s / static_duration_matrix_s: optional comparison data
    """
    provider_preference = TRAFFIC_PROVIDER

    if provider_preference == "mapbox":
        try:
            mapbox_bundle = build_mapbox_matrices(df)
            print("Using live-traffic travel times from Mapbox for optimization.")
            return {
                "cost_matrix": mapbox_bundle["live_duration_matrix_s"],
                "distance_matrix_m": mapbox_bundle["distance_matrix_m"],
                "cost_unit": "seconds",
                "provider": "mapbox",
                "live_duration_matrix_s": mapbox_bundle["live_duration_matrix_s"],
                "static_duration_matrix_s": mapbox_bundle["static_duration_matrix_s"],
            }
        except (requests.RequestException, ValueError) as exc:
            print(
                "Warning: Could not fetch Mapbox traffic matrix; "
                f"falling back to OSRM distance matrix. ({exc})"
            )

    if provider_preference in {"mapbox", "osrm"}:
        try:
            distance_matrix_m = build_osrm_distance_matrix(df)
            return {
                "cost_matrix": distance_matrix_m,
                "distance_matrix_m": distance_matrix_m,
                "cost_unit": "meters",
                "provider": "osrm",
                "live_duration_matrix_s": None,
                "static_duration_matrix_s": None,
            }
        except (requests.RequestException, ValueError) as exc:
            print(
                "Warning: Could not fetch road distances; "
                f"falling back to straight-line distances. ({exc})"
            )

    distance_matrix_m = build_haversine_distance_matrix(df)
    return {
        "cost_matrix": distance_matrix_m,
        "distance_matrix_m": distance_matrix_m,
        "cost_unit": "meters",
        "provider": "haversine",
        "live_duration_matrix_s": None,
        "static_duration_matrix_s": None,
    }


def get_mapbox_road_geometry(start, end):
    """Return road geometry from Mapbox driving-traffic profile."""
    if not MAPBOX_ACCESS_TOKEN:
        raise ValueError("MAPBOX_ACCESS_TOKEN is not set.")

    coord_string = format_mapbox_coordinates([start, end])
    url = f"{MAPBOX_BASE_URL}/directions/v5/mapbox/driving-traffic/{coord_string}"
    response = requests.get(
        url,
        params={
            "overview": "full",
            "geometries": "geojson",
            "access_token": MAPBOX_ACCESS_TOKEN,
        },
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    payload = response.json()
    if payload.get("code") != "Ok":
        raise ValueError(f"Mapbox directions error: {payload}")

    routes = payload.get("routes")
    if not routes:
        raise ValueError("Mapbox response did not include routes.")

    geometry = routes[0]["geometry"]["coordinates"]
    return [(lat, lon) for lon, lat in geometry]


def get_osrm_road_geometry(start, end):
    """Return road geometry from OSRM."""
    coord_string = format_osrm_coordinates([start, end])
    request_errors = []
    for base_url in build_osrm_geometry_base_urls():
        try:
            response = requests.get(
                f"{base_url}/route/v1/driving/{coord_string}",
                params={"overview": "full", "geometries": "geojson"},
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            payload = response.json()
            routes = payload.get("routes")
            if routes:
                geometry = routes[0]["geometry"]["coordinates"]
                return [(lat, lon) for lon, lat in geometry]
            request_errors.append(f"{base_url}: routes missing")
        except (requests.RequestException, ValueError) as exc:
            request_errors.append(f"{base_url}: {exc}")
    raise ValueError(
        "OSRM route geometry request failed across configured base URLs. "
        + " | ".join(request_errors)
    )


def get_mapbox_route_geometry(stops):
    """Return full route geometry from Mapbox for ordered waypoints."""
    if not MAPBOX_ACCESS_TOKEN:
        raise ValueError("MAPBOX_ACCESS_TOKEN is not set.")

    coord_string = format_mapbox_coordinates(stops)
    url = f"{MAPBOX_BASE_URL}/directions/v5/mapbox/driving-traffic/{coord_string}"
    response = requests.get(
        url,
        params={
            "overview": "full",
            "geometries": "geojson",
            "access_token": MAPBOX_ACCESS_TOKEN,
        },
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    payload = response.json()
    if payload.get("code") != "Ok":
        raise ValueError(f"Mapbox directions error: {payload}")

    routes = payload.get("routes")
    if not routes:
        raise ValueError("Mapbox response did not include routes.")

    geometry = routes[0]["geometry"]["coordinates"]
    return [(lat, lon) for lon, lat in geometry]


def build_osrm_geometry_base_urls():
    """Return de-duplicated OSRM base URLs used for map geometry fallback."""
    candidates = [OSRM_BASE_URL] + OSRM_GEOMETRY_FALLBACK_BASE_URLS
    deduped = []
    for value in candidates:
        normalized = str(value).strip().rstrip("/")
        if normalized and normalized not in deduped:
            deduped.append(normalized)
    return deduped


def get_osrm_route_geometry(stops):
    """Return full route geometry from OSRM for ordered waypoints."""
    coord_string = format_osrm_coordinates(stops)
    request_errors = []
    for base_url in build_osrm_geometry_base_urls():
        try:
            response = requests.get(
                f"{base_url}/route/v1/driving/{coord_string}",
                params={"overview": "full", "geometries": "geojson"},
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            payload = response.json()
            routes = payload.get("routes")
            if routes:
                geometry = routes[0]["geometry"]["coordinates"]
                return [(lat, lon) for lon, lat in geometry]
            request_errors.append(f"{base_url}: routes missing")
        except (requests.RequestException, ValueError) as exc:
            request_errors.append(f"{base_url}: {exc}")
    raise ValueError(
        "OSRM full-route geometry request failed across configured base URLs. "
        + " | ".join(request_errors)
    )


def build_geometry_provider_order(optimization_provider):
    """
    Build map geometry provider order independent of optimization provider.

    Even if optimization falls back to haversine, map rendering should still
    try real road geometry first.
    """
    provider = str(optimization_provider or "").strip().lower()
    if provider == "mapbox":
        ordered = ["mapbox", "osrm"]
    elif provider == "osrm":
        ordered = ["osrm", "mapbox"]
    else:
        ordered = ["osrm", "mapbox"]

    if not MAPBOX_ACCESS_TOKEN:
        ordered = [name for name in ordered if name != "mapbox"]

    ordered.append("straight")
    deduped = []
    for name in ordered:
        if name not in deduped:
            deduped.append(name)
    return deduped


def get_road_geometry(start, end, cache, provider_order, provider_failures):
    """Return road-following geometry using provider fallback before straight lines."""
    rounded_key = (
        round(start[0], 6),
        round(start[1], 6),
        round(end[0], 6),
        round(end[1], 6),
    )

    for provider in provider_order:
        cache_key = (provider,) + rounded_key
        if cache_key in cache:
            return cache[cache_key], provider

        try:
            if provider == "mapbox":
                points = get_mapbox_road_geometry(start, end)
            elif provider == "osrm":
                points = get_osrm_road_geometry(start, end)
            else:
                points = [start, end]
            cache[cache_key] = points
            return points, provider
        except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
            if provider not in provider_failures:
                print(
                    f"Warning: Could not fetch {provider.upper()} road geometry; "
                    f"trying fallback geometry provider. ({exc})"
                )
                provider_failures.add(provider)

    points = [start, end]
    cache[("straight",) + rounded_key] = points
    return points, "straight"


def get_segmented_route_geometry(stops, cache, provider_order, provider_failures):
    """
    Build route geometry leg-by-leg.

    This is more tolerant than full-route requests and can still produce
    road-following geometry for most legs when one provider call fails.
    """
    if len(stops) <= 1:
        return list(stops), "straight"

    merged_points = []
    provider_counts = {}
    for index in range(len(stops) - 1):
        start = stops[index]
        end = stops[index + 1]
        leg_points, leg_provider = get_road_geometry(
            start,
            end,
            cache,
            provider_order,
            provider_failures,
        )
        provider_counts[leg_provider] = provider_counts.get(leg_provider, 0) + 1

        if not leg_points:
            continue
        if merged_points and leg_points[0] == merged_points[-1]:
            merged_points.extend(leg_points[1:])
        else:
            merged_points.extend(leg_points)

    if not merged_points:
        return list(stops), "straight"

    if len(provider_counts) == 1:
        return merged_points, next(iter(provider_counts))
    return merged_points, "mixed"


def get_route_geometry(stops, cache, provider_order, provider_failures):
    """
    Return full route geometry for ordered stops with provider fallback.

    Returns a tuple: (geometry_points, provider_used).
    """
    rounded_stops = tuple((round(lat, 6), round(lon, 6)) for lat, lon in stops)

    full_route_providers = [name for name in provider_order if name != "straight"]
    for provider in full_route_providers:
        cache_key = (provider, rounded_stops)
        if cache_key in cache:
            return cache[cache_key], provider

        try:
            if provider == "mapbox":
                points = get_mapbox_route_geometry(stops)
            elif provider == "osrm":
                points = get_osrm_route_geometry(stops)
            else:
                points = list(stops)
            cache[cache_key] = points
            return points, provider
        except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
            if provider not in provider_failures:
                print(
                    f"Warning: Could not fetch {provider.upper()} full-route geometry; "
                    f"trying fallback geometry provider. ({exc})"
                )
                provider_failures.add(provider)

    segmented_notice_key = "__segmented_geometry_notice__"
    if segmented_notice_key not in provider_failures:
        print(
            "Info: Full-route geometry failed; trying per-leg road geometry fallback."
        )
        provider_failures.add(segmented_notice_key)

    points, provider_used = get_segmented_route_geometry(
        stops,
        cache,
        provider_order,
        provider_failures,
    )
    cache[("segmented", rounded_stops)] = points
    return points, provider_used


def build_route_colors(route_count):
    """Create enough distinct route colors for medium/large vehicle fleets."""
    base_palette = [
        "#e63946",
        "#1d4ed8",
        "#2a9d8f",
        "#f59e0b",
        "#e11d48",
        "#7c3aed",
        "#0f766e",
        "#dc2626",
        "#0891b2",
        "#84cc16",
        "#c2410c",
        "#2563eb",
        "#be185d",
        "#0d9488",
        "#4f46e5",
        "#65a30d",
        "#b91c1c",
        "#7e22ce",
    ]
    if route_count <= 0:
        return ["#1d4ed8"]
    if route_count <= len(base_palette):
        return base_palette[:route_count]

    colors = list(base_palette)
    while len(colors) < route_count:
        index = len(colors)
        hue = (0.618033988749895 * index) % 1.0
        saturation = 0.72 if index % 2 == 0 else 0.62
        lightness = 0.52 if index % 3 else 0.44
        red, green, blue = colorsys.hls_to_rgb(hue, lightness, saturation)
        color = "#{:02x}{:02x}{:02x}".format(
            int(red * 255),
            int(green * 255),
            int(blue * 255),
        )
        if color not in colors:
            colors.append(color)
            continue

        hue = (hue + 0.11) % 1.0
        red, green, blue = colorsys.hls_to_rgb(hue, lightness, saturation)
        colors.append(
            "#{:02x}{:02x}{:02x}".format(
                int(red * 255),
                int(green * 255),
                int(blue * 255),
            )
        )
    return colors


def load_data(csv_path: str):
    raw_df = pd.read_csv(csv_path)
    df = validate_and_prepare_dataframe(raw_df)
    df = move_depot_to_first(df)

    matrix_bundle = build_routing_matrices(df)
    demands = df["demand"].astype(int).tolist()
    vehicle_capacities = build_vehicle_capacities()

    data = {
        "df": df,
        "cost_matrix": matrix_bundle["cost_matrix"],
        "distance_matrix_m": matrix_bundle["distance_matrix_m"],
        "cost_unit": matrix_bundle["cost_unit"],
        "provider": matrix_bundle["provider"],
        "live_duration_matrix_s": matrix_bundle.get("live_duration_matrix_s"),
        "static_duration_matrix_s": matrix_bundle.get("static_duration_matrix_s"),
        "demands": demands,
        "vehicle_capacities": vehicle_capacities,
        "num_vehicles": NUM_VEHICLES,
        "depot": 0,
        "capacity_constraint_enabled": ENABLE_CAPACITY_CONSTRAINT,
    }
    return data


def solve_vrp(data):
    manager = pywrapcp.RoutingIndexManager(
        len(data["cost_matrix"]),
        data["num_vehicles"],
        data["depot"],
    )
    routing = pywrapcp.RoutingModel(manager)

    def distance_callback(from_index, to_index):
        from_node = manager.IndexToNode(from_index)
        to_node = manager.IndexToNode(to_index)
        return data["cost_matrix"][from_node][to_node]

    transit_callback_index = routing.RegisterTransitCallback(distance_callback)

    # Objective function: minimize total travel cost (time in traffic mode, distance otherwise).
    routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)

    if data.get("capacity_constraint_enabled", True):
        def demand_callback(from_index):
            from_node = manager.IndexToNode(from_index)
            return data["demands"][from_node]

        demand_callback_index = routing.RegisterUnaryTransitCallback(demand_callback)

        # Capacity constraint: cumulative delivered demand per vehicle cannot exceed capacity.
        routing.AddDimensionWithVehicleCapacity(
            demand_callback_index,
            0,  # no slack
            data["vehicle_capacities"],
            True,  # start cumul at zero
            "Capacity",
        )

    # Route balancing: penalize large spread between shortest and longest route costs.
    # This keeps routes from becoming extremely uneven while preserving primary objective.
    max_route_cost = max(1, int(sum(max(row) for row in data["cost_matrix"])) * 2)
    routing.AddDimension(
        transit_callback_index,
        0,  # no slack
        max_route_cost,
        True,  # start cumul at zero
        "RouteBalance",
    )
    route_balance_dimension = routing.GetDimensionOrDie("RouteBalance")
    if ROUTE_BALANCE_COEFFICIENT > 0:
        route_balance_dimension.SetGlobalSpanCostCoefficient(ROUTE_BALANCE_COEFFICIENT)

    if MAX_ROUTE_DISTANCE_M is not None:
        def distance_m_callback(from_index, to_index):
            from_node = manager.IndexToNode(from_index)
            to_node = manager.IndexToNode(to_index)
            return data["distance_matrix_m"][from_node][to_node]

        distance_m_callback_index = routing.RegisterTransitCallback(distance_m_callback)
        routing.AddDimension(
            distance_m_callback_index,
            0,  # no slack
            int(MAX_ROUTE_DISTANCE_M),
            True,
            "MaxDistanceMeters",
        )

    if MAX_STOPS_PER_VEHICLE is not None:
        def stop_count_callback(from_index):
            from_node = manager.IndexToNode(from_index)
            return 0 if from_node == data["depot"] else 1

        stop_count_callback_index = routing.RegisterUnaryTransitCallback(stop_count_callback)
        routing.AddDimensionWithVehicleCapacity(
            stop_count_callback_index,
            0,  # no slack
            [int(MAX_STOPS_PER_VEHICLE)] * data["num_vehicles"],
            True,
            "StopCount",
        )

    if ALLOW_NODE_DROPPING:
        for node in range(1, len(data["cost_matrix"])):
            routing.AddDisjunction(
                [manager.NodeToIndex(node)],
                int(DROP_NODE_PENALTY),
            )

    search_parameters = pywrapcp.DefaultRoutingSearchParameters()
    search_parameters.first_solution_strategy = resolve_first_solution_strategy()
    search_parameters.local_search_metaheuristic = resolve_local_search_metaheuristic()
    search_parameters.time_limit.seconds = SEARCH_TIME_LIMIT_SECONDS

    solution = routing.SolveWithParameters(search_parameters)
    return manager, routing, solution


def extract_routes(data, manager, routing, solution):
    if solution is None:
        return None

    all_routes = []
    capacity_dimension = (
        routing.GetDimensionOrDie("Capacity")
        if data.get("capacity_constraint_enabled", True)
        else None
    )
    df = data["df"]
    live_duration_matrix_s = data.get("live_duration_matrix_s")
    static_duration_matrix_s = data.get("static_duration_matrix_s")
    has_traffic_comparison = (
        live_duration_matrix_s is not None and static_duration_matrix_s is not None
    )

    for vehicle_id in range(data["num_vehicles"]):
        index = routing.Start(vehicle_id)
        route = []
        route_cost = 0
        route_distance_m = 0
        route_live_duration_s = 0
        route_static_duration_s = 0
        route_demand = 0
        served_stop_count = 0
        route_legs = []
        vehicle_capacity = data["vehicle_capacities"][vehicle_id]

        while not routing.IsEnd(index):
            node = manager.IndexToNode(index)
            if capacity_dimension is not None:
                cumulative_assigned_demand = solution.Value(
                    capacity_dimension.CumulVar(index)
                )
            else:
                cumulative_assigned_demand = route_demand
            demand_value = int(df.loc[node, "demand"])
            delivered_quantity = demand_value if node != DEPOT_ID else 0
            if node != DEPOT_ID:
                route_demand += delivered_quantity
                served_stop_count += 1

            route.append({
                "node": node,
                "name": df.loc[node, "name"],
                "lat": df.loc[node, "lat"],
                "lon": df.loc[node, "lon"],
                "demand": demand_value,
                "delivered_quantity": delivered_quantity,
                "cumulative_assigned_demand": cumulative_assigned_demand,
            })
            index = solution.Value(routing.NextVar(index))
            to_node = manager.IndexToNode(index)
            route_cost += data["cost_matrix"][node][to_node]
            route_distance_m += data["distance_matrix_m"][node][to_node]

            live_leg_s = None
            static_leg_s = None
            delay_leg_s = None
            delay_ratio = None
            if has_traffic_comparison:
                live_leg_s = live_duration_matrix_s[node][to_node]
                static_leg_s = static_duration_matrix_s[node][to_node]
                delay_leg_s = live_leg_s - static_leg_s
                delay_ratio = (live_leg_s / static_leg_s) if static_leg_s > 0 else 1.0
                route_live_duration_s += live_leg_s
                route_static_duration_s += static_leg_s

            route_legs.append({
                "from_node": node,
                "to_node": to_node,
                "distance_m": data["distance_matrix_m"][node][to_node],
                "live_duration_s": live_leg_s,
                "static_duration_s": static_leg_s,
                "delay_s": delay_leg_s,
                "delay_ratio": delay_ratio,
            })

        end_node = manager.IndexToNode(index)
        route.append({
            "node": end_node,
            "name": df.loc[end_node, "name"],
            "lat": df.loc[end_node, "lat"],
            "lon": df.loc[end_node, "lon"],
            "demand": int(df.loc[end_node, "demand"]),
            "delivered_quantity": 0,
            "cumulative_assigned_demand": (
                solution.Value(capacity_dimension.CumulVar(index))
                if capacity_dimension is not None
                else route_demand
            ),
        })

        # OR-Tools "Capacity" dimension tracks cumulative assigned delivery demand.
        # For delivery-style reporting, convert this into decreasing remaining load.
        remaining_load = route_demand
        for stop in route:
            stop["starting_load"] = route_demand
            stop["remaining_load_before_service"] = remaining_load
            remaining_load = max(0, remaining_load - stop["delivered_quantity"])
            stop["remaining_load_after_service"] = remaining_load

        remaining_load_at_return = route[-1]["remaining_load_after_service"] if route else 0

        route_record = {
            "vehicle_id": vehicle_id,
            "cost": route_cost,
            "distance_m": route_distance_m,
            "stops": route,
            "served_stop_count": served_stop_count,
            "route_demand": route_demand,
            "starting_load": route_demand,
            "vehicle_capacity": vehicle_capacity,
            "utilization_percent": (
                (route_demand / vehicle_capacity) * 100 if vehicle_capacity > 0 else 0
            ),
            "remaining_load_at_return": remaining_load_at_return,
            "legs": route_legs,
            "live_duration_s": route_live_duration_s if has_traffic_comparison else None,
            "static_duration_s": (
                route_static_duration_s if has_traffic_comparison else None
            ),
            "traffic_delay_s": (
                (route_live_duration_s - route_static_duration_s)
                if has_traffic_comparison
                else None
            ),
        }
        route_record["is_active"] = is_active_route(route_record)
        all_routes.append(route_record)

    active_routes = [route for route in all_routes if route["is_active"]]
    unused_vehicle_count = data["num_vehicles"] - len(active_routes)
    total_cost = sum(route["cost"] for route in active_routes)
    total_distance_m = sum(route["distance_m"] for route in active_routes)
    dropped_nodes = []
    for node in range(1, len(data["cost_matrix"])):
        index = manager.NodeToIndex(node)
        if solution.Value(routing.NextVar(index)) == index:
            dropped_nodes.append({
                "node": int(node),
                "name": str(df.loc[node, "name"]),
                "demand": int(df.loc[node, "demand"]),
            })

    result = {
        "provider": data["provider"],
        "cost_unit": data["cost_unit"],
        "total_cost": total_cost,
        "total_stop_count": len(df),
        "customer_stop_count": max(0, len(df) - 1),
        "has_traffic_comparison": has_traffic_comparison,
        "total_live_duration_s": (
            sum(route["live_duration_s"] for route in active_routes)
            if has_traffic_comparison
            else None
        ),
        "total_static_duration_s": (
            sum(route["static_duration_s"] for route in active_routes)
            if has_traffic_comparison
            else None
        ),
        "routes": active_routes,
        "all_routes": all_routes,
        "active_vehicle_count": len(active_routes),
        "unused_vehicle_count": unused_vehicle_count,
        "total_distance_m": total_distance_m,
        "total_demand_served": sum(route["route_demand"] for route in active_routes),
        "dropped_nodes": dropped_nodes,
        "capacity_constraint_enabled": data.get("capacity_constraint_enabled", True),
    }

    # KPI calculation for terminal summary and dashboard cards/tables.
    result["kpis"] = calculate_kpis(result)
    result["business_interpretation"] = build_business_interpretation(
        result, result["kpis"]
    )
    return result


def print_solution(result):
    if result is None:
        print("No solution found.")
        return

    provider = result.get("provider", "unknown")
    cost_unit = result.get("cost_unit", "meters")
    total_cost = result.get("total_cost", 0)
    has_traffic_comparison = result.get("has_traffic_comparison", False)
    kpis = result.get("kpis", calculate_kpis(result))

    if cost_unit == "seconds":
        print(f"\nOptimization objective (live traffic): {total_cost / 60:.1f} min")
    else:
        print(f"\nOptimization objective (distance): {total_cost / 1000:.2f} km")

    print(f"Provider: {provider}")
    print(
        f"Active vehicles: {kpis['active_vehicle_count']} | "
        f"Unused vehicles: {kpis['unused_vehicle_count']}"
    )
    print(f"Total delivery quantity served: {kpis['total_demand_served']}")
    dropped_nodes = result.get("dropped_nodes", [])
    print(
        f"Stops: total={result.get('total_stop_count', 0)} "
        f"(customers={result.get('customer_stop_count', 0)}, depot=1), "
        f"served_customers={kpis['total_served_stops']}, dropped={len(dropped_nodes)}"
    )
    print(
        "Capacity constraint: "
        + ("enabled" if result.get("capacity_constraint_enabled", True) else "disabled")
    )

    if has_traffic_comparison:
        total_live_min = result["total_live_duration_s"] / 60
        total_static_min = result["total_static_duration_s"] / 60
        total_delay_min = total_live_min - total_static_min
        total_delay_pct = (
            (total_delay_min / total_static_min) * 100 if total_static_min > 0 else 0
        )
        print(
            "Travel time comparison (chosen routes): "
            f"static {total_static_min:.1f} min vs "
            f"live {total_live_min:.1f} min "
            f"({total_delay_min:+.1f} min, {total_delay_pct:+.1f}%)"
        )
    else:
        print(
            "Traffic comparison unavailable. "
            "Set MAPBOX_ACCESS_TOKEN to compare static vs live traffic times."
        )

    print(f"Total route distance: {result['total_distance_m'] / 1000:.2f} km\n")

    if dropped_nodes:
        print(f"Dropped stops: {len(dropped_nodes)}")
        for dropped in dropped_nodes:
            print(
                f"  - {dropped['name']} (node {dropped['node']}, demand {dropped['demand']})"
            )
        print()

    if not result["routes"]:
        print("No active routes (all vehicles unused).")
        print()
        return

    for route in result["routes"]:
        stop_names = " -> ".join(stop["name"] for stop in route["stops"])
        route_base_text = (
            f"delivery demand {route['route_demand']}, "
            f"vehicle capacity {route['vehicle_capacity']}, "
            f"vehicle utilization {route['utilization_percent']:.1f}%, "
            f"remaining load at return {route['remaining_load_at_return']}"
        )

        if has_traffic_comparison:
            static_min = route["static_duration_s"] / 60
            live_min = route["live_duration_s"] / 60
            delay_min = route["traffic_delay_s"] / 60
            delay_pct = (delay_min / static_min) * 100 if static_min > 0 else 0
            print(
                f"Vehicle {route['vehicle_id']}: "
                f"static {static_min:.1f} min, "
                f"live {live_min:.1f} min, "
                f"delay {delay_min:+.1f} min ({delay_pct:+.1f}%), "
                f"distance {route['distance_m'] / 1000:.2f} km, "
                f"{route_base_text}"
            )
        elif cost_unit == "seconds":
            print(
                f"Vehicle {route['vehicle_id']}: "
                f"{route['cost'] / 60:.1f} min, "
                f"{route['distance_m'] / 1000:.2f} km, "
                f"{route_base_text}"
            )
        else:
            print(
                f"Vehicle {route['vehicle_id']}: "
                f"{route['distance_m'] / 1000:.2f} km, "
                f"{route_base_text}"
            )
        print(stop_names)
        print("  Delivery details (remaining load progression):")
        for stop_idx, stop in enumerate(route["stops"]):
            if stop_idx == 0 and stop["node"] == DEPOT_ID:
                stop_label = "Depot Start"
            elif stop_idx == len(route["stops"]) - 1 and stop["node"] == DEPOT_ID:
                stop_label = "Depot Return"
            else:
                stop_label = stop["name"]

            print(
                f"    {stop_label}: "
                f"remaining before {stop['remaining_load_before_service']}, "
                f"delivery quantity {stop['delivered_quantity']}, "
                f"remaining after {stop['remaining_load_after_service']}"
            )
        print()


def save_map(
    result,
    output_html="routing_dashboard.html",
    standalone_html="routing_dashboard_standalone.html",
):
    if result is None:
        return

    routes_to_plot = result["routes"]
    if not routes_to_plot and result.get("all_routes"):
        routes_to_plot = [result["all_routes"][0]]

    all_points = []
    for route in routes_to_plot:
        for stop in route["stops"]:
            all_points.append((stop["lat"], stop["lon"]))

    if not all_points:
        return

    center_lat = sum(p[0] for p in all_points) / len(all_points)
    center_lon = sum(p[1] for p in all_points) / len(all_points)

    m = folium.Map(
        location=[center_lat, center_lon],
        zoom_start=10,
        tiles="CartoDB positron",
        control_scale=True,
    )
    if result.get("provider") == "mapbox" and MAPBOX_ACCESS_TOKEN:
        folium.TileLayer(
            tiles=(
                "https://api.mapbox.com/v4/mapbox.mapbox-traffic-v1/"
                "{z}/{x}/{y}.png?access_token="
                f"{MAPBOX_ACCESS_TOKEN}"
            ),
            name="Live Traffic",
            attr="Map data &copy; OpenStreetMap contributors, Imagery &copy; Mapbox",
            overlay=True,
            control=True,
            opacity=0.8,
        ).add_to(m)

    route_colors = build_route_colors(len(result["routes"]))
    route_geometry_cache = {}
    geometry_provider_order = build_geometry_provider_order(result.get("provider", "osrm"))
    geometry_provider_failures = set()
    geometry_usage_counts = {}
    has_traffic_comparison = result.get("has_traffic_comparison", False)

    for route_index, route in enumerate(result["routes"]):
        route_group = folium.FeatureGroup(
            name=f"Vehicle {route['vehicle_id']}",
            show=True,
        )
        color = route_colors[route_index % len(route_colors)]
        route_label = f"Vehicle {route['vehicle_id']}"
        if result.get("has_traffic_comparison"):
            static_min = route["static_duration_s"] / 60
            live_min = route["live_duration_s"] / 60
            delay_min = route["traffic_delay_s"] / 60
            route_label = (
                f"Vehicle {route['vehicle_id']} | "
                f"static {static_min:.1f}m, live {live_min:.1f}m, "
                f"delay {delay_min:+.1f}m"
            )

        route_stops = [(stop["lat"], stop["lon"]) for stop in route["stops"]]
        route_coords, geometry_provider_used = get_route_geometry(
            route_stops,
            route_geometry_cache,
            geometry_provider_order,
            geometry_provider_failures,
        )
        geometry_usage_counts[geometry_provider_used] = (
            geometry_usage_counts.get(geometry_provider_used, 0) + 1
        )

        route_tooltip = (
            f"Vehicle {route['vehicle_id']} | "
            f"stops {len(route['stops']) - 1} | "
            f"geometry {geometry_provider_used.upper()}"
        )

        folium.PolyLine(
            locations=route_coords,
            weight=11,
            color="#111827",
            opacity=0.35,
            line_cap="round",
            line_join="round",
        ).add_to(route_group)

        folium.PolyLine(
            locations=route_coords,
            weight=7,
            color=color,
            opacity=0.95,
            line_cap="round",
            line_join="round",
            tooltip=route_tooltip,
        ).add_to(route_group)

        route_delay_ratio = None
        if has_traffic_comparison and route.get("static_duration_s"):
            route_delay_ratio = (
                route["live_duration_s"] / route["static_duration_s"]
                if route["static_duration_s"] > 0
                else None
            )
        traffic_info = classify_traffic_delay(route_delay_ratio)
        folium.PolyLine(
            locations=route_coords,
            weight=3,
            color=traffic_info["color"] if has_traffic_comparison else "#FFFFFF",
            opacity=0.95,
            line_cap="round",
            dash_array="8,10" if has_traffic_comparison else "12,14",
        ).add_to(route_group)

        for idx, stop in enumerate(route["stops"]):
            label = f"{idx}: {stop['name']} (demand={stop['demand']})"
            popup_html = (
                f"<b>{stop['name']}</b><br>"
                f"Stop #{idx}<br>"
                f"{route_label}<br>"
                f"Demand: {stop['demand']}"
            )
            is_depot = stop["node"] == DEPOT_ID

            folium.CircleMarker(
                location=[stop["lat"], stop["lon"]],
                radius=8 if is_depot else 6,
                color="#111827",
                weight=2,
                fill=True,
                fill_color="#f97316" if is_depot else color,
                fill_opacity=0.95,
                popup=folium.Popup(popup_html, max_width=240),
                tooltip=label,
            ).add_to(route_group)

        route_group.add_to(m)

    if geometry_usage_counts:
        usage_summary = ", ".join(
            f"{provider}={count}" for provider, count in sorted(geometry_usage_counts.items())
        )
        print(f"Map geometry source by route: {usage_summary}")

    m.fit_bounds(all_points)
    folium.LayerControl(collapsed=False).add_to(m)

    snapshot_label = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    dashboard_html = build_route_dashboard_html(result, snapshot_label)
    m.get_root().html.add_child(folium.Element(dashboard_html))

    m.save(output_html)
    print(f"Map saved to: {Path(output_html).resolve()}")

    standalone_path = build_standalone_html(
        output_html,
        standalone_html,
        request_timeout_seconds=REQUEST_TIMEOUT_SECONDS,
    )
    if standalone_path is not None:
        print(f"Standalone map saved to: {standalone_path.resolve()}")
        return standalone_path.resolve()

    return Path(output_html).resolve()


def open_map_in_browser(map_path: Path):
    """Open the generated map in the user's default browser."""
    try:
        opened = webbrowser.open(map_path.as_uri(), new=2)
        if opened:
            print(f"Opened map in browser: {map_path}")
        else:
            print(f"Could not auto-open browser. Open this file manually: {map_path}")
    except Exception as exc:
        print(f"Could not auto-open browser. Open this file manually: {map_path} ({exc})")


def print_runtime_settings():
    capacities = build_vehicle_capacities()
    print("\nRuntime configuration:")
    print(f"- CSV path: {Path(CSV_PATH).resolve()}")
    print(
        f"- Column map: id={COLUMN_MAP.get('id')}, name={COLUMN_MAP.get('name')}, "
        f"lat={COLUMN_MAP.get('lat')}, lon={COLUMN_MAP.get('lon')}, demand={COLUMN_MAP.get('demand')}"
    )
    print(f"- Depot selector: {DEPOT_SELECTOR}")
    print(
        f"- Vehicles: {NUM_VEHICLES} | Capacities: "
        f"{capacities if VEHICLE_CAPACITIES_OVERRIDE is not None else VEHICLE_CAPACITY}"
    )
    print(
        "- Constraints: "
        f"capacity={'on' if ENABLE_CAPACITY_CONSTRAINT else 'off'}, "
        f"max_route_distance_m={MAX_ROUTE_DISTANCE_M}, "
        f"max_stops_per_vehicle={MAX_STOPS_PER_VEHICLE}, "
        f"allow_node_dropping={'on' if ALLOW_NODE_DROPPING else 'off'}"
    )
    print(
        "- Search: "
        f"time_limit={SEARCH_TIME_LIMIT_SECONDS}s, "
        f"first_solution={FIRST_SOLUTION_STRATEGY}, "
        f"local_search={LOCAL_SEARCH_METAHEURISTIC}"
    )
    print(f"- Traffic provider preference: {TRAFFIC_PROVIDER}")


def run_dataset(run_target, disable_auto_open=False):
    global CSV_PATH

    reset_runtime_config()

    resolved_config_path = run_target.get("config_path")
    config = {}
    if resolved_config_path:
        config = load_json_config(resolved_config_path)

    apply_runtime_config(
        config=config,
        csv_override=run_target.get("csv_override"),
        disable_auto_open=disable_auto_open,
    )

    resolved_csv_path = resolve_csv_path(CSV_PATH, resolved_config_path)
    if not resolved_csv_path.exists():
        available_csv_files = [str(path.resolve()) for path in find_available_dataset_files("csv")]
        csv_hint = (
            "\nAvailable CSV files:\n- " + "\n- ".join(available_csv_files)
            if available_csv_files
            else "\nNo CSV files were found in the project root or DATA folder."
        )
        raise FileNotFoundError(
            f"Could not find CSV file configured as '{CSV_PATH}'. "
            f"Tried: {resolved_csv_path.resolve()}.{csv_hint}"
        )

    CSV_PATH = str(resolved_csv_path)
    print_runtime_settings()

    data = load_data(CSV_PATH)
    manager, routing, solution = solve_vrp(data)
    result = extract_routes(data, manager, routing, solution)
    print_solution(result)
    dataset_slug = slugify_name(run_target.get("name", "dataset"))
    map_path = save_map(
        result,
        output_html=f"routing_dashboard_{dataset_slug}.html",
        standalone_html=f"routing_dashboard_{dataset_slug}_standalone.html",
    )

    if AUTO_OPEN_MAP and map_path is not None and not disable_auto_open:
        open_map_in_browser(map_path)
    return map_path


def main():
    args = parse_cli_args()
    run_plan = build_run_plan(args)
    run_count = len(run_plan)
    disable_auto_open = args.no_open_map or run_count > 1

    if run_count > 1:
        print(
            f"Running {run_count} datasets discovered in project root/DATA. "
            "Maps will be saved to separate files."
        )

    map_paths = []
    failures = []
    for idx, run_target in enumerate(run_plan, start=1):
        dataset_name = run_target.get("name", f"dataset_{idx}")
        if run_count > 1:
            print(f"\n=== Dataset {idx}/{run_count}: {dataset_name} ===")

        try:
            map_path = run_dataset(run_target, disable_auto_open=disable_auto_open)
            if map_path is not None:
                map_paths.append((dataset_name, map_path))
        except Exception as exc:
            failures.append((dataset_name, str(exc)))
            print(f"Error while running dataset '{dataset_name}': {exc}")

    if map_paths:
        print("\nGenerated map files:")
        for dataset_name, map_path in map_paths:
            print(f"- {dataset_name}: {map_path}")

    if failures:
        failure_lines = "\n".join(
            f"- {dataset_name}: {error_text}" for dataset_name, error_text in failures
        )
        raise RuntimeError(f"One or more datasets failed:\n{failure_lines}")


if __name__ == "__main__":
    main()
