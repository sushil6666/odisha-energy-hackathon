-- What we learn to predict, and the recorded routing times. Never joined into inputs.
with r as (select * from {{ raw('p6_routing') }}),
o as (select complaint_id, arg_min(office, seq) as first_office, arg_max(office, seq) as final_office,
             max(assigned_at) as final_assigned_at from r group by 1),
w as (select r.complaint_id, min(r.assigned_at) as right_office_at from r join o on o.complaint_id = r.complaint_id and r.office = o.final_office group by 1)
select c.complaint_id, c.category as label_category, c.sub_category as label_sub_category,
       o.first_office, o.final_office, o.final_assigned_at, w.right_office_at
from {{ raw('p6_complaints') }} c join o using (complaint_id) join w using (complaint_id)
qualify row_number() over (partition by c.complaint_id order by c.created_at) = 1
