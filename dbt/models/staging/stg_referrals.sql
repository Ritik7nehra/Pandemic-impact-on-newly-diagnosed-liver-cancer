-- Cleaned and typed source columns. A value that is not a number becomes NULL (check DQ04 counts them).
{% set columns = source_columns() %}
select
    record_number,
    {% for column in columns['text'] %}
    {{ clean_text(column) }} as "{{ column }}",
    {% endfor %}
    {% for column in columns['integer'] + columns['number'] %}
    try_cast({{ clean_text(column) }} as double) as "{{ column }}"{{ "," if not loop.last }}
    {% endfor %}
from {{ ref('raw_referrals') }}
