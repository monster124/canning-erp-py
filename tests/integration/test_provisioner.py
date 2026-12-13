import pytest

pytest.importorskip("testcontainers")
from testcontainers.postgres import PostgresContainer

from canning_erp.application.tenant.provision import (
    ProvisionInput,
    ProvisionUseCase,
)
from canning_erp.infrastructure.database.provisioner import TenantProvisioner
from canning_erp.infrastructure.security.aes_gcm import AesGcmEncryptor
from canning_erp.infrastructure.security.argon2 import Argon2Hasher

pytestmark = [pytest.mark.integration]


class _RegistryStub:
    """Persister stub: the registry insert is covered by DoD checks instead."""

    def __init__(self) -> None:
        self.saved: list[object] = []

    def create(self, record: object) -> object:
        self.saved.append(record)
        return record.db_name  # type: ignore[attr-defined]


@pytest.fixture(scope="module")
def postgres():
    try:
        with PostgresContainer(
            "postgres:16", username="canning", password="canning", dbname="canning_maintenance"
        ) as pg:
            yield pg
    except Exception as exc:
        pytest.skip(f"docker/testcontainers unavailable: {exc}")


def test_provision_full_cycle(postgres) -> None:
    provisioner = TenantProvisioner(
        host=postgres.get_container_host_ip(),
        port=int(postgres.get_exposed_port(5432)),
        maintenance_user="canning",
        maintenance_password="canning",
        migrations_root="migrations",
    )
    use_case = ProvisionUseCase(
        db_manager=provisioner,
        persister=_RegistryStub(),
        hasher=Argon2Hasher(),
        encryptor=AesGcmEncryptor("ab" * 32),
    )
    tenant = use_case.execute(
        ProvisionInput(
            name="ITest", slug="itest", admin_email="admin@itest", admin_pass="Secret!123"
        )
    )
    assert tenant.db_name == "tenant_itest"
    assert tenant.schema_version == 13

    conn = provisioner._connect("tenant_itest")
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM products")
            assert cur.fetchone()[0] == 0  # schema without data
            cur.execute("SELECT count(*) FROM users WHERE email = 'admin@itest'")
            assert cur.fetchone()[0] == 1
            cur.execute(
                """
                SELECT count(*) FROM user_roles ur
                JOIN roles r ON r.id = ur.role_id
                JOIN users u ON u.id = ur.user_id
                WHERE u.email = 'admin@itest' AND r.code = 'admin'
                """
            )
            assert cur.fetchone()[0] == 1
    finally:
        conn.close()
