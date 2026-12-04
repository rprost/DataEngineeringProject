with observations as (
    select distinct on (developer_code, observed_at)
        developer_code,
        observed_at as valid_from,
        coalesce(developer_name, 'Unknown') as developer_name,
        coalesce(publisher, 'Unknown') as publisher
    from {{ ref('int_steam_metadata') }}
    where developer_code <> 'unknown'
    order by developer_code, observed_at, appid
),

changes as (
    select *,
        lag(valid_from) over developer_history is null
        or (developer_name, publisher) is distinct from (
            lag(developer_name) over developer_history,
            lag(publisher) over developer_history
        ) as changed
    from observations
    window developer_history as (partition by developer_code order by valid_from)
),

versions as (
    select
        developer_code,
        valid_from,
        developer_name,
        publisher,
        lead(valid_from) over (partition by developer_code order by valid_from) as valid_to
    from changes
    where changed

    union all

    select 'unknown', timestamp '1970-01-01', 'Unknown', 'Unknown', null
)

select
    {{ stable_key("developer_code || ':' || extract(epoch from valid_from)::text") }} as developer_key,
    {{ stable_key('developer_code') }} as developer_id,
    developer_name,
    publisher,
    valid_from,
    valid_to,
    valid_to is null as is_current
from versions
