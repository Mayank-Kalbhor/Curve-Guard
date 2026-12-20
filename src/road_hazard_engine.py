import cv2
import math
import numpy as np

from pathlib import Path
from collision_risk_engine import Vehicle, assess_collision

OUTPUT = Path("outputs/hazard")
OUTPUT.mkdir(parents=True, exist_ok=True)

# Illustrative prototype configuration.
ROAD_CONFIG = {
    "sharp_turn": 25.0,
    "blind_corner": 30.0,
    "dead_end": 15.0,
    "normal_road": 50.0
}

def detect_visibility(frame):

    if frame is None or frame.size == 0:
        return "UNKNOWN", None

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    brightness = float(np.median(gray))

    if brightness < 45:
        visibility = "LOW_LIGHT"
    else:
        visibility = "NORMAL_LIGHT"

    return visibility, brightness


def stopping_distance(speed_kmh):

    speed = speed_kmh / 3.6

    reaction_time = 1.5
    deceleration = 3.0

    reaction_distance = speed * reaction_time
    braking_distance = speed ** 2 / (2 * deceleration)

    return reaction_distance + braking_distance


def assess_road_hazard(
    speed_kmh,
    distance_m,
    road_type,
    visibility,
    approaching=True,
    reliable=True
):

    result = {
        "road_type": road_type,
        "visibility": visibility,
        "speed_kmh": speed_kmh,
        "distance_m": distance_m,
        "hazard_warning": False,
        "message": "No active road hazard warning",
        "speed_limit_kmh": None,
        "stopping_distance_m": None
    }

    valid = (
        math.isfinite(speed_kmh)
        and math.isfinite(distance_m)
        and speed_kmh >= 0
        and distance_m >= 0
        and road_type in ROAD_CONFIG
        and visibility in (
            "LOW_LIGHT", "NORMAL_LIGHT"
        )
    )

    if not reliable or not valid:

        result.update(
            hazard_warning=True,
            message="PROCEED WITH CAUTION"
        )

        return result

    limit = ROAD_CONFIG[road_type]

    if visibility == "LOW_LIGHT":
        limit *= 0.8

    stop_distance = stopping_distance(speed_kmh)

    result.update(
        speed_limit_kmh=round(limit, 2),
        stopping_distance_m=round(stop_distance, 2)
    )

    if not approaching:
        return result

    warning_distance = max(
        60.0,
        stop_distance + 15.0
    )

    if distance_m > warning_distance:
        return result

    if road_type == "dead_end":

        result.update(
            hazard_warning=True,
            message="DEAD END AHEAD - SLOW DOWN"
        )

    elif speed_kmh > limit:

        result.update(
            hazard_warning=True,
            message="OVERSPEED - SLOW DOWN"
        )

    elif (
        visibility == "LOW_LIGHT"
        and road_type in (
            "sharp_turn", "blind_corner"
        )
    ):

        result.update(
            hazard_warning=True,
            message="SHARP TURN AHEAD - SLOW DOWN"
        )

    return result


def warning_controller(
    hazard,
    collision_risk="LOW",
    camera_reliable=True
):

    if collision_risk in ("HIGH", "MEDIUM"):

        return {
            "mode": "COLLISION_WARNING",
            "light": "FLASHING_AMBER",
            "message": "ONCOMING VEHICLE - SLOW DOWN"
        }

    if (
        not camera_reliable
        or collision_risk == "UNKNOWN"
        or hazard["message"] == "PROCEED WITH CAUTION"
    ):

        return {
            "mode": "SYSTEM_CAUTION",
            "light": "FLASHING_AMBER",
            "message": "PROCEED WITH CAUTION"
        }

    if hazard["hazard_warning"]:

        return {
            "mode": "ROAD_HAZARD",
            "light": "STEADY_AMBER",
            "message": hazard["message"]
        }

    return {
        "mode": "MONITORING",
        "light": "OFF",
        "message": "NO ACTIVE WARNING"
    }


def run_tests():

    # Validate brightness detection using synthetic frames.
    dark = np.full(
        (100, 100, 3), 20, dtype=np.uint8
    )

    bright = np.full(
        (100, 100, 3), 180, dtype=np.uint8
    )

    assert detect_visibility(dark)[0] == "LOW_LIGHT"
    assert detect_visibility(bright)[0] == "NORMAL_LIGHT"

    # name, speed, distance, road, visibility,
    # collision risk, reliability, expected mode

    scenarios = [
        (
            "Night sharp turn",
            18, 40, "sharp_turn", "LOW_LIGHT",
            "LOW", True, "ROAD_HAZARD"
        ),
        (
            "Night dead end",
            25, 35, "dead_end", "LOW_LIGHT",
            "LOW", True, "ROAD_HAZARD"
        ),
        (
            "Daytime overspeed",
            55, 50, "sharp_turn", "NORMAL_LIGHT",
            "LOW", True, "ROAD_HAZARD"
        ),
        (
            "Normal daytime approach",
            20, 40, "sharp_turn", "NORMAL_LIGHT",
            "LOW", True, "MONITORING"
        ),
        (
            "Night collision risk",
            35, 40, "blind_corner", "LOW_LIGHT",
            "HIGH", True, "COLLISION_WARNING"
        ),
        (
            "Daytime collision risk",
            25, 30, "blind_corner", "NORMAL_LIGHT",
            "HIGH", True, "COLLISION_WARNING"
        ),
        (
            "Near collision",
            25, 30, "blind_corner", "NORMAL_LIGHT",
            "MEDIUM", True, "COLLISION_WARNING"
        ),
        (
            "Camera failure",
            30, 40, "sharp_turn", "LOW_LIGHT",
            "UNKNOWN", False, "SYSTEM_CAUTION"
        ),
        (
            "Distant vehicle",
            20, 200, "sharp_turn", "LOW_LIGHT",
            "LOW", True, "MONITORING"
        ),
        (
            "Night normal road",
            30, 40, "normal_road", "LOW_LIGHT",
            "LOW", True, "MONITORING"
        )
    ]

    records = []

    for (
        name, speed, distance, road, visibility,
        collision, reliable, expected
    ) in scenarios:

        hazard = assess_road_hazard(
            speed,
            distance,
            road,
            visibility,
            reliable=reliable
        )

        warning = warning_controller(
            hazard,
            collision,
            reliable
        )

        record = {
            **hazard,
            **warning,
            "scenario": name,
            "collision_risk": collision,
            "expected_mode": expected,
            "test_passed": warning["mode"] == expected
        }

        records.append(record)

        print("\nScenario:", name)
        print("Mode:", warning["mode"])
        print("Light:", warning["light"])
        print("Message:", warning["message"])
        print("Passed:", record["test_passed"])

    import pandas as pd
    df = pd.DataFrame(records)

    df.to_csv(
        OUTPUT / "hazard_test_results.csv",
        index=False
    )

    assert df["test_passed"].all()

    print("\nHAZARD TESTS PASSED:", len(df), "/", len(df))
    print("BRIGHTNESS TESTS PASSED: 2/2")
    print("DUAL WARNING ENGINE COMPLETED")


if __name__ == "__main__":
    run_tests()
