-- One row per value that is present but not a number, or not a whole number where one is required.
{% set columns = source_columns() %}
{% for column in columns['integer'] + columns['number'] %}
select '{{ column }}' as column_name
from (select {{ clean_text(column) }} as value from {{ ref('raw_referrals') }}) as cleaned
where value is not null and (
    try_cast(value as double) is null
    {% if column in columns['integer'] %} or try_cast(value as double) % 1 <> 0 {% endif %}
)
{{ "union all" if not loop.last }}
{% endfor %}
