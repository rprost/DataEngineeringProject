{% macro stable_key(value) -%}
    ('x' || left(md5({{ value }}), 16))::bit(64)::bigint
{%- endmacro %}
