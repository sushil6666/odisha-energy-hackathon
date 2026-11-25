select column_name from information_schema.columns
where table_name = 'p6_complaints' and column_name in ('status','closed_at','resolution_remarks','reopened',
 'category','sub_category','office','first_office','final_office','assigned_at','satisfaction','cause_code','action_taken','penalty')
