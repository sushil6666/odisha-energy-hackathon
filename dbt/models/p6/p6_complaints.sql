-- Only what is known when the complaint arrives. No status, closure, remarks or reassignment.
select complaint_id, created_at, channel, complaint_text,
       circle, division, subdivision, section, urban_rural, consumer_category
from {{ raw('p6_complaints') }}
qualify row_number() over (partition by complaint_id order by created_at) = 1
