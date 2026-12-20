import math

from dataclasses import dataclass
from pathlib import Path

OUTPUT = Path("outputs/risk")
OUTPUT.mkdir(parents=True, exist_ok=True)

# Prototype parameters, not certified safety thresholds.
CONFLICT_LENGTH_M = 8.0
TIME_BUFFER_S = 1.0
WARNING_HORIZON_S = 8.0
MIN_SPEED_MPS = 0.5

@dataclass
class Vehicle:
    camera_id: str
    track_id: int
    distance_m: float
    speed_kmh: float
    approaching: bool = True
    reliable: bool = True
    length_m: float = 4.5

    @property
    def speed_mps(self):
        return self.speed_kmh / 3.6


def arrival_window(vehicle):

    values = [
        vehicle.distance_m,
        vehicle.speed_kmh,
        vehicle.length_m
    ]

    if not all(isinstance(v, (float, int)) and math.isfinite(v) for v in values):
        return None

    if not vehicle.reliable:
        return None

    if vehicle.length_m <= 0 or vehicle.speed_kmh < 0:
        return None
    if vehicle.distance_m < -(CONFLICT_LENGTH_M + vehicle.length_m):
        return None
    if vehicle.distance_m <= 0:
        if vehicle.speed_mps < MIN_SPEED_MPS or not vehicle.approaching:
            return 0.0, math.inf
        return 0.0, (vehicle.distance_m + CONFLICT_LENGTH_M + vehicle.length_m) / vehicle.speed_mps
    if vehicle.speed_mps < MIN_SPEED_MPS:
        return None

    arrival = vehicle.distance_m / vehicle.speed_mps

    departure = arrival + (
        CONFLICT_LENGTH_M + vehicle.length_m
    ) / vehicle.speed_mps

    return arrival, departure


def assess_collision(a, b):

    result = {
        "camera_a": a.camera_id,
        "camera_b": b.camera_id,
        "track_a": a.track_id,
        "track_b": b.track_id,
        "speed_a_kmh": a.speed_kmh,
        "speed_b_kmh": b.speed_kmh,
        "distance_a_m": a.distance_m,
        "distance_b_m": b.distance_m,
        "arrival_a_s": None,
        "arrival_b_s": None,
        "arrival_difference_s": None,
        "occupancy_overlap_s": None,
        "risk_level": "UNKNOWN",
        "warning": True,
        "message": "Motion information unavailable"
    }

    if a.camera_id == b.camera_id:
        result["message"] = "Invalid camera pairing"
        return result

    if not a.reliable or not b.reliable:
        return result

    for v in (a, b):
        if not all(isinstance(x, (float, int)) and math.isfinite(x)
                   for x in (v.speed_kmh, v.distance_m, v.length_m)):
            return result
        if v.speed_kmh < 0 or v.length_m <= 0:
            return result
    if any(v.distance_m < -(CONFLICT_LENGTH_M + v.length_m)
           or (v.distance_m > 0 and not v.approaching) for v in (a, b)):

        result.update(
            risk_level="LOW",
            warning=False,
            message="No approaching pair detected"
        )

        return result

    window_a = arrival_window(a)
    window_b = arrival_window(b)

    if window_a is None or window_b is None:
        return result

    entry_a, exit_a = window_a
    entry_b, exit_b = window_b

    overlap = min(exit_a, exit_b) - max(entry_a, entry_b)

    gap = max(0.0, -overlap)

    result.update(
        arrival_a_s=round(entry_a, 3),
        arrival_b_s=round(entry_b, 3),
        arrival_difference_s=round(
            abs(entry_a - entry_b), 3
        ),
        occupancy_overlap_s=round(max(0.0, overlap), 3) if math.isfinite(overlap) else None
    )

    if max(entry_a, entry_b) > WARNING_HORIZON_S:

        level = "MONITOR"
        warning = False
        message = "Outside prototype warning horizon"

    elif overlap >= 0:

        level = "HIGH"
        warning = True
        message = "Predicted conflict-zone overlap"

    elif gap <= TIME_BUFFER_S:

        level = "MEDIUM"
        warning = True
        message = "Insufficient temporal separation"

    else:

        level = "LOW"
        warning = False
        message = "No predicted temporal conflict"

    result.update(
        risk_level=level,
        warning=warning,
        message=message
    )

    return result


def run_tests():

    scenarios = [
        (
            "Simultaneous arrival",
            Vehicle("camera_A", 1, 40, 36),
            Vehicle("camera_B", 2, 50, 45),
            "HIGH"
        ),
        (
            "Different arrival times",
            Vehicle("camera_A", 3, 20, 36),
            Vehicle("camera_B", 4, 70, 36),
            "LOW"
        ),
        (
            "Near conflict",
            Vehicle("camera_A", 5, 30, 36),
            Vehicle("camera_B", 6, 48, 36),
            "MEDIUM"
        ),
        (
            "Vehicle moving away",
            Vehicle("camera_A", 7, 30, 36),
            Vehicle(
                "camera_B", 8, 30, 36,
                approaching=False
            ),
            "LOW"
        ),
        (
            "Unreliable measurement",
            Vehicle("camera_A", 9, 30, 36),
            Vehicle(
                "camera_B", 10, 30, 36,
                reliable=False
            ),
            "UNKNOWN"
        ),
        (
            "Distant approaching vehicles",
            Vehicle("camera_A", 11, 150, 36),
            Vehicle("camera_B", 12, 150, 36),
            "MONITOR"
        )
    ]

    results = []

    print("=" * 65)
    print("BLIND-CORNER COLLISION RISK ENGINE")
    print("=" * 65)

    for name, a, b, expected in scenarios:

        result = assess_collision(a, b)

        result["scenario"] = name
        result["expected_risk"] = expected

        result["test_passed"] = (
            result["risk_level"] == expected
        )

        results.append(result)

        print("\nScenario:", name)
        print("Arrival A:", result["arrival_a_s"])
        print("Arrival B:", result["arrival_b_s"])
        print("Risk:", result["risk_level"])
        print("Warning:", result["warning"])
        print("Message:", result["message"])
        print("Test passed:", result["test_passed"])

    import pandas as pd
    df = pd.DataFrame(results)

    df.to_csv(
        OUTPUT / "collision_scenario_results.csv",
        index=False
    )

    passed = int(df["test_passed"].sum())

    print("\n" + "=" * 65)
    print(f"TESTS PASSED: {passed}/{len(df)}")
    print("=" * 65)

    print(
        df[
            [
                "scenario",
                "risk_level",
                "warning",
                "test_passed"
            ]
        ].to_string(index=False)
    )

    assert df["test_passed"].all()

    print("\nCOLLISION RISK ENGINE COMPLETED")


if __name__ == "__main__":
    run_tests()
