select lower(developer_name), lower(publisher), count(*)
from {{ ref('developer_aliases') }}
group by lower(developer_name), lower(publisher)
having count(*) > 1
