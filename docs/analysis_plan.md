# Analysis methods, bias and limitations

The study had already been published when this was written, so these methods are not pre-registered. All comparisons are exploratory.

## Methods

| Quantity | Estimate and interval | Test |
|----------|-----------------------|------|
| Referral volume | Rate ratio of two 12-month counts, exact conditional Poisson interval | Exact binomial |
| Proportions | Wilson interval per window; Newcombe interval for the difference | Fisher for haemorrhage; none otherwise |
| Distributions | Cramer's V as effect size | Chi-square, Monte Carlo when a cell is small |
| Median size, age, wait | Bootstrap interval for the difference (fixed seed) | Mann-Whitney |
| Mean size | Difference with Welch interval | Welch t-test |
| Survival at 6 and 9 months | Exact proportion when nobody is censored before the horizon, otherwise Kaplan-Meier | Interval for the difference |
| Median survival | Kaplan-Meier: first time survival is 0.5 or less | Log-rank |
| Mean survival to 9 months | Restricted mean with Greenwood standard error | Interval for the difference |
| Hazard ratio | Cox model adjusted for age and gender; stratified by cancer type when pooled | Wald |
| Symptomatic presentation; death within 9 months (HCC) | Logistic regression, validated by bootstrap | Wald |
| Monthly referrals | c-chart with limits from the pre-pandemic months ([quality_improvement.md](quality_improvement.md)) | Special-cause rules |

The Cox model leaves out stage, tumour size and presentation on purpose. They may be changed by the period itself, so adjusting for them would remove part of what is being described. The proportional-hazards assumption is tested in R (`cox.zph`); no test gave p below 0.05, which with groups this small is not proof that hazards are proportional. The second hazard ratio (M22) censors everyone at 9 months so follow-up is equal.

R recomputes the Kaplan-Meier, log-rank, Cox and logistic results from the source file as a check on the Python code. Results, models, detectable differences and a hypothetical trial are in [reports/statistics.md](../reports/statistics.md). Those logistic models were added later and their p-values are not part of the Holm adjustment below.

## Multiple comparisons

Many tests are run. P-values are Holm-adjusted across all of them in `reports/bi/fact_metric.csv`, and the executive summary lists which survive. Intervals are not adjusted. A single interval that excludes "no change" is a lead to follow up, not a confirmed finding.

## Follow-up differences

Patients still alive had been followed for at least 21 months if referred before the pandemic, and at least 9 if referred during it. Comparing raw follow-up times or the share still alive would favour the earlier group. This project uses fixed horizons (9 months is the longest that every living patient reached), Kaplan-Meier estimates and a truncated Cox model.

## Missing data

No values are imputed. Each metric uses the records where its field is filled, and `reports/data_quality.md` shows missingness by cancer type. Cirrhosis, etiology, HCC staging and surveillance programme are essentially absent for ICC, so those comparisons are HCC only. Tumour size is missing far more often for ICC than HCC; if size was recorded more readily for some patients than others, size comparisons are biased.

## Bias and limitations

- **Referral bias.** Only referred people appear. If some people were not referred during the pandemic, the referred group is a different mix, and a change in stage can reflect who arrived as much as how disease progressed.
- **Lead time and detection.** Less surveillance or imaging would move diagnosis later, which changes survival measured from diagnosis.
- **One baseline year.** Existing trends and normal year-to-year variation cannot be separated from the change.
- **One centre.** Results may not apply to other regions or health systems.
- **Small groups.** ICC has 76 and 64 records, so intervals are wide and subgroups are often too small to report.
- **Recording and collection method.** Data come from a clinical audit. The authors' README says the pandemic group was collected prospectively and the pre-pandemic group retrospectively. Missing data or misclassification may therefore differ between the groups, and recording practice may have changed between years.
- **No confounder data.** There are no fields for ethnicity, deprivation, comorbidity or COVID-19 infection.
- **Waiting times.** Fewer referrals can shorten waits without any change in the pathway. Records with a negative time or supportive care only are left out.

## Why no causal methods

| Method | Why it is not used |
|--------|--------------------|
| Difference-in-differences | There is no group unaffected by the pandemic |
| Propensity score methods | Exposure is calendar period, and the variables that differ are plausible consequences of it |
| Interrupted time series | Twelve monthly points per period cannot separate trend, season and change |
| Financial or ROI model | The data has no cost fields. No savings are estimated |

Measures such as HEDIS or STAR ratings apply to US health-plan populations and have no meaning for this UK single-centre cancer audit.

## Comparison with the published study

`reports/publication_reconciliation.csv` compares values from the paper's tables and text with values computed here. Of 170, **123 match and 9 differ**. The other 38 are counts of 1 to 4, or counts that would let one be worked out, and are marked `hidden` in the report and in `reference/published_values.csv`. All 38 matched when last compared, on 31 December 2026, before they were removed.

| Differences | Explanation |
|-------------|-------------|
| 4 p-values | Different test (Welch instead of pooled t; Fisher instead of Pearson) or Monte Carlo variation |
| 3 ICC pre-pandemic values: surveillance 7 vs 6, symptomatic 57 vs 58, median wait 1.7 vs 1.6 months | **Unexplained** |
| HCC TNM stage p-value, 0.43 vs 0.19 | The paper's own Table 1 counts give 0.43 by Pearson chi-square, so the printed 0.19 does not follow from them. The same calculation on Table 2 gives the printed 0.002 |
| ICC waiting-time p-value, 0.40 vs 0.64 | **Unexplained** |

The repository CSV matches the published spreadsheet, so it is not the cause of these differences. The unexplained ones could come from the paper using a different version of the data, from a reporting slip, or from choices the paper does not describe. They have not been raised with the authors.
