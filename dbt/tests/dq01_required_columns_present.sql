{% set columns = source_columns() %}
select expected.name
from (values {% for column in columns['text'] + columns['integer'] + columns['number'] %}('{{ column }}'){{ "," if not loop.last }}{% endfor %}) as expected (name)
where expected.name not in (
    select column_name from (describe select * from {{ ref('raw_referrals') }})
)
