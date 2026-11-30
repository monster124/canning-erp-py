-- Откат в обратном порядке (соблюдение FK-зависимостей)

DROP TRIGGER IF EXISTS trg_audit_customers  ON customers;
DROP TRIGGER IF EXISTS trg_audit_suppliers  ON suppliers;
DROP TRIGGER IF EXISTS trg_audit_products   ON products;

DROP TRIGGER IF EXISTS trg_customers_updated       ON customers;
DROP TRIGGER IF EXISTS trg_supplier_products_updated ON supplier_products;
DROP TRIGGER IF EXISTS trg_suppliers_updated       ON suppliers;
DROP TRIGGER IF EXISTS trg_products_updated        ON products;
DROP TRIGGER IF EXISTS trg_prod_cat_updated        ON product_categories;
DROP TRIGGER IF EXISTS trg_uom_units_updated       ON uom_units;
DROP TRIGGER IF EXISTS trg_uom_cat_updated         ON uom_categories;
DROP TRIGGER IF EXISTS trg_storage_loc_updated     ON storage_locations;
DROP TRIGGER IF EXISTS trg_warehouses_updated      ON warehouses;

