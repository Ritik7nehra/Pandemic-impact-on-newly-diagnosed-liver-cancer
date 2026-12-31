# Quality improvement: referrals and surveillance

**Status: a worked example for a portfolio.** No improvement work has been carried out, and nobody at the centre was consulted. The control chart uses the published audit; the driver diagram is a general draft; the improvement cycle is fictional.

## 1. Were the pandemic months unusual?

A control chart separates the ordinary month-to-month variation of a process from changes too large or too patterned to be put down to it.

| Choice | Reason |
|---|---|
| Measure | New primary liver cancer referrals by month of first MDT discussion (M01) |
| Chart | c-chart, because these are counts over equal periods |
| Baseline | The 12 pre-pandemic months. Limits are then held fixed |
| Rules | A point outside the limits; 8 in a row on one side of the centre; 6 in a row rising or falling; 2 of 3 beyond two sigma on one side; 15 in a row within one sigma |
| Split by cancer type | Not done: some months would have fewer than 5 |

The thresholds are those of Provost and Murray, *The Health Care Data Guide*, figure 4.5 ([reproduced here](https://c-baillie.github.io/rules/)). Two choices are this project's own: the two-of-three rule needs both points on the same side, which is stricter than the figure, and points on the centre line (runs) and repeated values (trends) are not counted. No month here is more than two sigma above the centre, so the first choice changes nothing.

The results below are written by `python -m plc.spc`, and a test fails if they go out of date.

<!-- spc:start -->
**Centre line 22.17 referrals a month; lower limit 8.04; upper limit 36.29** (c-chart).

| Month | Before the pandemic | During the pandemic |
|---|---|---|
| Mar | 20 | 9 \* |
| Apr | 20 | 20 \* |
| May | 19 | 8 \* |
| Jun | 29 | 13 \* |
| Jul | 21 | 18 \* |
| Aug | 21 | 13 \* |
| Sep | 21 | 16 \* |
| Oct | 27 | 22 \* |
| Nov | 25 | 14 \* |
| Dec | 14 | 8 \* |
| Jan | 24 | 18 \* |
| Feb | 25 | 25 |

\* part of at least one signal.

Signals:

- May 2020: 8 referrals, below the lower limit.
- Dec 2020: 8 referrals, below the lower limit.
- 11 months in a row below the centre line, Mar 2020 to Jan 2021.
- Two of three months more than two sigma below the centre: Mar 2020 (9), May 2020 (8).

**Check with an individuals (XmR) chart** (limits 10.32 to 34.01): 3 months outside the limits, against 2 on the c-chart; the longest run on one side of the centre is 11 months.
<!-- spc:end -->

**How to read this**

- The run below the centre line is the stronger sign. It does not depend on any single month.
- Both months below the limit had 8 referrals against a limit of 8.04. A margin that small is not worth leaning on, and the limit itself is uncertain.
- Limits from 12 points are **provisional**. More baseline points, often 20 or more, are usually advised.
- **Season cannot be separated.** There is one baseline year, so a usual dip in any month cannot be told from a new one.
- A signal is not a cause, and fewer referrals do not mean fewer cancers.
- Months rest on the assumption that month 1 in the source is March ([requirements](requirements.md#assumptions), A2).

## 2. Driver diagram: on-time surveillance

A draft of what would need to be true for more people to have their liver ultrasound on time. It comes from general knowledge of surveillance pathways, not from mapping any local one. Read it from the aim on the left.

```mermaid
flowchart LR
    AIM["Aim: more people at risk have their liver ultrasound on time (within 7 months of the last one)"]
    P1["People at risk are identified and on a register"]
    P2["Each scan is booked before it is due"]
    P3["People attend"]
    P4["Results are read and acted on"]
    AIM --- P1 & P2 & P3 & P4
    P1 --- S1["Cirrhosis is recognised in primary and secondary care"]
    P1 --- S2["One register, with a named owner"]
    P2 --- S3["Next due date set at each scan"]
    P2 --- S4["Ultrasound capacity is reserved"]
    P3 --- S5["People know why the scan matters"]
    P3 --- S6["Times and places they can reach"]
    P4 --- S7["Incomplete or unclear scans trigger another test"]
    S1 --- C1(["Idea: search records for coded liver disease"])
    S2 --- C1
    S3 --- C2(["Idea: book the next scan at the visit"])
    S4 --- C2
    S5 --- C3(["Idea: text and phone reminders"])
    S6 --- C3
    S7 --- C4(["Idea: a weekly list of results without a plan"])
```

### Measures

| Type | Measure | Can this audit supply it? |
|---|---|---|
| Outcome | Share of HCC found by surveillance (M03) | Yes |
| Process | Share of due ultrasounds done within 7 months | No. Needs the surveillance register and radiology dates |
| Process, nearest available | Consistent surveillance among programme patients (M15) | Partly: only people who went on to have cancer |
| Balancing | Wait for other ultrasound requests | No. Needs radiology data |

An aim in real use would name a starting value, a target and a date. None is given because no local starting value has been measured.

## 3. Improvement cycle (PDSA), fictional example

> **FICTIONAL.** This cycle was never run. The clinic, people and plan are invented to show the form. There are no results.

**Change idea:** book the next ultrasound before the person leaves their clinic visit.

| Step | Entry |
|---|---|
| **Plan**: objective | Find out whether booking at the visit is workable in one clinic |
| Plan: questions | Can the booking be made during the visit? Does it add much time? |
| Plan: prediction | Most eligible people leave with a date, adding under five minutes each |
| Plan: who, where, when | A clinic nurse and a booking clerk; one hepatology clinic; two weeks |
| Plan: data | For each eligible person: date given (yes or no), minutes taken, reason if no date |
| **Do** | *Not run.* Record what happened, including anything unplanned |
| **Study** | *Not run.* Compare the data with the prediction, and say what was learned |
| **Act** | *Not run.* Adopt, adapt or abandon, and name the next cycle |

A PDSA cycle tests whether a change can work locally. It would not show that the change caused an improvement; the [hypothetical trial](experiment_protocol.md) is the design for that question.
