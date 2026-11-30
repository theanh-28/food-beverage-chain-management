SELECT * FROM fn_inventory_create_receipt(%(receipt)s::jsonb, %(lines)s::jsonb);
