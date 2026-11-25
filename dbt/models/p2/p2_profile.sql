select *, feeder_id = '{{ var("holdout_feeder") }}' as is_holdout from {{ raw('p2_profile') }}
