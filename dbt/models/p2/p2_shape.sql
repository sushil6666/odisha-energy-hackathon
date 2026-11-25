-- Average day per meter, scaled to sum 1: shape is kept apart from size.
with h as (select p.meter_id, s.split, extract(hour from h.hour_at)::int as hr, avg(h.kwh) as kwh, count(*) as n
  from {{ ref('p2_hourly') }} h join {{ ref('p2_profile') }} p using (meter_id)
  join {{ ref('p2_split') }} s on s.month = date_trunc('month', h.hour_at) group by 1,2,3)
select meter_id, split, hr, kwh, n,
  kwh / nullif(sum(kwh) over (partition by meter_id, split), 0) as share
from h qualify count(*) over (partition by meter_id, split) = 24
