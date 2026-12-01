

-- ============================================================
-- Аутентификация/авторизация: users, roles, permissions
-- (в Go-проекте создавалась вне миграций; перенесено для
--  самодостаточности tenant-цепочки — 0004 ссылается на users)
-- ============================================================
CREATE TABLE users (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email               VARCHAR(255) NOT NULL UNIQUE,
    password_hash       TEXT         NOT NULL,
    full_name           VARCHAR(255) NOT NULL,
    phone               VARCHAR(50),
    locale              VARCHAR(10)  NOT NULL DEFAULT 'ru',
    status              VARCHAR(20)  NOT NULL DEFAULT 'pending',
    failed_login_count  INTEGER      NOT NULL DEFAULT 0,
    locked_until        TIMESTAMPTZ,
    last_login_at       TIMESTAMPTZ,
    must_change_password BOOLEAN     NOT NULL DEFAULT false,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by          VARCHAR(255) NOT NULL,
    updated_by          VARCHAR(255) NOT NULL
);
CREATE INDEX idx_users_email ON users(email);

CREATE TABLE roles (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code        VARCHAR(50)  NOT NULL UNIQUE,
    name        VARCHAR(255) NOT NULL,
    description TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE permissions (
    id    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code  VARCHAR(100) NOT NULL UNIQUE,
    name  VARCHAR(255) NOT NULL
);

CREATE TABLE role_permissions (
    role_id       UUID NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
    permission_id UUID NOT NULL REFERENCES permissions(id) ON DELETE CASCADE,
    PRIMARY KEY (role_id, permission_id)
);

CREATE TABLE user_roles (
    user_id    UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role_id    UUID NOT NULL REFERENCES roles(id) ON DELETE RESTRICT,
    granted_by VARCHAR(255) NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL DEFAULT now(),
    valid_to   TIMESTAMPTZ,
    PRIMARY KEY (user_id, role_id)
);

CREATE TABLE refresh_tokens (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash  TEXT        NOT NULL UNIQUE,
    device_info VARCHAR(255),
    ip_address  INET,
    expires_at  TIMESTAMPTZ NOT NULL,
    revoked_at  TIMESTAMPTZ,
    replaced_by UUID,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT chk_refresh_expiry CHECK (expires_at > created_at)
);
CREATE INDEX idx_refresh_hash ON refresh_tokens(token_hash) WHERE revoked_at IS NULL;

-- Справочник ролей (нужен провижинеру: первый admin) — это справочные
-- данные, не demo-данные; без них provision не сможет выдать роль.
INSERT INTO roles (code, name, description) VALUES
    ('admin',        'Администратор',  'Полный доступ'),
    ('technologist', 'Технолог',       'Производство, BOM, QC'),
    ('storekeeper',  'Кладовщик',      'Складские операции'),
    ('purchaser',    'Закупщик',       'Закупки, MRP'),
    ('qc',           'Контролёр ОТК',  'Контроль качества'),
    ('planner',      'Планировщик',    'Планирование производства');

-- ============================================================
