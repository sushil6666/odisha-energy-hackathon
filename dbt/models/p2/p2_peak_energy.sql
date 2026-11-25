-- Average kWh per day in the 6 pm to midnight peak, per meter, train months, complete evenings only.
with e as (select h.meter_id, h.hour_at::date as d, sum(h.kwh) as kwh from {{ ref('p2_hourly') }} h
  join {{ ref('p2_split') }} s on s.month = date_trunc('month', h.hour_at) and s.split = 'train'
  where extract(hour from h.hour_at) >= 18 group by 1, 2 having count(*) = 6)
select meter_id, avg(kwh) as peak_kwh_day, count(*) as evenings from e group by 1
