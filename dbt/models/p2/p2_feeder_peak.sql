-- Each feeder's peak hour on its ten highest days (train months), so one odd hour cannot decide.
with f as (select p.feeder_id, h.hour_at as peak_at, sum(h.kwh) as peak_kw
  from {{ ref('p2_hourly') }} h join {{ ref('p2_profile') }} p using (meter_id)
  join {{ ref('p2_split') }} s on s.month = date_trunc('month', h.hour_at) and s.split = 'train' group by 1, 2),
d as (select * from f qualify row_number() over (partition by feeder_id, peak_at::date order by peak_kw desc) = 1)
select * from d qualify row_number() over (partition by feeder_id order by peak_kw desc) <= 10
