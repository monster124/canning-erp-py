-- ============================================================
-- Super Admin DB: начальная схема
-- ============================================================

-- Перечисление статусов тенанта
CREATE TYPE tenant_status AS ENUM (
    'provisioning',   -- Создаётся (БД мигрируется)
    'active',         -- Работает
    'suspended',      -- Приостановлен (доступ закрыт)
    'terminated'      -- Расторгнут (БД заархивирована)
);

-- Перечисление планов подписки
CREATE TYPE subscription_plan AS ENUM (
    'trial',
    'starter',
    'business',
    'enterprise'
);

-- ============================================================
-- Таблица: tenants
-- ============================================================
CREATE TABLE tenants (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code            VARCHAR(50)  NOT NULL UNIQUE,      -- Внутренний код (напр. "cannery-alpha")
    legal_name      VARCHAR(255) NOT NULL,
    display_name    VARCHAR(255) NOT NULL,
    subdomain       VARCHAR(100) NOT NULL UNIQUE,      -- напр. "alpha" → alpha.app.com
    status          tenant_status     NOT NULL DEFAULT 'provisioning',
    plan            subscription_plan NOT NULL DEFAULT 'trial',

    -- Контакты
    contact_email   VARCHAR(255) NOT NULL,
    contact_phone   VARCHAR(50),

    -- Локализация по умолчанию
    default_locale  VARCHAR(10)  NOT NULL DEFAULT 'ru', -- ru | en | bg
    timezone        VARCHAR(50)  NOT NULL DEFAULT 'Europe/Moscow',

    -- Аудит
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT now(),
    created_by      VARCHAR(255),
    updated_by      VARCHAR(255),

    -- Мягкое удаление
    deleted_at      TIMESTAMPTZ
);

-- ============================================================
-- Таблица: tenant_databases
-- Хранит параметры подключения к БД каждого тенанта
-- ============================================================
CREATE TABLE tenant_databases (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,

    -- Параметры подключения
    db_name         VARCHAR(100) NOT NULL UNIQUE,      -- напр. "erp_tenant_alpha"
    db_host         VARCHAR(255) NOT NULL DEFAULT 'localhost',
    db_port         INTEGER      NOT NULL DEFAULT 5432,
    db_user         VARCHAR(100) NOT NULL,
    db_password_enc TEXT         NOT NULL,             -- Зашифрованный пароль (AES-GCM на app-уровне)

    -- Версия схемы
    schema_version  INTEGER      NOT NULL DEFAULT 0,
    last_migrated_at TIMESTAMPTZ,

    -- Аудит
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT now(),

    CONSTRAINT uk_tenant_db UNIQUE (tenant_id)          -- Одна БД на тенант (1:1)
);

CREATE INDEX idx_tenant_databases_db_name ON tenant_databases(db_name);

-- ============================================================
-- Таблица: tenant_audit_log
-- Журнал действий администратора Super Admin
-- ============================================================
CREATE TABLE tenant_audit_log (
    id              BIGSERIAL PRIMARY KEY,
    tenant_id       UUID REFERENCES tenants(id) ON DELETE SET NULL,
    action          VARCHAR(50)  NOT NULL,              -- provisioned, suspended, reactivated, terminated
    performed_by    VARCHAR(255) NOT NULL,
    details         JSONB,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX idx_tenant_audit_tenant_id ON tenant_audit_log(tenant_id);
CREATE INDEX idx_tenant_audit_created   ON tenant_audit_log(created_at);

-- ============================================================
-- Таблица: super_admin_users
-- Пользователи Super Admin панели (отдельно от пользователей тенантов)
-- ============================================================
CREATE TABLE super_admin_users (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email           VARCHAR(255) NOT NULL UNIQUE,
    password_hash   TEXT         NOT NULL,              -- argon2id
    full_name       VARCHAR(255) NOT NULL,
    role            VARCHAR(20)  NOT NULL DEFAULT 'admin', -- admin | superadmin
    is_active       BOOLEAN      NOT NULL DEFAULT true,
    last_login_at   TIMESTAMPTZ,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- ============================================================
-- БД Тенанта: Начальная схема — мастер-данные и справочники
-- Формат: golang-migrate
