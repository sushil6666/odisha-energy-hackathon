select 1 as bad from {{ ref('p2_split') }} having max(month) filter (split='train') >= min(month) filter (split='test')
