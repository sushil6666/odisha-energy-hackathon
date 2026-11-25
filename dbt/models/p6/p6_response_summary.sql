select s.split, count(*) as complaints,
       median(date_diff('minute', c.created_at, t.final_assigned_at)) as median_minutes_to_final_office,
       avg((t.first_office = t.final_office)::int) as first_office_correct
from {{ ref('p6_complaints') }} c join {{ ref('p6_targets') }} t using (complaint_id)
join {{ ref('p6_split') }} s using (complaint_id) group by 1
