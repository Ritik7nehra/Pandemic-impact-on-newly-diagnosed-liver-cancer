{# Every recorded value must be a label in reference/codebook.csv. `extra` lists accepted aliases. #}
{% test in_codebook(model, column_name, extra=[]) %}
    select {{ column_name }}
    from {{ model }}
    where {{ column_name }} is not null
      and {{ column_name }} not in (
          select label from {{ ref('stg_codebook') }} where source_column = '{{ column_name }}'
          {% for value in extra %}union all select '{{ value }}'{% endfor %}
      )
{% endtest %}

{% test in_range(model, column_name, low, high) %}
    select {{ column_name }}
    from {{ model }}
    where {{ column_name }} < {{ low }} or {{ column_name }} > {{ high }}
{% endtest %}

{% test unique_together(model, columns) %}
    select {{ columns | join(', ') }}
    from {{ model }}
    group by {{ columns | join(', ') }}
    having count(*) > 1
{% endtest %}
