select 'historical_players' as empty_source
where not exists (select 1 from {{ source('bronze', 'historical_players') }})

union all

select 'steam_metadata'
where not exists (select 1 from {{ source('bronze', 'steam_metadata') }})
