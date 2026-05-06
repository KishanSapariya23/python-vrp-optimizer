import re
from html import escape
from pathlib import Path
from urllib.parse import urljoin

import requests


SCRIPT_TAG_PATTERN = re.compile(
    r'<script[^>]*\bsrc="(?P<url>https?://[^"]+)"[^>]*>\s*</script>',
    flags=re.IGNORECASE,
)
STYLESHEET_TAG_PATTERN = re.compile(
    r'<link[^>]*\brel="stylesheet"[^>]*\bhref="(?P<url>https?://[^"]+)"[^>]*/?>',
    flags=re.IGNORECASE,
)


def classify_traffic_delay(delay_ratio):
    """Convert live/static time ratio into a congestion bucket and color."""
    if delay_ratio is None:
        return {"label": "Unknown", "color": "#94a3b8"}
    if delay_ratio >= 1.35:
        return {"label": "Heavy", "color": "#dc2626"}
    if delay_ratio >= 1.15:
        return {"label": "Moderate", "color": "#f59e0b"}
    return {"label": "Light", "color": "#16a34a"}


def format_minutes(seconds):
    """Format seconds as minutes text."""
    if seconds is None:
        return "N/A"
    return f"{seconds / 60:.1f} min"


def format_signed_minutes(seconds):
    """Format seconds as signed minute delta text."""
    if seconds is None:
        return "N/A"
    return f"{seconds / 60:+.1f} min"


def format_km(meters):
    """Format meters as kilometers text."""
    if meters is None:
        return "N/A"
    return f"{meters / 1000:.2f} km"


def format_objective_value(value, cost_unit):
    """Format objective value using the current optimization unit."""
    if value is None:
        return "N/A"
    if cost_unit == "seconds":
        return format_minutes(value)
    return format_km(value)


def is_active_route(route):
    """
    Return True when a vehicle serves at least one non-depot stop.

    A depot-only route (Depot -> Depot) is treated as unused.
    """
    return route.get("served_stop_count", 0) > 0


def calculate_kpis(result):
    """
    Calculate dashboard/summary KPIs from active routes.

    KPI calculation includes active/unused vehicles, route spread, and utilization.
    """
    routes = result.get("routes", [])
    active_vehicle_count = len(routes)
    total_distance_m = result.get("total_distance_m", 0)
    total_cost = result.get("total_cost", 0)
    total_demand_served = sum(route.get("route_demand", 0) for route in routes)
    total_served_stops = sum(route.get("served_stop_count", 0) for route in routes)
    average_route_distance_m = (
        total_distance_m / active_vehicle_count if active_vehicle_count > 0 else 0
    )

    longest_route = max(routes, key=lambda route: route.get("distance_m", 0), default=None)
    shortest_route = min(
        routes, key=lambda route: route.get("distance_m", 0), default=None
    )
    highest_utilization = max(
        routes, key=lambda route: route.get("utilization_percent", 0), default=None
    )
    capacity_constraint_enabled = result.get("capacity_constraint_enabled", True)

    return {
        "total_distance_m": total_distance_m,
        "total_cost": total_cost,
        "active_vehicle_count": active_vehicle_count,
        "unused_vehicle_count": result.get("unused_vehicle_count", 0),
        "total_demand_served": total_demand_served,
        "total_served_stops": total_served_stops,
        "average_route_distance_m": average_route_distance_m,
        "longest_route_vehicle_id": (
            longest_route["vehicle_id"] if longest_route is not None else None
        ),
        "shortest_route_vehicle_id": (
            shortest_route["vehicle_id"] if shortest_route is not None else None
        ),
        "highest_utilization_vehicle_id": (
            highest_utilization["vehicle_id"] if highest_utilization is not None else None
        ),
        "highest_utilization_percent": (
            highest_utilization["utilization_percent"]
            if highest_utilization is not None
            else 0
        ),
        "is_capacity_feasible": (
            all(
                route.get("route_demand", 0) <= route.get("vehicle_capacity", 0)
                for route in routes
            )
            if capacity_constraint_enabled
            else True
        ),
        "dropped_node_count": len(result.get("dropped_nodes", [])),
    }


def build_business_interpretation(result, kpis):
    """Create a short business-readable interpretation paragraph."""
    active = kpis["active_vehicle_count"]
    served_stops = kpis["total_served_stops"]
    if active == 0:
        return (
            "The solver did not assign any customer stops to vehicles. "
            "This usually means all demands are zero or no feasible service was needed."
        )

    longest = (
        f"Vehicle {kpis['longest_route_vehicle_id']}"
        if kpis["longest_route_vehicle_id"] is not None
        else "N/A"
    )
    highest_util = (
        f"Vehicle {kpis['highest_utilization_vehicle_id']}"
        if kpis["highest_utilization_vehicle_id"] is not None
        else "N/A"
    )
    if result.get("capacity_constraint_enabled", True):
        if kpis["is_capacity_feasible"]:
            feasibility_text = (
                "This solution is feasible because route demand stays within configured "
                "vehicle capacities."
            )
        else:
            feasibility_text = (
                "Capacity warning: at least one route exceeds its configured vehicle capacity."
            )
    else:
        feasibility_text = "Capacity constraint is disabled in this run."

    dropped_nodes = result.get("dropped_nodes", [])
    dropped_text = (
        f" {len(dropped_nodes)} stop(s) were dropped due to configured penalties."
        if dropped_nodes
        else ""
    )
    return (
        f"The model assigned {served_stops} stops to {active} active vehicles. "
        f"{longest} has the longest route, while {highest_util} has the highest capacity utilization "
        f"({kpis['highest_utilization_percent']:.1f}%). "
        f"{feasibility_text}{dropped_text}"
    )


def build_route_dashboard_html(result, snapshot_label):
    """Build interactive HTML dashboard shown on top of the map."""
    kpis = result.get("kpis", calculate_kpis(result))
    has_traffic_comparison = result.get("has_traffic_comparison", False)
    provider_label = escape(result.get("provider", "unknown"))
    mode_label = (
        "Traffic-aware (time)"
        if result.get("cost_unit") == "seconds"
        else "Distance-based"
    )
    objective_label = format_objective_value(kpis["total_cost"], result.get("cost_unit"))
    interpretation_text = result.get(
        "business_interpretation", build_business_interpretation(result, kpis)
    )

    if has_traffic_comparison:
        total_delay_s = result["total_live_duration_s"] - result["total_static_duration_s"]
        delay_pct = (
            (total_delay_s / result["total_static_duration_s"]) * 100
            if result["total_static_duration_s"] > 0
            else 0
        )
        comparison_html = (
            "<div class='rd-note'>"
            f"<b>Total Time:</b> static {format_minutes(result['total_static_duration_s'])} "
            f"vs live {format_minutes(result['total_live_duration_s'])} "
            f"({format_signed_minutes(total_delay_s)}, {delay_pct:+.1f}%)"
            "</div>"
            "<div class='rd-note'>"
            "<b>Traffic Legend:</b> "
            "<span class='rd-pill light'>Light</span> "
            "<span class='rd-pill moderate'>Moderate</span> "
            "<span class='rd-pill heavy'>Heavy</span>"
            "</div>"
        )
    else:
        comparison_html = (
            "<div class='rd-note'>"
            "Traffic comparison unavailable. Set MAPBOX_ACCESS_TOKEN to show "
            "static vs live traffic details."
            "</div>"
        )

    route_summary_rows = []
    for route in result["routes"]:
        if has_traffic_comparison:
            time_cost_label = (
                f"Live {format_minutes(route['live_duration_s'])} / "
                f"Static {format_minutes(route['static_duration_s'])}"
            )
        else:
            time_cost_label = format_objective_value(route["cost"], result.get("cost_unit"))

        route_summary_rows.append(
            "<tr>"
            f"<td>Vehicle {route['vehicle_id']}</td>"
            f"<td>{route['served_stop_count']}</td>"
            f"<td>{route['route_demand']}</td>"
            f"<td>{route['vehicle_capacity']}</td>"
            f"<td>{route['utilization_percent']:.1f}%</td>"
            f"<td>{route['remaining_load_at_return']}</td>"
            f"<td>{format_km(route['distance_m'])}</td>"
            f"<td>{escape(time_cost_label)}</td>"
            "</tr>"
        )

    if not route_summary_rows:
        route_summary_rows.append(
            "<tr><td colspan='8'>No active routes. All vehicles are unused.</td></tr>"
        )

    route_sections = []
    for idx, route in enumerate(result["routes"]):
        route_id = route["vehicle_id"]
        stops = route["stops"]
        legs = route["legs"]

        if has_traffic_comparison:
            route_summary = (
                f"Static {format_minutes(route['static_duration_s'])} | "
                f"Live {format_minutes(route['live_duration_s'])} | "
                f"Delay {format_signed_minutes(route['traffic_delay_s'])} | "
                f"Distance {format_km(route['distance_m'])}"
            )
        elif result.get("cost_unit") == "seconds":
            route_summary = (
                f"Time {format_minutes(route['cost'])} | "
                f"Distance {format_km(route['distance_m'])}"
            )
        else:
            route_summary = f"Distance {format_km(route['distance_m'])}"

        route_summary += (
            f" | Delivery Demand {route['route_demand']} | "
            f"Capacity {route['vehicle_capacity']} | "
            f"Vehicle Utilization {route['utilization_percent']:.1f}% | "
            f"Remaining at Return {route['remaining_load_at_return']}"
        )

        stop_rows = []
        for stop_idx, stop in enumerate(stops):
            stop_rows.append(
                "<tr>"
                f"<td>{stop_idx}</td>"
                f"<td>{escape(str(stop['name']))}</td>"
                f"<td>{int(stop['delivered_quantity'])}</td>"
                f"<td>{int(stop['remaining_load_before_service'])}</td>"
                f"<td>{int(stop['remaining_load_after_service'])}</td>"
                "</tr>"
            )

        leg_rows = []
        for leg_idx, leg in enumerate(legs, start=1):
            from_name = escape(str(stops[leg_idx - 1]["name"]))
            to_name = escape(str(stops[leg_idx]["name"]))
            traffic_bucket = classify_traffic_delay(leg.get("delay_ratio"))
            congestion_label = (
                traffic_bucket["label"] if has_traffic_comparison else "N/A"
            )
            leg_rows.append(
                "<tr>"
                f"<td>{leg_idx}</td>"
                f"<td>{from_name} -> {to_name}</td>"
                f"<td>{format_km(leg['distance_m'])}</td>"
                f"<td>{format_minutes(leg.get('static_duration_s'))}</td>"
                f"<td>{format_minutes(leg.get('live_duration_s'))}</td>"
                f"<td>{format_signed_minutes(leg.get('delay_s'))}</td>"
                f"<td>{congestion_label}</td>"
                "</tr>"
            )

        route_sections.append(
            "<details class='rd-route' " + ("open" if idx == 0 else "") + ">"
            f"<summary>Vehicle {route_id} - {escape(route_summary)}</summary>"
            "<div class='rd-content'>"
            "<div class='rd-subtitle'>Stop Sequence</div>"
            f"<div class='rd-sequence'>{escape(' -> '.join(stop['name'] for stop in stops))}</div>"
            "<div class='rd-subtitle'>Stops</div>"
            "<table class='rd-table'>"
            "<thead><tr><th>#</th><th>Stop</th><th>Delivery Qty</th><th>Remaining Before</th><th>Remaining After</th></tr></thead>"
            f"<tbody>{''.join(stop_rows)}</tbody>"
            "</table>"
            "<div class='rd-subtitle'>Leg Details</div>"
            "<table class='rd-table'>"
            "<thead><tr><th>#</th><th>Leg</th><th>Distance</th><th>Static</th><th>Live</th><th>Delay</th><th>Traffic</th></tr></thead>"
            f"<tbody>{''.join(leg_rows)}</tbody>"
            "</table>"
            "</div>"
            "</details>"
        )

    longest_vehicle_label = (
        f"Vehicle {kpis['longest_route_vehicle_id']}"
        if kpis["longest_route_vehicle_id"] is not None
        else "N/A"
    )
    shortest_vehicle_label = (
        f"Vehicle {kpis['shortest_route_vehicle_id']}"
        if kpis["shortest_route_vehicle_id"] is not None
        else "N/A"
    )
    highest_utilization_label = (
        f"Vehicle {kpis['highest_utilization_vehicle_id']} ({kpis['highest_utilization_percent']:.1f}%)"
        if kpis["highest_utilization_vehicle_id"] is not None
        else "N/A"
    )

    return f"""
    <style>
      #route-dashboard {{
        position: fixed;
        top: 16px;
        left: 16px;
        right: auto;
        width: min(620px, calc(100vw - 32px));
        max-height: calc(100vh - 32px);
        overflow: auto;
        z-index: 9999;
        background: rgba(255, 255, 255, 0.95);
        border: 1px solid #d1d5db;
        border-radius: 12px;
        box-shadow: 0 10px 24px rgba(0, 0, 0, 0.18);
        color: #111827;
        font-family: "Segoe UI", Tahoma, sans-serif;
      }}
      #route-dashboard.collapsed .rd-body {{ display: none; }}
      #route-dashboard .rd-head {{
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 8px;
        padding: 10px 12px;
        border-bottom: 1px solid #e5e7eb;
        background: #f9fafb;
        position: sticky;
        top: 0;
      }}
      #route-dashboard .rd-title {{
        font-size: 14px;
        font-weight: 700;
      }}
      #route-dashboard .rd-toggle {{
        border: 1px solid #cbd5e1;
        background: #ffffff;
        color: #111827;
        border-radius: 8px;
        font-size: 12px;
        padding: 5px 8px;
        cursor: pointer;
      }}
      #route-dashboard .rd-body {{
        padding: 10px 12px 14px;
        font-size: 12px;
        line-height: 1.35;
      }}
      #route-dashboard .rd-meta {{
        display: grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 6px 10px;
        margin-bottom: 8px;
      }}
      #route-dashboard .rd-meta-item {{
        padding: 6px 8px;
        background: #f3f4f6;
        border-radius: 8px;
      }}
      #route-dashboard .rd-note {{
        margin-bottom: 8px;
      }}
      #route-dashboard .rd-interpretation {{
        margin-bottom: 10px;
        padding: 8px;
        border-radius: 8px;
        background: #f8fafc;
        border: 1px solid #e2e8f0;
      }}
      #route-dashboard .rd-pill {{
        display: inline-block;
        border-radius: 999px;
        padding: 2px 8px;
        font-size: 11px;
        margin-left: 4px;
      }}
      #route-dashboard .rd-pill.light {{ background: #dcfce7; color: #166534; }}
      #route-dashboard .rd-pill.moderate {{ background: #fef3c7; color: #92400e; }}
      #route-dashboard .rd-pill.heavy {{ background: #fee2e2; color: #991b1b; }}
      #route-dashboard .rd-route {{
        border: 1px solid #e5e7eb;
        border-radius: 10px;
        background: #ffffff;
        margin-top: 10px;
      }}
      #route-dashboard .rd-route > summary {{
        list-style: none;
        cursor: pointer;
        padding: 10px;
        font-weight: 600;
      }}
      #route-dashboard .rd-route > summary::-webkit-details-marker {{
        display: none;
      }}
      #route-dashboard .rd-route > summary::before {{
        content: "> ";
        color: #6b7280;
      }}
      #route-dashboard details[open] > summary::before {{
        content: "v ";
      }}
      #route-dashboard .rd-content {{
        padding: 0 10px 10px;
      }}
      #route-dashboard .rd-subtitle {{
        margin-top: 8px;
        margin-bottom: 4px;
        font-weight: 700;
      }}
      #route-dashboard .rd-sequence {{
        padding: 6px 8px;
        background: #f9fafb;
        border-radius: 8px;
        overflow-wrap: anywhere;
      }}
      #route-dashboard .rd-table {{
        width: 100%;
        border-collapse: collapse;
        font-size: 11px;
      }}
      #route-dashboard .rd-table th,
      #route-dashboard .rd-table td {{
        border: 1px solid #e5e7eb;
        padding: 4px 6px;
        text-align: left;
        vertical-align: top;
      }}
      #route-dashboard .rd-table thead th {{
        background: #f3f4f6;
      }}
      @media (max-width: 768px) {{
        #route-dashboard {{
          top: auto;
          bottom: 12px;
          right: 12px;
          left: 12px;
          width: auto;
          max-height: 56vh;
        }}
        #route-dashboard .rd-meta {{
          grid-template-columns: 1fr;
        }}
      }}
    </style>
    <div id="route-dashboard">
      <div class="rd-head">
        <div class="rd-title">Route Analytics Dashboard</div>
        <button id="route-dashboard-toggle" class="rd-toggle" type="button">Hide Details</button>
      </div>
      <div class="rd-body">
        <div class="rd-meta">
          <div class="rd-meta-item"><b>Routing Mode:</b> {escape(mode_label)}</div>
          <div class="rd-meta-item"><b>Provider:</b> {provider_label}</div>
          <div class="rd-meta-item"><b>Total Distance:</b> {format_km(kpis['total_distance_m'])}</div>
          <div class="rd-meta-item"><b>Total Optimization Objective:</b> {escape(objective_label)}</div>
          <div class="rd-meta-item"><b>Active Vehicles Used:</b> {kpis['active_vehicle_count']}</div>
          <div class="rd-meta-item"><b>Unused Vehicles:</b> {kpis['unused_vehicle_count']}</div>
          <div class="rd-meta-item"><b>Total Demand Served:</b> {kpis['total_demand_served']}</div>
          <div class="rd-meta-item"><b>Average Route Distance:</b> {format_km(kpis['average_route_distance_m'])}</div>
          <div class="rd-meta-item"><b>Longest Route Vehicle:</b> {escape(longest_vehicle_label)}</div>
          <div class="rd-meta-item"><b>Shortest Route Vehicle:</b> {escape(shortest_vehicle_label)}</div>
          <div class="rd-meta-item"><b>Highest Utilization Vehicle:</b> {escape(highest_utilization_label)}</div>
          <div class="rd-meta-item"><b>Snapshot:</b> {escape(snapshot_label)}</div>
        </div>
        {comparison_html}
        <div class='rd-subtitle'>Business Interpretation</div>
        <div class='rd-interpretation'>{escape(interpretation_text)}</div>
        <div class='rd-subtitle'>Route Summary</div>
        <table class='rd-table'>
          <thead>
            <tr><th>Vehicle</th><th>Stops</th><th>Delivery Demand</th><th>Vehicle Capacity</th><th>Utilization</th><th>Remaining Load at Return</th><th>Distance</th><th>Time/Cost</th></tr>
          </thead>
          <tbody>{''.join(route_summary_rows)}</tbody>
        </table>
        {''.join(route_sections)}
      </div>
    </div>
    <script>
      (function () {{
        const panel = document.getElementById("route-dashboard");
        const btn = document.getElementById("route-dashboard-toggle");
        if (!panel || !btn) return;
        btn.addEventListener("click", function () {{
          panel.classList.toggle("collapsed");
          btn.textContent = panel.classList.contains("collapsed") ? "Show Details" : "Hide Details";
        }});
      }})();
    </script>
    """


def absolutize_css_urls(css_text, css_url):
    """Turn relative CSS url(...) references into absolute URLs."""

    def replace_url(match):
        raw_url = match.group(1).strip()
        if not raw_url:
            return "url()"

        quote = ""
        unquoted_url = raw_url
        if (
            raw_url[0] in {'"', "'"}
            and raw_url[-1] == raw_url[0]
            and len(raw_url) >= 2
        ):
            quote = raw_url[0]
            unquoted_url = raw_url[1:-1]

        if unquoted_url.startswith(("data:", "http://", "https://", "//", "#")):
            return f"url({raw_url})"

        absolute_url = urljoin(css_url, unquoted_url)
        if quote:
            return f"url({quote}{absolute_url}{quote})"
        return f"url({absolute_url})"

    return re.sub(r"url\(([^)]+)\)", replace_url, css_text)


def build_standalone_html(source_html, output_html, request_timeout_seconds=20):
    """
    Create a second map file with JS/CSS inlined so it opens reliably via file://.
    """
    source_path = Path(source_html)
    target_path = Path(output_html)
    html_text = source_path.read_text(encoding="utf-8")
    asset_cache = {}

    def fetch_text_asset(url):
        if url not in asset_cache:
            response = requests.get(url, timeout=request_timeout_seconds)
            response.raise_for_status()
            asset_cache[url] = response.text
        return asset_cache[url]

    def replace_script(match):
        script_url = match.group("url")
        script_text = fetch_text_asset(script_url).replace("</script>", "<\\/script>")
        return f"<script>\n{script_text}\n</script>"

    def replace_stylesheet(match):
        stylesheet_url = match.group("url")
        css_text = fetch_text_asset(stylesheet_url)
        css_text = absolutize_css_urls(css_text, stylesheet_url)
        css_text = css_text.replace("</style>", "<\\/style>")
        return f"<style>\n{css_text}\n</style>"

    try:
        html_text = SCRIPT_TAG_PATTERN.sub(replace_script, html_text)
        html_text = STYLESHEET_TAG_PATTERN.sub(replace_stylesheet, html_text)
    except (requests.RequestException, ValueError) as exc:
        print(
            "Warning: Could not build standalone map with inlined assets; "
            f"keeping standard map output only. ({exc})"
        )
        return None

    target_path.write_text(html_text, encoding="utf-8")
    return target_path
