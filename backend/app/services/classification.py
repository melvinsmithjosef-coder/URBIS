
"""URBIS evidence-led ward classification engine.

Methodology:
- Uses aggregate ward-level observations only.
- Requires approved, enabled indicator definitions and policies.
- Compares wards over the same reporting periods.
- Requires minimum denominator and reporting-period coverage.
- Converts adverse rates into relative percentile scores.
- Higher scores mean comparatively worse observed outcomes.
- Missing or insufficient evidence always produces GREY.
- Overall requires both road_safety and general_crime.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Any


METHODOLOGY_VERSION = "URBIS-RELATIVE-PERCENTILE-v1"

INDICATOR_LAYERS = (
    "general_crime",
    "womens_safety",
    "road_safety",
    "infrastructure",
)

ALL_LAYERS = (*INDICATOR_LAYERS, "overall")

VALID_DIRECTIONS = {
    "HIGHER_IS_WORSE",
    "LOWER_IS_WORSE",
}


def _period_key(row: dict) -> tuple[str, str]:
    """Return a stable reporting-period key."""
    start = row["period_start"]
    end = row["period_end"]

    if isinstance(start, date):
        start = start.isoformat()

    if isinstance(end, date):
        end = end.isoformat()

    return str(start), str(end)


def _grey_result(
    area_codes: list[str],
    layer: str,
    reason: str,
    comparison_area_count: int = 0,
    coverage_ratio: float = 0.0,
) -> dict[str, dict]:
    """Create GREY results without inventing scores."""
    return {
        code: {
            "area_code": code,
            "layer": layer,
            "score": None,
            "classification": "GREY",
            "confidence": "INSUFFICIENT_DATA",
            "observation_count": 0,
            "comparison_area_count": comparison_area_count,
            "coverage_ratio": coverage_ratio,
            "period_start": None,
            "period_end": None,
            "source_ids": [],
            "methodology_version": METHODOLOGY_VERSION,
            "rationale": {
                "status": "INSUFFICIENT_DATA",
                "reason": reason,
            },
        }
        for code in area_codes
    }


def _percentile_ranks(
    values: dict[str, float],
    direction: str,
) -> dict[str, float]:
    """Calculate 0–100 percentile ranks, averaging tied ranks."""
    if direction not in VALID_DIRECTIONS:
        raise ValueError(f"Unsupported indicator direction: {direction}")

    reverse = direction == "LOWER_IS_WORSE"

    ordered = sorted(
        values.items(),
        key=lambda item: item[1],
        reverse=reverse,
    )

    count = len(ordered)

    if count < 2:
        return {}

    ranks: dict[str, float] = {}
    index = 0

    while index < count:
        end = index + 1
        value = ordered[index][1]

        while end < count and ordered[end][1] == value:
            end += 1

        # Average zero-based rank for tied values.
        average_rank = (index + end - 1) / 2
        percentile = average_rank / (count - 1) * 100

        for position in range(index, end):
            area_code = ordered[position][0]
            ranks[area_code] = percentile

        index = end

    return ranks


def _classify_score(
    score: float,
    green_max: float,
    yellow_max: float,
) -> str:
    """Convert a relative percentile score to a traffic-light class."""
    if score <= green_max:
        return "GREEN"

    if score <= yellow_max:
        return "YELLOW"

    return "RED"


def _confidence(coverage_ratio: float) -> str:
    """Describe geographic coverage, not certainty of individual outcomes."""
    if coverage_ratio >= 0.90:
        return "HIGH"

    if coverage_ratio >= 0.80:
        return "MEDIUM"

    return "LOW"


def score_layer(
    *,
    area_codes: list[str],
    observations: list[dict],
    definitions: list[dict],
    policy: dict,
    layer: str,
) -> dict[str, dict]:
    """Calculate one independent indicator-layer classification.

    Expected observation fields:
      area_code, category_code, period_start, period_end,
      numerator, denominator, suppressed, source_id

    Expected definition fields:
      category_code, direction, weight, minimum_denominator, enabled

    Expected policy fields:
      enabled, minimum_wards, minimum_coverage, minimum_periods,
      green_max, yellow_max
    """

    area_codes = sorted(set(area_codes))

    if layer not in INDICATOR_LAYERS:
        raise ValueError(f"Not an indicator layer: {layer}")

    if not area_codes:
        return {}

    if not policy or not policy.get("enabled", False):
        return _grey_result(
            area_codes,
            layer,
            "CLASSIFICATION_POLICY_DISABLED",
        )

    minimum_wards = int(policy["minimum_wards"])
    minimum_coverage = float(policy["minimum_coverage"])
    minimum_periods = int(policy["minimum_periods"])
    green_max = float(policy["green_max"])
    yellow_max = float(policy["yellow_max"])

    if (
        minimum_wards < 2
        or not 0 < minimum_coverage <= 1
        or minimum_periods < 1
        or not 0 <= green_max < yellow_max <= 100
    ):
        raise ValueError("Invalid classification policy configuration")

    enabled_definitions = [
        definition
        for definition in definitions
        if definition.get("enabled", False)
    ]

    if not enabled_definitions:
        return _grey_result(
            area_codes,
            layer,
            "NO_ENABLED_INDICATOR_DEFINITIONS",
        )

    categories: dict[str, dict] = {}

    for definition in enabled_definitions:
        category = definition["category_code"]
        direction = definition["direction"]
        weight = float(definition["weight"])
        minimum_denominator = float(
            definition["minimum_denominator"]
        )

        if direction not in VALID_DIRECTIONS:
            raise ValueError(
                f"Invalid direction for {category}: {direction}"
            )

        if weight <= 0 or minimum_denominator <= 0:
            raise ValueError(
                f"Invalid weight or denominator for {category}"
            )

        if category in categories:
            raise ValueError(
                f"Duplicate enabled definition: {category}"
            )

        categories[category] = {
            "direction": direction,
            "weight": weight,
            "minimum_denominator": minimum_denominator,
        }

    # Group observations by ward, category and reporting period.
    grouped: dict[str, dict[str, dict]] = defaultdict(
        lambda: defaultdict(dict)
    )

    for row in observations:
        if row.get("layer") != layer:
            continue

        area_code = row.get("area_code")
        category = row.get("category_code")

        if area_code not in area_codes or category not in categories:
            continue

        if row.get("suppressed", False):
            continue

        numerator = row.get("numerator")
        denominator = row.get("denominator")

        # Rates without their underlying counts and denominator are not
        # accepted for this pooled-rate methodology.
        if numerator is None or denominator is None:
            continue

        numerator = float(numerator)
        denominator = float(denominator)

        if numerator < 0 or denominator <= 0:
            continue

        period = _period_key(row)

        # Do not silently double-count multiple sources or methods
        # for the same ward/category/reporting period.
        if period in grouped[area_code][category]:
            raise ValueError(
                "Duplicate ward/category/reporting period: "
                f"{area_code}/{category}/{period}"
            )

        grouped[area_code][category][period] = {
            "numerator": numerator,
            "denominator": denominator,
            "source_id": row.get("source_id"),
        }

    # Find reporting periods represented in enough wards for every
    # enabled category. All categories must use the same periods.
    common_periods: set[tuple[str, str]] | None = None

    for category in categories:
        period_areas: dict[tuple[str, str], set[str]] = defaultdict(set)

        for area_code in area_codes:
            for period in grouped[area_code][category]:
                period_areas[period].add(area_code)

        eligible_periods = {
            period
            for period, covered_areas in period_areas.items()
            if (
                len(covered_areas) >= minimum_wards
                and len(covered_areas) / len(area_codes)
                >= minimum_coverage
            )
        }

        if common_periods is None:
            common_periods = eligible_periods
        else:
            common_periods &= eligible_periods

    common_periods = common_periods or set()

    if len(common_periods) < minimum_periods:
        return _grey_result(
            area_codes,
            layer,
            "INSUFFICIENT_COMMON_REPORTING_PERIODS",
        )

    # Select the latest common reporting periods. Every compared ward
    # must have data for every selected period and every enabled category.
    selected_periods = sorted(common_periods)[-minimum_periods:]

    ward_rates: dict[str, dict[str, float]] = {}
    ward_sources: dict[str, set[str]] = defaultdict(set)
    eligible_areas: list[str] = []

    for area_code in area_codes:
        category_rates: dict[str, float] = {}
        complete = True

        for category, definition in categories.items():
            category_rows = grouped[area_code][category]

            if any(
                period not in category_rows
                for period in selected_periods
            ):
                complete = False
                break

            selected_rows = [
                category_rows[period]
                for period in selected_periods
            ]

            total_numerator = sum(
                row["numerator"] for row in selected_rows
            )

            total_denominator = sum(
                row["denominator"] for row in selected_rows
            )

            if total_denominator < definition["minimum_denominator"]:
                complete = False
                break

            if total_denominator <= 0:
                complete = False
                break

            category_rates[category] = (
                total_numerator / total_denominator
            )

            for row in selected_rows:
                if row["source_id"] is not None:
                    ward_sources[area_code].add(
                        str(row["source_id"])
                    )

        if complete:
            ward_rates[area_code] = category_rates
            eligible_areas.append(area_code)

    comparison_count = len(eligible_areas)
    coverage_ratio = comparison_count / len(area_codes)

    if (
        comparison_count < minimum_wards
        or coverage_ratio < minimum_coverage
    ):
        return _grey_result(
            area_codes,
            layer,
            "INSUFFICIENT_ELIGIBLE_WARD_COVERAGE",
            comparison_area_count=comparison_count,
            coverage_ratio=coverage_ratio,
        )

    # Convert each indicator's adverse rate into a relative percentile.
    category_percentiles: dict[str, dict[str, float]] = {}

    for category, definition in categories.items():
        values = {
            area_code: ward_rates[area_code][category]
            for area_code in eligible_areas
        }

        category_percentiles[category] = _percentile_ranks(
            values,
            definition["direction"],
        )

    total_weight = sum(
        definition["weight"]
        for definition in categories.values()
    )

    results = _grey_result(
        area_codes,
        layer,
        "WARD_DOES_NOT_MEET_COMPLETE_PANEL_REQUIREMENTS",
        comparison_area_count=comparison_count,
        coverage_ratio=coverage_ratio,
    )

    for area_code in eligible_areas:
        weighted_score = sum(
            category_percentiles[category][area_code]
            * definition["weight"]
            for category, definition in categories.items()
        ) / total_weight

        classification = _classify_score(
            weighted_score,
            green_max,
            yellow_max,
        )

        source_ids = sorted(ward_sources[area_code])

        results[area_code] = {
            "area_code": area_code,
            "layer": layer,
            "score": round(weighted_score, 4),
            "classification": classification,
            "confidence": _confidence(coverage_ratio),
            "observation_count": (
                len(categories) * len(selected_periods)
            ),
            "comparison_area_count": comparison_count,
            "coverage_ratio": round(coverage_ratio, 4),
            "period_start": selected_periods[0][0],
            "period_end": selected_periods[-1][1],
            "source_ids": source_ids,
            "methodology_version": METHODOLOGY_VERSION,
            "rationale": {
                "status": "CLASSIFIED",
                "interpretation": (
                    "Relative ranking of observed adverse aggregate rates; "
                    "not an estimate of an individual's probability of harm."
                ),
                "category_percentiles": {
                    category: round(
                        category_percentiles[category][area_code],
                        4,
                    )
                    for category in categories
                },
                "category_weights": {
                    category: definition["weight"]
                    for category, definition in categories.items()
                },
                "selected_periods": [
                    {
                        "period_start": start,
                        "period_end": end,
                    }
                    for start, end in selected_periods
                ],
            },
        }

    return results


def score_overall(
    *,
    area_codes: list[str],
    road_safety: dict[str, dict],
    general_crime: dict[str, dict],
    policy: dict,
) -> dict[str, dict]:
    """Combine road safety and general crime only when both are eligible."""

    area_codes = sorted(set(area_codes))

    if not policy or not policy.get("enabled", False):
        return _grey_result(
            area_codes,
            "overall",
            "OVERALL_POLICY_DISABLED",
        )

    minimum_wards = int(policy["minimum_wards"])
    minimum_coverage = float(policy["minimum_coverage"])
    green_max = float(policy["green_max"])
    yellow_max = float(policy["yellow_max"])

    if (
        minimum_wards < 2
        or not 0 < minimum_coverage <= 1
        or not 0 <= green_max < yellow_max <= 100
    ):
        raise ValueError("Invalid overall classification policy")

    eligible = []

    for area_code in area_codes:
        road = road_safety.get(area_code, {})
        crime = general_crime.get(area_code, {})

        if (
            road.get("classification") in ("RED", "YELLOW", "GREEN")
            and crime.get("classification") in ("RED", "YELLOW", "GREEN")
            and road.get("score") is not None
            and crime.get("score") is not None
        ):
            eligible.append(area_code)

    comparison_count = len(eligible)
    coverage_ratio = (
        comparison_count / len(area_codes)
        if area_codes else 0.0
    )

    if (
        comparison_count < minimum_wards
        or coverage_ratio < minimum_coverage
    ):
        return _grey_result(
            area_codes,
            "overall",
            "BOTH_REQUIRED_INDICATORS_NOT_AVAILABLE",
            comparison_area_count=comparison_count,
            coverage_ratio=coverage_ratio,
        )

    results = _grey_result(
        area_codes,
        "overall",
        "REQUIRED_INDICATOR_EVIDENCE_MISSING",
        comparison_area_count=comparison_count,
        coverage_ratio=coverage_ratio,
    )

    for area_code in eligible:
        road = road_safety[area_code]
        crime = general_crime[area_code]

        # Equal weighting is deliberate until an approved policy
        # explicitly defines a different weighting model.
        score = (
            float(road["score"]) + float(crime["score"])
        ) / 2

        source_ids = sorted(
            set(road.get("source_ids", []))
            | set(crime.get("source_ids", []))
        )

        results[area_code] = {
            "area_code": area_code,
            "layer": "overall",
            "score": round(score, 4),
            "classification": _classify_score(
                score,
                green_max,
                yellow_max,
            ),
            "confidence": _confidence(coverage_ratio),
            "observation_count": (
                int(road.get("observation_count", 0))
                + int(crime.get("observation_count", 0))
            ),
            "comparison_area_count": comparison_count,
            "coverage_ratio": round(coverage_ratio, 4),
            "period_start": None,
            "period_end": None,
            "source_ids": source_ids,
            "methodology_version": METHODOLOGY_VERSION,
            "rationale": {
                "status": "CLASSIFIED",
                "components": {
                    "road_safety_score": road["score"],
                    "general_crime_score": crime["score"],
                },
                "weighting": {
                    "road_safety": 0.5,
                    "general_crime": 0.5,
                },
                "interpretation": (
                    "Equal-weight combination of two relative indicator "
                    "percentiles; not an absolute safety probability."
                ),
            },
        }

    return results
