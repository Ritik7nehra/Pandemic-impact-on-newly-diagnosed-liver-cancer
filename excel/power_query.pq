// Loads the aggregate CSV files written by run_analysis.py and adds each metric's name and unit.
// Set Folder to your own copy of reports/bi/, ending with a slash.
let
    Folder = "/path/to/reports/bi/",
    Read = (name as text) => Table.PromoteHeaders(
        Csv.Document(File.Contents(Folder & name), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
        [PromoteAllScalars = true]
    ),
    Facts = Read("fact_metric.csv"),
    Metrics = Read("dim_metric.csv"),
    Joined = Table.NestedJoin(Facts, {"metric_id"}, Metrics, {"metric_id"}, "metric", JoinKind.LeftOuter),
    Expanded = Table.ExpandTableColumn(Joined, "metric", {"name", "unit"}),
    Typed = Table.TransformColumnTypes(
        Expanded,
        {
            {"value", type number}, {"ci_low", type number}, {"ci_high", type number},
            {"numerator", type number}, {"denominator", type number},
            {"p_value", type number}, {"p_holm", type number}, {"suppressed", type logical}
        },
        "en-US"
    )
in
    Typed
