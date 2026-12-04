-- check the business key across game versions
select g.appid, f.date_key, count(*) as row_count
from {{ ref('fact_game_activity') }} f
join {{ ref('dim_game') }} g using (game_key)
group by g.appid, f.date_key
having count(*) > 1
