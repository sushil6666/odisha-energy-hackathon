-- Average kWh per day in the 6 pm to midnight peak, per meter, train months, complete evenings only.
-- pick_kwh_day (earlier half) chooses whom to contact; peak_kwh_day (later half) counts the money, so nobody is counted for being lucky.
with e as (select h.meter_id, h.hour_at::date as d, sum(h.kwh) as kwh from {{ ref('p2_hourly') }} h
  join {{ ref('p2_split') }} s on s.month = date_trunc('month', h.hour_at) and s.split = 'train'
  where extract(hour from h.hour_at) >= 18 group by 1, 2 having count(*) = 6),
m as (select min(d) + ((max(d) - min(d)) // 2)::int as mid from e)
select meter_id, avg(kwh) filter (where d <= mid) as pick_kwh_day, avg(kwh) filter (where d > mid) as peak_kwh_day, count(*) as evenings from e, m group by 1
