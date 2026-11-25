-- One row per meter and hour. Gaps stay gaps; nothing is filled in.
with d as (select meter_id, read_at, any_value(kwh) as kwh from {{ raw('p2_readings') }}
           where kwh >= 0 group by 1, 2)
select meter_id, date_trunc('hour', read_at) as hour_at, sum(kwh) as kwh, count(*) as n_reads
from d group by 1, 2 having count(*) = 2   -- TODO: 4 for 15-minute data
