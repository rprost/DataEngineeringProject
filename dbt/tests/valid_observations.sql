select 'historical players' as source, appid
from {{ ref('stg_historical_players') }}
where appid <= 0 or avg_players < 0 or peak_players < avg_players

union all

select 'steam metadata', appid
from {{ ref('stg_steam_metadata') }}
where current_price < 0
