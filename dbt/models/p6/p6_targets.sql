-- What we learn to predict. Never joined into inputs.
with r as (select * from {{ raw('p6_routing') }}),
o as (select complaint_id, arg_min(office, seq) as first_office, arg_max(office, seq) as final_office,
             max(assigned_at) as final_assigned_at from r group by 1)
select c.complaint_id, c.category as label_category, c.sub_category as label_sub_category,
       o.first_office, o.final_office, o.final_assigned_at
from {{ raw('p6_complaints') }} c join o using (complaint_id)
qualify row_number() over (partition by c.complaint_id order by c.created_at) = 1
