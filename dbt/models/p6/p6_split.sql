-- Time split with a one-day embargo, so repeats of one fault cannot sit on both sides.
with e as (select date_trunc('month', max(created_at)) + interval 1 month as fin from {{ ref('p6_complaints') }}),
b as (select fin - interval ({{ var('p6_test_months') }}) month as t,
             fin - interval ({{ var('p6_test_months') + var('p6_valid_months') }}) month as v from e)
select complaint_id, created_at,
  case when created_at < v then 'train'
       when created_at < v + interval 1 day then 'embargo'
       when created_at < t then 'valid'
       when created_at < t + interval 1 day then 'embargo'
       else 'test' end as split
from {{ ref('p6_complaints') }}, b
