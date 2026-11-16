
"""URBIS database-backed classification runner."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

from psycopg.types.json import Jsonb

from app.services import database
from app.services.classification import (
    ALL_LAYERS,
    INDICATOR_LAYERS,
    METHODOLOGY_VERSION,
    score_layer,
    score_overall,
)


def _date_value(value):
    if value is None or isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


def run_classifications() -> dict:
    """Run and persist all five classification layers atomically."""

    with database.connection() as conn:
        with conn.cursor() as cur:

            # 1. Find the currently active boundary set.
            cur.execute("""
                SELECT ir.boundary_set_id::text AS boundary_set_id,
                       bs.version_label
                FROM ingestion_runs ir
                JOIN boundary_sets bs
                  ON bs.id = ir.boundary_set_id
                WHERE ir.status = 'SUCCEEDED'
                  AND ir.boundary_set_id IS NOT NULL
                ORDER BY
                  bs.effective_from DESC NULLS LAST,
                  ir.completed_at DESC NULLS LAST,
                  ir.started_at DESC
                LIMIT 1
            """)

            boundary = cur.fetchone()

            if not boundary:
                raise RuntimeError(
                    "No successfully installed boundary set exists."
                )

            boundary_id = boundary["boundary_set_id"]

            # 2. Read all wards in this boundary version.
            cur.execute("""
                SELECT area_code
                FROM administrative_areas
                WHERE boundary_set_id = %s
                ORDER BY area_code
            """, (boundary_id,))

            area_codes = [
                row["area_code"] for row in cur.fetchall()
            ]

            if not area_codes:
                raise RuntimeError(
                    "The active boundary set contains no administrative areas."
                )

            # 3. Read approved indicator definitions.
            cur.execute("""
                SELECT layer, category_code, direction,
                       weight, minimum_denominator, enabled
                FROM indicator_definitions
                ORDER BY layer, category_code
            """)

            definitions_by_layer = {
                layer: [] for layer in INDICATOR_LAYERS
            }

            for row in cur.fetchall():
                definitions_by_layer[row["layer"]].append(dict(row))

            # 4. Read classification policies.
            cur.execute("""
                SELECT layer, methodology_version,
                       minimum_wards, minimum_coverage,
                       minimum_periods, green_max, yellow_max,
                       enabled, policy_notes
                FROM classification_policies
            """)

            policies = {
                row["layer"]: dict(row)
                for row in cur.fetchall()
            }

            # 5. Read observations for this boundary version.
            cur.execute("""
                SELECT area_code, layer, category_code,
                       period_start, period_end,
                       numerator, denominator, rate,
                       source_id::text AS source_id,
                       method_version, suppressed
                FROM area_indicators
                WHERE boundary_set_id = %s
                ORDER BY layer, category_code, period_start, area_code
            """, (boundary_id,))

            observations = [
                dict(row) for row in cur.fetchall()
            ]

            # 6. Start an auditable run.
            cur.execute("""
                INSERT INTO classification_runs (
                    boundary_set_id,
                    methodology_version,
                    status,
                    started_at,
                    input_observation_count,
                    classified_area_count,
                    grey_area_count,
                    validation_report
                )
                VALUES (
                    %s, %s, 'STARTED', %s, %s, 0, 0, %s
                )
                RETURNING id::text AS run_id
            """, (
                boundary_id,
                METHODOLOGY_VERSION,
                datetime.now(timezone.utc),
                len(observations),
                Jsonb({
                    "boundary_version": boundary["version_label"],
                    "area_count": len(area_codes),
                    "input_observation_count": len(observations),
                    "methodology": METHODOLOGY_VERSION,
                }),
            ))

            run_id = cur.fetchone()["run_id"]

            # 7. Calculate independent indicator layers.
            results_by_layer = {}

            for layer in INDICATOR_LAYERS:
                layer_observations = [
                    row for row in observations
                    if row["layer"] == layer
                ]

                results = score_layer(
                    area_codes=area_codes,
                    observations=layer_observations,
                    definitions=definitions_by_layer[layer],
                    policy=policies.get(layer),
                    layer=layer,
                )

                results_by_layer[layer] = results

            # 8. Calculate overall from road safety and general crime.
            overall_results = score_overall(
                area_codes=area_codes,
                road_safety=results_by_layer["road_safety"],
                general_crime=results_by_layer["general_crime"],
                policy=policies.get("overall"),
            )

            results_by_layer["overall"] = overall_results

            # 9. Persist every ward/layer result.
            classified_count = 0
            grey_count = 0

            for layer in ALL_LAYERS:
                for area_code in area_codes:
                    result = results_by_layer[layer][area_code]

                    if result["classification"] == "GREY":
                        grey_count += 1
                    else:
                        classified_count += 1

                    source_ids = [
                        uuid.UUID(source_id)
                        for source_id in result["source_ids"]
                    ]

                    cur.execute("""
                        INSERT INTO area_classifications (
                            boundary_set_id,
                            area_code,
                            layer,
                            score,
                            classification,
                            confidence,
                            observation_count,
                            comparison_area_count,
                            coverage_ratio,
                            period_start,
                            period_end,
                            source_ids,
                            methodology_version,
                            run_id,
                            rationale
                        )
                        VALUES (
                            %s, %s, %s, %s, %s, %s, %s, %s,
                            %s, %s, %s, %s, %s, %s, %s
                        )
                        ON CONFLICT (
                            boundary_set_id,
                            area_code,
                            layer,
                            methodology_version
                        )
                        DO UPDATE SET
                            score = EXCLUDED.score,
                            classification = EXCLUDED.classification,
                            confidence = EXCLUDED.confidence,
                            observation_count = EXCLUDED.observation_count,
                            comparison_area_count = EXCLUDED.comparison_area_count,
                            coverage_ratio = EXCLUDED.coverage_ratio,
                            period_start = EXCLUDED.period_start,
                            period_end = EXCLUDED.period_end,
                            source_ids = EXCLUDED.source_ids,
                            run_id = EXCLUDED.run_id,
                            rationale = EXCLUDED.rationale,
                            created_at = now()
                    """, (
                        boundary_id,
                        area_code,
                        layer,
                        result["score"],
                        result["classification"],
                        result["confidence"],
                        result["observation_count"],
                        result["comparison_area_count"],
                        result["coverage_ratio"],
                        _date_value(result["period_start"]),
                        _date_value(result["period_end"]),
                        source_ids,
                        METHODOLOGY_VERSION,
                        run_id,
                        Jsonb(result["rationale"]),
                    ))

            # 10. Finish the run.
            validation_report = {
                "boundary_version": boundary["version_label"],
                "area_count": len(area_codes),
                "input_observation_count": len(observations),
                "classified_result_count": classified_count,
                "grey_result_count": grey_count,
                "layers": {
                    layer: {
                        "classified": sum(
                            1 for result in results.values()
                            if result["classification"] != "GREY"
                        ),
                        "grey": sum(
                            1 for result in results.values()
                            if result["classification"] == "GREY"
                        ),
                    }
                    for layer, results in results_by_layer.items()
                },
                "methodology": METHODOLOGY_VERSION,
            }

            cur.execute("""
                UPDATE classification_runs
                SET status = 'SUCCEEDED',
                    completed_at = now(),
                    classified_area_count = %s,
                    grey_area_count = %s,
                    validation_report = %s
                WHERE id = %s
            """, (
                classified_count,
                grey_count,
                Jsonb(validation_report),
                run_id,
            ))

        # The connection context commits only after all operations succeed.

    return {
        "status": "SUCCEEDED",
        "run_id": run_id,
        "boundary_version": boundary["version_label"],
        "ward_count": len(area_codes),
        "input_observation_count": len(observations),
        "classified_result_count": classified_count,
        "grey_result_count": grey_count,
        "validation_report": validation_report,
    }


if __name__ == "__main__":
    result = run_classifications()
    import json
    print(json.dumps(result, indent=2, default=str))
