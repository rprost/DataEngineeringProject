select
    appid,
    collected_at at time zone 'UTC' as observed_at,
    nullif(trim(payload ->> 'name'), '') as game_name,
    nullif(trim(split_part(payload ->> 'genre', ',', 1)), '') as genre_name,
    nullif(trim(split_part(payload ->> 'developer', ',', 1)), '') as developer_name,
    nullif(trim(split_part(payload ->> 'publisher', ',', 1)), '') as publisher,
    nullif(trim(payload ->> 'release_date'), '')::date as release_date,
    (nullif(trim(payload ->> 'price'), '')::numeric / 100)::numeric(10, 2) as current_price
from {{ source('bronze', 'steam_metadata') }}
