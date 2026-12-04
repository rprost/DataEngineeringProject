with versions as (
    select 'game' as dimension, appid::bigint as entity_id, valid_from, valid_to, is_current
    from {{ ref('dim_game') }}

    union all

    select 'developer', developer_id, valid_from, valid_to, is_current
    from {{ ref('dim_developer') }}
),

windows as (
    select *,
        lead(valid_from) over (
            partition by dimension, entity_id order by valid_from
        ) as next_start,
        count(*) filter (where is_current) over (
            partition by dimension, entity_id
        ) as current_count
    from versions
)

select *
from windows
where current_count <> 1
    or (valid_to is not null and valid_to <= valid_from)
    or valid_to is distinct from next_start
    or is_current is distinct from (valid_to is null)
