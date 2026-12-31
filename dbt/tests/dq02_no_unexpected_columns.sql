{{ config(severity='warn') }}
{% set columns = source_columns() %}
select column_name
from (describe select * from {{ ref('raw_referrals') }})
where column_name not in (
    'record_number'
    {% for column in columns['text'] + columns['integer'] + columns['number'] %}, '{{ column }}'{% endfor %}
)
