select
    m.*,
    case
        when m.developer_name is null and m.publisher is null then 'unknown'
        else coalesce(a.developer_code, jsonb_build_array(lower(m.developer_name), lower(m.publisher))::text)
    end as developer_code
from {{ ref('stg_steam_metadata') }} m
left join {{ ref('developer_aliases') }} a
    on lower(m.developer_name) = lower(a.developer_name)
    and lower(m.publisher) = lower(a.publisher)
