with historical_games as (
    select appid, min(month_start) as first_month, max(game_name) as game_name
    from {{ ref('stg_historical_players') }}
    group by appid
),

observations as (
    select
        m.appid,
        m.observed_at as valid_from,
        coalesce(m.game_name, h.game_name, 'Steam app ' || m.appid) as game_name,
        m.release_date,
        m.current_price
    from {{ ref('int_steam_metadata') }} m
    left join historical_games h using (appid)

    union all

    -- keep games with historical activity even when the API does not cover them
    select h.appid, h.first_month::timestamp, coalesce(h.game_name, 'Steam app ' || h.appid), null, null
    from historical_games h
    where not exists (
        select 1
        from {{ ref('int_steam_metadata') }} m
        where m.appid = h.appid
    )
),

changes as (
    select *,
        lag(valid_from) over game_history is null
        or (game_name, release_date, current_price) is distinct from (
            lag(game_name) over game_history,
            lag(release_date) over game_history,
            lag(current_price) over game_history
        ) as changed
    from observations
    window game_history as (partition by appid order by valid_from)
),

versions as (
    select *, lead(valid_from) over (partition by appid order by valid_from) as valid_to
    from changes
    where changed
)

select
    {{ stable_key("appid::text || ':' || extract(epoch from valid_from)::text") }} as game_key,
    appid,
    game_name,
    release_date,
    current_price,
    valid_from,
    valid_to,
    valid_to is null as is_current
from versions
