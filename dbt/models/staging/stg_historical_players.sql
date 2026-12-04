-- extract the app id and convert the CSV fields to dates and numbers
select
    substring(url from '/app/([0-9]+)')::integer as appid,
    date_trunc('month', nullif(trim(activity_date), '')::date)::date as month_start,
    trim(game_name) as game_name,
    nullif(replace(trim(avg_players), ',', ''), '')::numeric(14, 2) as avg_players,
    nullif(replace(trim(peak_players), ',', ''), '')::integer as peak_players
from {{ source('bronze', 'historical_players') }}
