-- Code-to-label list from reference/codebook.csv, with the same dash rule as the data.
select
    "column" as source_column,
    code,
    {{ plain_dashes('label') }} as label
from read_csv('{{ env_var("PLC_CODEBOOK", "../reference/codebook.csv") }}', header = true, all_varchar = true)
