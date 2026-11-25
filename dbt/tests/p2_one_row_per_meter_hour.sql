select count(*) as bad from {{ ref('p2_hourly') }} having count(*) <> count(distinct (meter_id, hour_at))
