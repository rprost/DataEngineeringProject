with month_bounds as (
    select min(month_start) as first_month, max(month_start) as last_month
    from {{ ref('stg_historical_players') }}
)

select
    (extract(year from month_start) * 100 + extract(month from month_start))::integer as date_key,
    month_start::date as month_start,
    extract(month from month_start)::smallint as month,
    extract(quarter from month_start)::smallint as quarter,
    extract(year from month_start)::smallint as year
from month_bounds
cross join lateral generate_series(first_month, last_month, interval '1 month') as months(month_start)
