with monthly as (
    select *,
        lag(month_start) over game_months as previous_month,
        lag(avg_players) over game_months as previous_avg
    from {{ ref('stg_historical_players') }}
    window game_months as (partition by appid order by month_start)
),

first_metadata as (
    select distinct on (appid) appid, observed_at, genre_name, developer_code
    from {{ ref('int_steam_metadata') }}
    order by appid, observed_at
),

first_game as (
    select distinct on (appid) appid, game_key
    from {{ ref('dim_game') }}
    order by appid, valid_from
)

select
    g.game_key,
    d.date_key,
    ge.genre_key,
    dev.developer_key,
    m.avg_players,
    m.peak_players,
    case when m.previous_month = (m.month_start - interval '1 month')::date
        then m.avg_players - m.previous_avg
    end::numeric(14, 2) as player_gain,
    case when m.previous_month = (m.month_start - interval '1 month')::date
        then 100 * (m.avg_players - m.previous_avg) / nullif(m.previous_avg, 0)
    end::numeric(10, 2) as player_change_percentage
from monthly m
join first_game g using (appid)
join {{ ref('dim_date') }} d using (month_start)
left join first_metadata meta using (appid)
join {{ ref('dim_genre') }} ge
    on ge.genre_key = {{ stable_key("coalesce(lower(meta.genre_name), 'unknown')") }}
join {{ ref('dim_developer') }} dev
    on dev.developer_id = {{ stable_key("coalesce(meta.developer_code, 'unknown')") }}
    and coalesce(meta.observed_at, timestamp '1970-01-01') >= dev.valid_from
    and (dev.valid_to is null or meta.observed_at < dev.valid_to)
