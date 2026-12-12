# Results

_Generated 2026-12-12T12:05:44+00:00 by `python -m analysis.severity_drivers`. Every number below is computed from the database; nothing is typed in by hand._

## Data volume

- Raw DfT records: **2,103,887** = 513,801 collisions + 937,265 vehicles + 652,821 casualties
- Years covered: 2021-2025
- In the mart after validation: 513,748 collisions, 937,164 vehicles, 652,763 casualties

## Data quality

- Rules: 15; overall pass rate = 9,956,845 / 9,956,951 = **99.9989%**
- Collisions isolated for invalid geo-coordinates: **53**
- Full table: `reports/data_quality.md`

## Weather enrichment (Open-Meteo)

- Grid: 0.5 deg cells; cells with collisions: 3; API calls this run: 3; cache hits: 0; hourly weather rows: 131,472
- Variables returned by the API: precipitation, rain, snowfall, temperature_2m, visibility, weather_code, wind_speed_10m
- Collisions matched to weather: **504,142 of 513,748 (98.13%)**

## Overall severity

- Fatal rate: **1.47%** (7,552 fatal collisions)
- KSI rate (killed or seriously injured): **24.20%** (124,349)
- Casualties in mart collisions: 652,763

## Top 5 findings

1. **Late night 00:00-04:59**: fatal rate 3.48% vs overall 1.47% -> **2.37x** the average (2.54x all other collisions); n = 24,387, fatal = 849; two-proportion z = 26.74, p = 1.53e-157; chi-square p = 1.53e-157.
2. **Fog or mist (police-recorded)**: fatal rate 2.82% vs overall 1.47% -> **1.92x** the average (1.93x all other collisions); n = 2,127, fatal = 60; two-proportion z = 5.19, p = 2.13e-07; chi-square p = 2.13e-07.
3. **Darkness, no street lighting**: fatal rate 4.82% vs overall 1.47% -> **3.28x** the average (3.76x all other collisions); n = 27,435, fatal = 1,321; two-proportion z = 47.32, p = < 1e-300; chi-square p = < 1e-300.
4. **Speed limit 60-70 mph**: fatal rate 3.69% vs overall 1.47% -> **2.51x** the average (3.73x all other collisions); n = 90,948, fatal = 3,360; two-proportion z = 61.44, p = < 1e-300; chi-square p = < 1e-300.
5. **Open-Meteo weather at the collision hour** - precipitation: dry (0 mm/h) 1.43% (n=393,916) vs heavy (>=1 mm/h) 1.46% (n=17,658), p = 7.70e-01; visibility: not available from the API for this period.

Sensitivity: defining late night as 00:00-05:59 gives 3.48% (2.37x average).
Low-speed roads (20-30 mph) for contrast: 0.77%.

## Rates by group

Groups with fewer than 2,000 collisions are marked `*` and excluded from charts.

### Hour

| Group | Collisions | Fatal rate | KSI rate |
|---|---:|---:|---:|
| 00:00 | 8,109 | 3.24% | 30.93% |
| 01:00 | 5,610 | 3.23% | 30.14% |
| 02:00 | 4,106 | 3.58% | 30.86% |
| 03:00 | 3,424 | 3.77% | 30.75% |
| 04:00 | 3,138 | 4.11% | 30.72% |
| 05:00 | 4,798 | 3.48% | 29.49% |
| 06:00 | 9,561 | 1.99% | 26.41% |
| 07:00 | 20,610 | 1.16% | 23.26% |
| 08:00 | 32,854 | 0.79% | 19.41% |
| 09:00 | 22,521 | 1.21% | 21.78% |
| 10:00 | 22,556 | 1.37% | 23.81% |
| 11:00 | 26,023 | 1.44% | 23.66% |
| 12:00 | 29,670 | 1.35% | 24.09% |
| 13:00 | 30,816 | 1.28% | 23.58% |
| 14:00 | 32,950 | 1.39% | 24.01% |
| 15:00 | 42,205 | 1.09% | 23.26% |
| 16:00 | 42,895 | 1.11% | 23.59% |
| 17:00 | 44,786 | 1.07% | 23.13% |
| 18:00 | 35,932 | 1.15% | 23.63% |
| 19:00 | 27,842 | 1.45% | 24.41% |
| 20:00 | 20,488 | 1.84% | 26.01% |
| 21:00 | 16,901 | 2.30% | 27.45% |
| 22:00 | 14,649 | 2.38% | 28.56% |
| 23:00 | 11,304 | 2.56% | 28.89% |

### Time Band

| Group | Collisions | Fatal rate | KSI rate |
|---|---:|---:|---:|
| 1 Late night (00-05) | 24,387 | 3.48% | 30.68% |
| 2 Early morning (05-07) | 14,359 | 2.49% | 27.44% |
| 3 Morning peak (07-10) | 75,985 | 1.02% | 21.16% |
| 4 Daytime (10-16) | 184,220 | 1.30% | 23.71% |
| 5 Evening peak (16-19) | 123,613 | 1.11% | 23.43% |
| 6 Evening (19-24) | 91,184 | 1.98% | 26.55% |

### Weekday

| Group | Collisions | Fatal rate | KSI rate |
|---|---:|---:|---:|
| Monday | 70,671 | 1.42% | 23.62% |
| Tuesday | 74,820 | 1.25% | 22.88% |
| Wednesday | 76,663 | 1.29% | 23.26% |
| Thursday | 77,939 | 1.33% | 23.31% |
| Friday | 85,307 | 1.44% | 23.77% |
| Saturday | 70,572 | 1.75% | 26.33% |
| Sunday | 57,776 | 1.95% | 27.14% |

### Weather Condition

| Group | Collisions | Fatal rate | KSI rate |
|---|---:|---:|---:|
| Fog or mist | 2,127 | 2.82% | 28.02% |
| Fine + high winds | 4,472 | 2.62% | 29.74% |
| Raining + high winds | 5,172 | 2.36% | 26.78% |
| Fine no high winds | 413,589 | 1.52% | 24.74% |
| Raining no high winds | 55,828 | 1.40% | 24.00% |
| Snowing no high winds * | 1,791 | 1.06% | 22.67% |
| Other | 15,954 | 0.75% | 19.83% |
| Unknown | 14,577 | 0.32% | 11.72% |
| Snowing + high winds * | 238 | 0.00% | 19.33% |

### Road Type

| Group | Collisions | Fatal rate | KSI rate |
|---|---:|---:|---:|
| Dual carriageway | 76,111 | 2.03% | 22.89% |
| Single carriageway | 373,025 | 1.53% | 25.94% |
| Slip road | 8,829 | 1.04% | 17.94% |
| Roundabout | 31,175 | 0.51% | 17.21% |
| One way street | 11,550 | 0.35% | 17.75% |
| Unknown | 13,058 | 0.14% | 8.99% |

### Road Surface

| Group | Collisions | Fatal rate | KSI rate |
|---|---:|---:|---:|
| Flood over 3cm. deep * | 788 | 2.79% | 27.28% |
| Wet or damp | 120,558 | 1.75% | 25.36% |
| Dry | 374,231 | 1.42% | 24.29% |
| Frost or ice | 6,668 | 1.18% | 22.65% |
| Snow * | 1,255 | 1.12% | 22.95% |
| Unknown | 10,248 | 0.13% | 8.59% |

### Light Condition

| Group | Collisions | Fatal rate | KSI rate |
|---|---:|---:|---:|
| Unknown * | 34 | 5.88% | 29.41% |
| Darkness - no lighting | 27,435 | 4.82% | 34.95% |
| Darkness - lights unlit | 3,706 | 2.59% | 29.14% |
| Darkness - lighting unknown | 8,595 | 1.59% | 19.86% |
| Darkness - lights lit | 105,824 | 1.47% | 25.11% |
| Daylight | 368,154 | 1.21% | 23.19% |

### Speed Limit

| Group | Collisions | Fatal rate | KSI rate |
|---|---:|---:|---:|
| 20.0 | 88,088 | 0.47% | 19.65% |
| 30.0 | 267,299 | 0.87% | 22.65% |
| 40.0 | 44,745 | 1.80% | 25.68% |
| 50.0 | 22,665 | 2.89% | 28.35% |
| 60.0 | 62,693 | 3.84% | 34.49% |
| 70.0 | 28,255 | 3.37% | 24.62% |
| nan * | 3 | 0.00% | 33.33% |

### Urban Rural

| Group | Collisions | Fatal rate | KSI rate |
|---|---:|---:|---:|
| Rural | 168,429 | 2.83% | 29.36% |
| Urban | 345,314 | 0.80% | 21.69% |
| Unknown * | 5 | 0.00% | 20.00% |

## Open-Meteo weather buckets (matched collisions only)

### precipitation

| Bucket | Collisions | Fatal rate | KSI rate |
|---|---:|---:|---:|
| dry (0 mm/h) | 393,916 | 1.43% | 24.11% |
| light (<1 mm/h) | 92,568 | 1.26% | 22.84% |
| heavy (>=1 mm/h) | 17,658 | 1.46% | 22.37% |

- visibility: not available

### wind

| Bucket | Collisions | Fatal rate | KSI rate |
|---|---:|---:|---:|
| <20 km/h | 359,805 | 1.44% | 23.96% |
| 20-40 km/h | 139,538 | 1.30% | 23.42% |
| >=40 km/h | 4,799 | 1.52% | 24.19% |

### temperature

| Bucket | Collisions | Fatal rate | KSI rate |
|---|---:|---:|---:|
| freezing (<=0 C) | 11,407 | 1.41% | 21.82% |
| cold (0-10 C) | 180,598 | 1.51% | 23.47% |
| mild/warm (>=10 C) | 312,137 | 1.34% | 24.09% |

## Top 10 density hotspots (0.05 deg cells)

| Lat | Lon | Collisions | Fatal rate | KSI rate | Police force |
|---:|---:|---:|---:|---:|---|
| 51.50 | -0.15 | 5,588 | 0.27% | 20.17% | Metropolitan Police |
| 51.50 | -0.10 | 5,249 | 0.40% | 22.08% | Metropolitan Police |
| 51.50 | -0.20 | 4,421 | 0.43% | 19.61% | Metropolitan Police |
| 51.50 | -0.05 | 4,291 | 0.40% | 16.27% | Metropolitan Police |
| 51.55 | -0.10 | 4,094 | 0.22% | 16.51% | Metropolitan Police |
| 51.45 | -0.15 | 3,776 | 0.40% | 17.69% | Metropolitan Police |
| 51.55 | -0.05 | 3,409 | 0.32% | 16.02% | Metropolitan Police |
| 51.60 | -0.10 | 2,916 | 0.45% | 11.90% | Metropolitan Police |
| 51.40 | -0.10 | 2,773 | 0.14% | 14.57% | Metropolitan Police |
| 51.45 | -0.10 | 2,707 | 0.41% | 19.21% | Metropolitan Police |

Charts: `reports/figures/`.
