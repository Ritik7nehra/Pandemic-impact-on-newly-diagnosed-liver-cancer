{# The source columns by kind. tests/test_dbt.py checks this list against plc/schema.py. #}
{% macro source_columns() %}
    {{ return({
        'text': [
            'Cancer', 'Year', 'Bleed', 'Mode_Presentation', 'Gender', 'Etiology', 'Cirrhosis',
            'HCC_TNM_Stage', 'HCC_BCLC_Stage', 'ICC_TNM_Stage', 'Treatment_grps', 'Alive_Dead',
            'Type_of_incidental_finding', 'Surveillance_programme', 'Surveillance_effectiveness',
            'Mode_of_surveillance_detection', 'Date_incident_surveillance_scan', 'Prev_known_cirrhosis'
        ],
        'integer': ['Month', 'Age', 'PS'],
        'number': [
            'Size', 'Survival_fromMDM', 'Time_diagnosis_1st_Tx', 'Time_MDM_1st_treatment',
            'Time_decisiontotreat_1st_treatment', 'Months_from_last_surveillance'
        ]
    }) }}
{% endmacro %}

{# Unify en and em dashes. #}
{% macro plain_dashes(expression) -%}
    replace(replace({{ expression }}, chr(8212), '-'), chr(8211), '-')
{%- endmacro %}

{# Trim, unify dashes and turn blank markers into NULL, as plc.transform does. #}
{% macro clean_text(expression) -%}
    {%- set trimmed = plain_dashes("trim(" ~ expression ~ ", ' ' || chr(9) || chr(10) || chr(13) || chr(160))") -%}
    case
        when {{ trimmed }} in (
            '', 'NA', 'N/A', 'n/a', '<NA>', '#N/A', '#N/A N/A', '#NA', 'NULL', 'null', 'None',
            'NaN', 'nan', '-NaN', '-nan', '1.#IND', '1.#QNAN', '-1.#IND', '-1.#QNAN'
        ) then null
        else {{ trimmed }}
    end
{%- endmacro %}
