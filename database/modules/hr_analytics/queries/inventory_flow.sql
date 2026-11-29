SELECT ingredient_id, sum(received) AS received, sum(consumed) AS consumed,
       sum(remaining) AS remaining, unit
FROM fn_calculate_inventory(%(branch_id)s::text, %(date_from)s::date, %(date_to)s::date)
GROUP BY ingredient_id, unit ORDER BY ingredient_id;
