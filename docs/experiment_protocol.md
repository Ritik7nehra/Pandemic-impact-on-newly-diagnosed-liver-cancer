# Protocol: reminders for liver cancer surveillance (hypothetical)

**Status: a design exercise.** This trial has not been run, approved, registered or funded. No patient has been contacted. The only results that exist for it are simulated (section 5 of [reports/statistics.md](../reports/statistics.md)).

## Question

For people already on a liver cancer surveillance register, does adding reminders to usual care raise the share who have their next ultrasound on time?

## Why ask it

Surveillance usually means a liver ultrasound about every six months for people at high risk, mainly those with cirrhosis. In this audit, among HCC patients on a surveillance programme with adherence recorded, 56 of 72 had been consistent before the pandemic and 20 of 42 during it (M15). That is context only. It is a different measure from the outcome below, it describes people who already had cancer, and it does not show that reminders would help.

## Design

| Item | Choice |
|---|---|
| Design | Two-arm, parallel-group, superiority trial, randomised 1:1 |
| Population | Adults on a surveillance register whose next ultrasound falls due in about one month |
| Exclusions | Known liver cancer; scan already booked for another reason; no way to be contacted; declined reminders |
| Control | Usual appointment letter |
| Intervention | Usual letter, plus a text message two weeks before the due date and a phone call if no scan is booked by the due date |
| Allocation | Computer-generated, concealed until enrolment, by someone not involved in the person's care |
| Blinding | Patients and staff making calls cannot be blinded. The person extracting outcomes does not know the arm |

## Outcomes

- **Primary:** ultrasound completed no more than seven months after the previous one (six months plus one month's grace), taken from the radiology system.
- **Secondary:** days from due date to scan; missed appointments; complaints and requests to stop messages.
- **Not an outcome:** cancer stage and survival. A trial of this size cannot detect changes in them, and no such claim would be made from it.

## Sample size

Assumptions, chosen for the exercise and not estimated from any data: 60% on time with usual care; a rise to 70% is the smallest worth acting on; 80% power; two-sided 5% level; 10% of people without an outcome (for example, moved away or died before the scan was due).

This needs **356 patients per arm** with an outcome, so **396 randomised per arm** (792 in total). `plc/power.py` computes these, and section 5 of the report shows how they change with the assumptions. A real trial would first measure the current on-time rate locally. This audit cannot say how many people are on such a register, so recruitment feasibility is unknown.

## Analysis

1. **Allocation check.** Test that the arm sizes fit a 1:1 ratio. If p is below 0.001, find the cause before looking at outcomes.
2. **Primary analysis.** By randomised group, whatever contact actually happened: difference in the share on time, with a Newcombe 95% interval and a two-proportion z-test.
3. **Sensitivity analysis.** Repeat, counting every missing outcome as not on time.
4. **One look.** No interim analysis of the primary outcome, so no adjustment for repeated looks.
5. **Subgroups** (cause of liver disease, age band) are descriptive only.

The simulation covers steps 1 and 2. Its outcomes are missing completely at random, which is kinder than real life.

## Safety, consent and data

- Messages must not reveal a diagnosis to someone reading the phone.
- People can stop reminders at any time without affecting their care, and usual care is never withdrawn.
- A real study would need ethics and research-governance review, a decision on whether consent is needed, and a data protection assessment before any patient data was used.
