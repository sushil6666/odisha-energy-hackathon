with x as (select max(created_at) filter (split='train') as a, min(created_at) filter (split='valid') as b,
 max(created_at) filter (split='valid') as c, min(created_at) filter (split='test') as d from {{ ref('p6_split') }})
select 1 as bad from x where not (b - a >= interval 1 day and d - c >= interval 1 day)
