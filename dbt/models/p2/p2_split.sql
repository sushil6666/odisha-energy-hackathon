with m as (select date_trunc('month', max(hour_at)) as t from {{ ref('p2_hourly') }})
select distinct date_trunc('month', hour_at) as month,
       case when date_trunc('month', hour_at) >= t then 'test' else 'train' end as split
from {{ ref('p2_hourly') }}, m
