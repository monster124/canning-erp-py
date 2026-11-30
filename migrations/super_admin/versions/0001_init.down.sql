-- super_admin 0001 down
DROP TABLE IF EXISTS super_admin_users;
DROP TABLE IF EXISTS tenant_audit_log;
DROP TABLE IF EXISTS tenant_databases;
DROP TABLE IF EXISTS tenants;
DROP TYPE IF EXISTS subscription_plan;
DROP TYPE IF EXISTS tenant_status;
