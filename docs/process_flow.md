# Process flow

## From source file to report

```mermaid
flowchart TD
    A[covid-liver.csv] --> B{Schema and range checks DQ01-DQ13}
    B -- error --> X[Stop and report counts]
    B -- ok or warnings --> C[plc.transform: derived fields]
    C --> D{Reconciliation RC01-RC05}
    D -- error --> X
    D -- ok --> E[plc.metrics: M01-M26]
    E --> F[plc.privacy: small-cell suppression]
    F --> G[reports and BI CSVs]
    F --> H[analysis_summary.md]
    F --> I[plc.narrative]
    C --> J[dashboard and static page: aggregates only]
    C --> K[local SQLite mart: row level, not committed]
    E --> L[comparison with published values]
```

## Optional AI narrative

```mermaid
sequenceDiagram
    participant T as Metric table (suppressed)
    participant C as plc.narrative
    participant M as Claude API
    T->>C: values, intervals, flags
    C->>M: metric names, definitions, direction of change (no values)
    M-->>C: sentences with {pre} and {pandemic} placeholders
    C->>C: verify every sentence
    alt all rules pass
        C->>C: insert values, intervals and metric IDs
        Note over C: labelled "AI-generated draft. Needs human review."
    else any rule fails
        C->>C: discard the draft and use the fixed template
    end
```

## Change workflow

1. Record the question or change and which requirement it affects.
2. Update the metric definition in `plc/metrics.py` first.
3. Add or update a test.
4. Run `python run_analysis.py` and review the differences in `reports/`.
5. Open a pull request. CI repeats the checks.
