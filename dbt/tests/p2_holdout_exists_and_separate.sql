select 1 as bad from (select count(*) filter (is_holdout) as n, count(*) filter (not is_holdout) as k from {{ ref('p2_profile') }}) where n = 0 or k = 0
union all
select 1 from (select transformer_id from {{ ref('p2_profile') }} group by 1 having count(distinct is_holdout) > 1)
