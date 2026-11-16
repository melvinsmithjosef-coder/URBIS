-- Seeded from the Bengaluru Traffic Police New Year Press Note (2024),
-- mirrored in the OpenCity public dataset catalogue. Citywide totals only.
-- These values are NOT ward-level and must never be joined to ward polygons.
INSERT INTO data_sources (
  id, name, publisher, source_url, licence, geography_resolution,
  collection_period, publication_date, reliability_notes, limitations,
  checksum_sha256, version_label
) VALUES (
  'd2a1d4c8-7e11-4b2e-8e31-2024b7a50001',
  'Bengaluru Traffic Police New Year Press Note — accident scenario 2022–2024',
  'Bengaluru Traffic Police (catalogued by OpenCity)',
  'https://data.opencity.in/dataset/03d4d85b-7743-4af8-bc08-2155705688f3/resource/9ecd5c73-045e-4b39-93b9-0c5c9e1378b7/download/92622f36-6abd-4ac7-a0cb-1b096eaeaa7f.pdf',
  'Publicly catalogued source; verify source terms before redistribution',
  'Bengaluru citywide',
  'Calendar years 2022–2024',
  '2025-01-01',
  'Transcribed from the BTP New Year Press Note table titled ACCIDENT SCENARIO.',
  'Citywide totals only; not ward or neighbourhood data. A separate 2024 road-accident report lists 4,769 cases, so do not merge reports with differing scope or methods.',
  NULL,
  'btp-press-note-2024-v1'
) ON CONFLICT (id) DO NOTHING;

INSERT INTO citywide_indicators(metric_code, period_year, value, unit, geography, source_id, notes)
SELECT v.metric_code, v.period_year, v.value, v.unit, 'Bengaluru city', s.id, v.notes
FROM data_sources s
CROSS JOIN (VALUES
  ('total_crashes', 2022, 3822.0, 'crashes', 'BTP press-note series'),
  ('fatal_crashes', 2022, 752.0, 'crashes', 'BTP press-note series'),
  ('non_fatal_crashes', 2022, 3070.0, 'crashes', 'BTP press-note series'),
  ('killed', 2022, 772.0, 'people', 'BTP press-note series'),
  ('injured', 2022, 3189.0, 'people', 'BTP press-note series'),
  ('total_crashes', 2023, 4974.0, 'crashes', 'BTP press-note series'),
  ('fatal_crashes', 2023, 882.0, 'crashes', 'BTP press-note series'),
  ('non_fatal_crashes', 2023, 4092.0, 'crashes', 'BTP press-note series'),
  ('killed', 2023, 910.0, 'people', 'BTP press-note series'),
  ('injured', 2023, 4191.0, 'people', 'BTP press-note series'),
  ('total_crashes', 2024, 4784.0, 'crashes', 'BTP press-note series'),
  ('fatal_crashes', 2024, 871.0, 'crashes', 'BTP press-note series'),
  ('non_fatal_crashes', 2024, 3913.0, 'crashes', 'BTP press-note series'),
  ('killed', 2024, 893.0, 'people', 'BTP press-note series'),
  ('injured', 2024, 4052.0, 'people', 'BTP press-note series')
) AS v(metric_code, period_year, value, unit, notes)
WHERE s.id = 'd2a1d4c8-7e11-4b2e-8e31-2024b7a50001'
ON CONFLICT (metric_code, period_year, geography, source_id) DO NOTHING;
