import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from pathlib import Path
from collision_risk_engine import (
    Vehicle,
    assess_collision,
    CONFLICT_LENGTH_M
)

OUTPUT = Path("outputs/simulation")
OUTPUT.mkdir(parents=True, exist_ok=True)

DT = 0.1
DURATION = 25.0

SCENARIOS = [
    ("simultaneous_arrival", 40, 36, 50, 45, True),
    ("separated_arrival", 20, 36, 70, 36, True),
    ("near_conflict", 30, 36, 48, 36, True),
    ("different_speeds", 80, 72, 40, 36, True),
    ("distant_vehicles", 150, 36, 150, 36, True),
    ("unreliable_camera", 40, 36, 50, 45, False)
]

def vehicle_state(distance, speed, length=4.5):

    if distance > 0:
        return "APPROACHING"

    if distance >= -(CONFLICT_LENGTH_M + length):
        return "IN_ZONE"

    return "CLEARED"


def occupancy_window(distance, speed, length=4.5):

    velocity = speed / 3.6

    if velocity <= 0:
        return None

    entry = max(0.0, distance / velocity)

    exit_time = (
        distance + CONFLICT_LENGTH_M + length
    ) / velocity

    return entry, max(0.0, exit_time)


records = []
summaries = []

print("=" * 65)
print("DYNAMIC BLIND-CORNER SIMULATION")
print("=" * 65)

for name, da, sa, db, sb, reliable in SCENARIOS:

    rows = []

    for t in np.arange(0, DURATION + DT / 2, DT):

        distance_a = da - (sa / 3.6) * t
        distance_b = db - (sb / 3.6) * t

        state_a = vehicle_state(distance_a, sa)
        state_b = vehicle_state(distance_b, sb)

        actual_overlap = (
            state_a == "IN_ZONE"
            and state_b == "IN_ZONE"
        )

        eta_a = None
        eta_b = None

        if not reliable:

            risk = "UNKNOWN"
            warning = True

        elif "CLEARED" in (state_a, state_b):

            risk = "LOW"
            warning = False

        elif state_a == "APPROACHING" and state_b == "APPROACHING":

            a = Vehicle(
                "camera_A", 1, distance_a, sa
            )

            b = Vehicle(
                "camera_B", 2, distance_b, sb
            )

            result = assess_collision(a, b)

            risk = result["risk_level"]
            warning = result["warning"]

            eta_a = result["arrival_a_s"]
            eta_b = result["arrival_b_s"]

        else:

            wa = occupancy_window(distance_a, sa)
            wb = occupancy_window(distance_b, sb)

            eta_a, exit_a = wa
            eta_b, exit_b = wb

            overlap = min(exit_a, exit_b) - max(eta_a, eta_b)

            if overlap >= 0:

                risk = "HIGH"
                warning = True

            elif overlap >= -1.0:

                risk = "MEDIUM"
                warning = True

            else:

                risk = "LOW"
                warning = False

        rows.append({
            "scenario": name,
            "timestamp_seconds": round(float(t), 2),
            "distance_a_m": distance_a,
            "distance_b_m": distance_b,
            "speed_a_kmh": sa,
            "speed_b_kmh": sb,
            "state_a": state_a,
            "state_b": state_b,
            "eta_a_s": eta_a,
            "eta_b_s": eta_b,
            "risk_level": risk,
            "warning_a": warning,
            "warning_b": warning,
            "camera_reliable": reliable,
            "actual_zone_overlap": actual_overlap
        })

    df = pd.DataFrame(rows)

    warnings = df[df["warning_a"]]

    conflicts = df[df["actual_zone_overlap"]]

    first_warning = (
        warnings["timestamp_seconds"].iloc[0]
        if not warnings.empty else np.nan
    )

    first_conflict = (
        conflicts["timestamp_seconds"].iloc[0]
        if not conflicts.empty else np.nan
    )

    lead_time = (
        first_conflict - first_warning
        if not warnings.empty and not conflicts.empty
        else np.nan
    )

    summary = {
        "scenario": name,
        "simulation_frames": len(df),
        "warning_frames": len(warnings),
        "conflict_frames": len(conflicts),
        "first_warning_s": first_warning,
        "first_conflict_s": first_conflict,
        "warning_lead_time_s": lead_time,
        "warning_before_conflict": (
            bool(first_warning < first_conflict)
            if not conflicts.empty else None
        )
    }

    summaries.append(summary)
    records.extend(rows)

    print("\nScenario:", name)
    print("Warning frames:", len(warnings))
    print("Conflict frames:", len(conflicts))
    print("First warning:", first_warning)
    print("First conflict:", first_conflict)
    print("Warning lead time:", lead_time)

    df.to_csv(
        OUTPUT / f"{name}_timeline.csv",
        index=False
    )

    fig, axes = plt.subplots(
        2, 1,
        figsize=(13, 8),
        sharex=True
    )

    time = df["timestamp_seconds"]

    axes[0].plot(
        time, df["distance_a_m"],
        label="Vehicle A"
    )

    axes[0].plot(
        time, df["distance_b_m"],
        label="Vehicle B"
    )

    axes[0].axhline(
        0, color="black", linestyle="--",
        label="Conflict-zone entrance"
    )

    axes[0].axhspan(
        -CONFLICT_LENGTH_M - 4.5, 0,
        color="orange", alpha=0.15
    )

    axes[0].set_ylabel("Signed distance (m)")
    axes[0].legend()
    axes[0].grid(alpha=0.3)

    risk_codes = {
        "LOW": 0,
        "MONITOR": 1,
        "MEDIUM": 2,
        "HIGH": 3,
        "UNKNOWN": 4
    }

    axes[1].step(
        time,
        df["risk_level"].map(risk_codes),
        where="post",
        label="Risk level"
    )

    axes[1].fill_between(
        time, 0, 4,
        where=df["warning_a"],
        color="orange",
        alpha=0.2,
        label="Amber warning"
    )

    axes[1].fill_between(
        time, 0, 4,
        where=df["actual_zone_overlap"],
        color="red",
        alpha=0.2,
        label="Simulated zone overlap"
    )

    axes[1].set_yticks(
        [0, 1, 2, 3, 4],
        ["LOW", "MONITOR", "MEDIUM", "HIGH", "UNKNOWN"]
    )

    axes[1].set_xlabel("Time (seconds)")
    axes[1].legend()
    axes[1].grid(alpha=0.3)

    fig.suptitle(
        name.replace("_", " ").title()
    )

    fig.tight_layout()

    fig.savefig(
        OUTPUT / f"{name}_simulation.png",
        dpi=150
    )

    plt.close(fig)


all_records = pd.DataFrame(records)
summary_df = pd.DataFrame(summaries)

all_records.to_csv(
    OUTPUT / "all_simulation_records.csv",
    index=False
)

summary_df.to_csv(
    OUTPUT / "simulation_summary.csv",
    index=False
)

# Functional checks

assert (
    all_records["warning_a"]
    == all_records["warning_b"]
).all()

assert all_records.loc[
    ~all_records["camera_reliable"],
    "warning_a"
].all()

conflict_cases = summary_df[
    summary_df["conflict_frames"] > 0
]

assert not conflict_cases.empty

assert conflict_cases[
    "warning_before_conflict"
].eq(True).all()

print("\n" + "=" * 65)
print("SIMULATION SUMMARY")
print("=" * 65)

print(summary_df.to_string(index=False))

print("\nTotal scenarios:", len(summary_df))
print("Total simulation records:", len(all_records))
print("Scenarios with zone overlap:", len(conflict_cases))
print("FUNCTIONAL CHECKS PASSED")
print("DYNAMIC SIMULATION COMPLETED")

