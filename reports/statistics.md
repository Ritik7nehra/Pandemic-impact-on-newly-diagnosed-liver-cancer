# Statistical checks, models and study design

Written by `python -m plc.models`. Exploratory analysis of one published audit: associations, not causes. The models are validated on the same data only and are **not for clinical use**. p-values here are not adjusted for multiple testing.

## 1. Cross-check in R

[r/crosscheck.R](../r/crosscheck.R) reads the source file itself and recomputes the results with R 4.6.2 and its survival package. Its output is [r_crosscheck.csv](r_crosscheck.csv).

| Results | Values compared | Outside tolerance | Tolerance |
|---|---|---|---|
| Kaplan-Meier | 42 | 0 | Within 0.000001; survival proportions within 0.00000001 |
| Log-rank | 3 | 0 | p within 0.000001 |
| Cox regression | 24 | 0 | Hazard ratio and limits within 0.001%; p within 0.00001 |
| Logistic regression | 30 | 0 | Coefficients and standard errors within 0.00001; counts exact |

## 2. Proportional hazards (tested in R only, `cox.zph`)

| Population | Cox model | Chi-square | df | Overall p | p for the period term | Smallest single-term p |
|---|---|---|---|---|---|---|
| All PLC | M21, all follow-up | 0.16 | 3 | 0.984 | 0.754 | 0.754 |
| All PLC | M22, first 9 months | 0.73 | 3 | 0.866 | 0.486 | 0.486 |
| HCC | M21, all follow-up | 2.77 | 3 | 0.429 | 0.771 | 0.108 |
| HCC | M22, first 9 months | 4.06 | 3 | 0.255 | 0.300 | 0.089 |
| ICC | M21, all follow-up | 3.40 | 3 | 0.334 | 0.747 | 0.090 |
| ICC | M22, first 9 months | 1.00 | 3 | 0.802 | 0.728 | 0.388 |

No test gave p below 0.05 (smallest overall p 0.255, smallest single-term p 0.089). That is no evidence against proportional hazards, not proof of them: with groups this small a real departure could be missed.

## 3. Logistic regression

No values are imputed. Predictors were chosen on clinical grounds, not by testing them. Performance status is not in the death model because BCLC stage already uses it.

### Symptomatic presentation, all patients

Outcome: presented with symptoms. 450 patients, 201 events, 4 parameters (50 of the rarer outcome per parameter). Left out for missing values: 0.

| Term | Odds ratio | 95% interval | p |
|---|---|---|---|
| Pandemic year (vs the year before) | 1.84 | 1.20 to 2.81 | 0.005 |
| Age, per 10 years | 0.96 | 0.79 to 1.17 | 0.680 |
| Male | 0.68 | 0.42 to 1.11 | 0.127 |
| HCC (vs ICC) | 0.14 | 0.09 to 0.23 | <0.001 |

Bootstrap validation (500 resamples).

| Measure | Apparent | Corrected for optimism |
|---|---|---|
| c-statistic (0.5 is chance, 1 is perfect) | 0.74 | 0.73 |
| Calibration slope (1 is ideal) | 1.00 | 0.96 |
| Calibration in the large (0 is ideal) | 0.00 | 0.00 |
| Brier score (lower is better) | 0.20 | 0.20 |

Predicted and observed risk, in fifths from lowest to highest predicted risk (same data as the fit):

| Fifth | Patients | Mean predicted | Observed events |
|---|---|---|---|
| 1 | 90 | 23% | 23 (26%) |
| 2 | 90 | 27% | 18 (20%) |
| 3 | 90 | 36% | 36 (40%) |
| 4 | 90 | 57% | 53 (59%) |
| 5 | 90 | 80% | 71 (79%) |

### Death within 9 months, HCC

Outcome: died within 9 months. 310 patients, 119 events, 7 parameters (17 of the rarer outcome per parameter). Left out for missing values: 0.

Stages 0, A and B are pooled as the reference. B was first kept separate, but the 0 and A group had fewer than 5 deaths and many bootstrap resamples could not be fitted, so the grouping was changed after seeing that.

Read the period term with care: stage and presentation route may themselves have changed with the period, so this is not the overall pandemic effect (the 9-month survival comparison, M17, is closer to that). Surveillance finds tumours earlier, so its lower odds may partly reflect lead time.

| Term | Odds ratio | 95% interval | p |
|---|---|---|---|
| Pandemic year (vs the year before) | 0.81 | 0.46 to 1.45 | 0.480 |
| Age, per 10 years | 1.06 | 0.79 to 1.41 | 0.693 |
| Male | 1.29 | 0.63 to 2.65 | 0.490 |
| BCLC C (vs 0, A or B) | 8.91 | 3.74 to 21.24 | <0.001 |
| BCLC D (vs 0, A or B) | 29.06 | 10.93 to 77.24 | <0.001 |
| Found by surveillance (vs incidental) | 0.44 | 0.21 to 0.92 | 0.029 |
| Presented with symptoms (vs incidental) | 3.03 | 1.56 to 5.89 | 0.001 |

Bootstrap validation (498 resamples). 2 resamples could not be fitted and were left out.

| Measure | Apparent | Corrected for optimism |
|---|---|---|
| c-statistic (0.5 is chance, 1 is perfect) | 0.82 | 0.81 |
| Calibration slope (1 is ideal) | 1.00 | 0.90 |
| Calibration in the large (0 is ideal) | 0.00 | -0.01 |
| Brier score (lower is better) | 0.16 | 0.17 |

Predicted and observed risk, in fifths from lowest to highest predicted risk (same data as the fit):

| Fifth | Patients | Mean predicted | Observed events |
|---|---|---|---|
| 1 | 62 | 5% | Hidden |
| 2 | 62 | 17% | Hidden |
| 3 | 62 | 36% | 27 (44%) |
| 4 | 62 | 57% | 33 (53%) |
| 5 | 62 | 77% | 47 (76%) |

## 4. What these group sizes could detect

Smallest true change detectable with 80% power at a two-sided 5% level, from the group sizes and the pre-pandemic rate. These are design calculations, not power worked out from the observed differences, and they ignore multiple testing.

| Population | Measure | Patients before and during | Before | Rise detectable | Fall detectable |
|---|---|---|---|---|---|
| All PLC | Symptomatic presentation | 266 and 184 | 39% | +13 points | -13 points |
| All PLC | Alive at 9 months | 266 and 184 | 61% | +13 points | -13 points |
| HCC | Symptomatic presentation | 190 and 120 | 24% | +15 points | -13 points |
| HCC | Alive at 9 months | 190 and 120 | 63% | +15 points | -16 points |
| ICC | Symptomatic presentation | 76 and 64 | 75% | +18 points | -23 points |
| ICC | Alive at 9 months | 76 and 64 | 55% | +22 points | -23 points |

Hazard ratios (Schoenfeld's formula):

| Population | Follow-up | Deaths | Above 1 | Below 1 |
|---|---|---|---|---|
| All PLC | All follow-up | 264 | 1.42 or more | 0.70 or less |
| All PLC | First 9 months | 195 | 1.50 or more | 0.66 or less |
| HCC | All follow-up | 163 | 1.57 or more | 0.64 or less |
| HCC | First 9 months | 119 | 1.69 or more | 0.59 or less |
| ICC | All follow-up | 101 | 1.75 or more | 0.57 or less |
| ICC | First 9 months | 76 | 1.91 or more | 0.52 or less |

## 5. A hypothetical surveillance reminder trial

**SIMULATED DATA. No patient was randomised and no reminder was sent.** The protocol is in [docs/experiment_protocol.md](../docs/experiment_protocol.md).

Assumed on-time surveillance: 60% with usual care, 70% with reminders. That needs 356 patients per arm with an outcome, or 396 randomised allowing for 10% dropout.

One simulated trial, analysed as the protocol sets out:

|  | Usual care | Reminders |
|---|---|---|
| Randomised | 394 | 398 |
| With an outcome | 358 | 357 |
| On-time surveillance | 214 (59.8%) | 253 (70.9%) |

Difference 11.1 points (95% interval 4.1 to 17.9), p 0.002. Sample ratio check p 0.915.

Over 20000 simulated trials of 356 per arm: the test found the difference in 80.7% (target 80%), and reported one in 5.3% when the arms were truly equal (target 5%).

Patients per arm needed under other assumptions:

| On time with usual care | To detect +10 points | To detect +15 points |
|---|---|---|
| 50% | 388 | 170 |
| 60% | 356 | 152 |
| 70% | 294 | 121 |
| 80% | 199 | 76 |
