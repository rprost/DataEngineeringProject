-- each month in the source should reach the fact table
select appid, month_start
from {{ ref('stg_historical_players') }}

except

select g.appid, d.month_start
from {{ ref('fact_game_activity') }} f
join {{ ref('dim_game') }} g using (game_key)
join {{ ref('dim_date') }} d using (date_key)
