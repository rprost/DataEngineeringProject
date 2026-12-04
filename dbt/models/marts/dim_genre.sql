with latest_labels as (
    select distinct on (lower(genre_name))
        lower(genre_name) as genre_code,
        genre_name
    from {{ ref('int_steam_metadata') }}
    where genre_name is not null and lower(genre_name) <> 'unknown'
    order by lower(genre_name), observed_at desc, appid
)

select
    {{ stable_key('genre_code') }} as genre_key,
    genre_name
from latest_labels

union all

select {{ stable_key("'unknown'") }}, 'Unknown'
