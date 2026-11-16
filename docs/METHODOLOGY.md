# Scoring and classification policy (v0.1)

## Non-negotiable rule
A missing value is not zero. Citywide or district-wide totals must never be spatially downscaled into wards without a defensible source methodology. Until a layer has suitable geography, its map state is GREY / INSUFFICIENT_DATA.

## Separate dimensions
Maintain separate measures for (1) reported general crime, (2) reported offences affecting women, (3) road safety, and (4) infrastructure. Never collapse these into one score by default.

## Rates and denominators
Use a population or exposure denominator only when its geography, date and population definition match the numerator sufficiently. For road safety, traffic/pedestrian exposure is preferable to resident population. Display raw counts and denominator alongside rates. If no suitable denominator exists, show counts as counts, not as risk rates.

## Reporting and legal changes
Preserve source offence labels and legal regime. Store IPC and BNS classifications distinctly, with a reviewed crosswalk only where legally defensible. A crosswalk must be versioned and must not imply equivalence where definitions differ. Registered cases are not convictions and are not a direct measure of underlying offending.

## Confidence
Confidence is driven by geographical match, completeness, source quality, temporal freshness and denominator suitability. The UI must explain each component. Small counts require uncertainty intervals or aggregation; do not publish granular locations or small cells that could expose victims.

## Colour thresholds
Do not activate RED/YELLOW/GREEN thresholds until a sufficiently long, comparable, geographically consistent dataset and a documented statistical calibration exercise exist. Grey remains the only valid classification for unloaded or unsupported data.
