
from app.services.classification import (
    score_layer,
    score_overall,
)

AREAS = [f"ward_{i}" for i in range(1, 41)]

POLICY = {
    "enabled": True,
    "minimum_wards": 30,
    "minimum_coverage": 0.7,
    "minimum_periods": 2,
    "green_max": 33.33,
    "yellow_max": 66.67,
}

DEFINITION = {
    "category_code": "crash_rate",
    "direction": "HIGHER_IS_WORSE",
    "weight": 1.0,
    "minimum_denominator": 100,
    "enabled": True,
}

def observations():
    rows = []

    for index, area in enumerate(AREAS):
        for year in (2024, 2025):
            rows.append({
                "area_code": area,
                "layer": "road_safety",
                "category_code": "crash_rate",
                "period_start": f"{year}-01-01",
                "period_end": f"{year}-12-31",
                "numerator": index + 1,
                "denominator": 1000,
                "source_id": "synthetic-test-source",
                "suppressed": False,
            })

    return rows


def run_tests():
    # Test 1: Disabled policy must always produce GREY.
    disabled = score_layer(
        area_codes=AREAS,
        observations=observations(),
        definitions=[DEFINITION],
        policy={**POLICY, "enabled": False},
        layer="road_safety",
    )

    assert all(
        item["classification"] == "GREY"
        for item in disabled.values()
    )

    print("PASS: Disabled policy produces GREY.")

    # Test 2: Valid synthetic data produces percentile rankings.
    results = score_layer(
        area_codes=AREAS,
        observations=observations(),
        definitions=[DEFINITION],
        policy=POLICY,
        layer="road_safety",
    )

    assert len(results) == 40

    assert all(
        item["classification"] in ("GREEN", "YELLOW", "RED")
        for item in results.values()
    )

    assert results["ward_1"]["score"] < results["ward_40"]["score"]

    print("PASS: Higher adverse rates receive higher percentiles.")

    # Test 3: Missing overall component must produce GREY.
    overall = score_overall(
        area_codes=AREAS,
        road_safety=results,
        general_crime={},
        policy=POLICY,
    )

    assert all(
        item["classification"] == "GREY"
        for item in overall.values()
    )

    print("PASS: Overall requires both component layers.")

    # Test 4: No observations must produce GREY.
    empty = score_layer(
        area_codes=AREAS,
        observations=[],
        definitions=[DEFINITION],
        policy=POLICY,
        layer="road_safety",
    )

    assert all(
        item["classification"] == "GREY"
        for item in empty.values()
    )

    print("PASS: Missing observations produce GREY.")
    print("\nALL 4 TESTS PASSED.")


if __name__ == "__main__":
    run_tests()
