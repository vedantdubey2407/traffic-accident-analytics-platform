# Data Quality Report

Run id: `20261212T095859Z`

| Rule | Dataset | Name | Total | Passed | Failed | Pass rate |
|---|---|---|---:|---:|---:|---:|
| C01 | collisions | collision_index_not_null | 513,801 | 513,801 | 0 | 100.0000% |
| C02 | collisions | collision_index_unique | 513,801 | 513,801 | 0 | 100.0000% |
| C03 | collisions | latitude_valid_gb | 513,801 | 513,748 | 53 | 99.9897% |
| C04 | collisions | longitude_valid_gb | 513,801 | 513,748 | 53 | 99.9897% |
| C05 | collisions | date_valid_in_period | 513,801 | 513,801 | 0 | 100.0000% |
| C06 | collisions | severity_in_1_2_3 | 513,801 | 513,801 | 0 | 100.0000% |
| C07 | collisions | vehicles_and_casualties_ge_1 | 513,801 | 513,801 | 0 | 100.0000% |
| V01 | vehicles | collision_index_not_null | 937,265 | 937,265 | 0 | 100.0000% |
| V02 | vehicles | collision_index_exists | 937,265 | 937,265 | 0 | 100.0000% |
| V03 | vehicles | vehicle_reference_valid | 937,265 | 937,265 | 0 | 100.0000% |
| V04 | vehicles | age_of_driver_plausible | 937,265 | 937,265 | 0 | 100.0000% |
| K01 | casualties | collision_index_not_null | 652,821 | 652,821 | 0 | 100.0000% |
| K02 | casualties | collision_index_exists | 652,821 | 652,821 | 0 | 100.0000% |
| K03 | casualties | casualty_severity_in_1_2_3 | 652,821 | 652,821 | 0 | 100.0000% |
| K04 | casualties | age_of_casualty_plausible | 652,821 | 652,821 | 0 | 100.0000% |

## Overall pass rate

```
overall pass rate = sum(passed checks over all 15 rules) / sum(total checks over all 15 rules)
                  = 9,956,845 / 9,956,951
                  = 99.9989%
```

## Records kept vs rejected

| Dataset | Records in | Valid (to staging) | Rejected |
|---|---:|---:|---:|
| collisions | 513,801 | 513,748 | 53 |
| vehicles | 937,265 | 937,265 | 0 |
| casualties | 652,821 | 652,821 | 0 |

Collisions isolated for invalid geo-coordinates (rules C03/C04): **53**. They are kept in `dq.rejected_records` and never reach the mart.
