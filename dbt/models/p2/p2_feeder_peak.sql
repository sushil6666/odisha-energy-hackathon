-- The actual peak hour of each feeder, train months only.
select p.feeder_id, h.hour_at as peak_at, sum(h.kwh) as peak_kw
from {{ ref('p2_hourly') }} h join {{ ref('p2_profile') }} p using (meter_id)
join {{ ref('p2_split') }} s on s.month = date_trunc('month', h.hour_at) and s.split = 'train'
group by 1, 2 qualify row_number() over (partition by p.feeder_id order by sum(h.kwh) desc) = 1
