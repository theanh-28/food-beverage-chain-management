SELECT * FROM fn_inventory_save_recipe(%(product_id)s, %(lines)s::jsonb);
