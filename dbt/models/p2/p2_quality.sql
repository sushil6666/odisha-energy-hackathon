select (select count(*) from {{ raw('p2_readings') }}) as raw_rows,
 (select count(*) - count(distinct (meter_id, read_at)) from {{ raw('p2_readings') }}) as duplicate_rows,
 (select count(*) from {{ raw('p2_readings') }} where kwh < 0 or kwh is null) as bad_rows,
 (select count(*) from {{ raw('p2_profile') }} where feeder_id is null or transformer_id is null) as unmapped_meters
