from __future__ import annotations

import argparse
import getpass
import os
import sys

from canning_erp.application.tenant.provision import ProvisionInput, ProvisionUseCase
from canning_erp.infrastructure.database.provisioner import TenantProvisioner
from canning_erp.infrastructure.database.super_admin_repo import SuperAdminTenantRepo
from canning_erp.infrastructure.security.aes_gcm import AesGcmEncryptor
from canning_erp.infrastructure.security.argon2 import Argon2Hasher


def _host() -> str:
    return os.environ.get("DB_HOST", "localhost")


def _port() -> int:
    return int(os.environ.get("DB_PORT", "5432"))


def _provisioner() -> TenantProvisioner:
    return TenantProvisioner(
        host=_host(),
        port=_port(),
        maintenance_user=os.environ.get("MAINTENANCE_USER", "canning"),
        maintenance_password=os.environ.get("MAINTENANCE_PASSWORD", ""),
    )


def _registry() -> SuperAdminTenantRepo:
    return SuperAdminTenantRepo(
        host=_host(),
        port=_port(),
        user=os.environ.get("MAINTENANCE_USER", "canning"),
        password=os.environ.get("MAINTENANCE_PASSWORD", ""),
        dbname=os.environ.get("SUPER_ADMIN_DBNAME", "canning_maintenance"),
    )


def cmd_provision(args: argparse.Namespace) -> int:
    admin_pass = args.admin_pass or getpass.getpass("Admin password: ")
    encryption_key = os.environ.get("ENCRYPTION_KEY")
    if not encryption_key:
        print("ENCRYPTION_KEY env var is required for provision", file=sys.stderr)
        return 2

    use_case = ProvisionUseCase(
        db_manager=_provisioner(),
        persister=_registry(),
        hasher=Argon2Hasher(),
        encryptor=AesGcmEncryptor(encryption_key),
    )
    try:
        tenant = use_case.execute(
            ProvisionInput(
                name=args.name,
                slug=args.slug,
                admin_email=args.admin_email,
                admin_pass=admin_pass,
                locale=args.locale,
            )
        )
    except (ValueError, RuntimeError) as exc:
        print(f"provision failed: {exc}", file=sys.stderr)
        return 1
    print(
        f"provisioned: {tenant.slug} -> {tenant.db_name} "
        f"(schema v{tenant.schema_version}, id {tenant.id})"
    )
    return 0


def cmd_migrate_all(args: argparse.Namespace) -> int:
    provisioner = _provisioner()
    db_names = _registry().list_active_db_names()
    if not db_names:
        print("no active tenants")
        return 0
    failed: list[str] = []
    for db_name in db_names:
        try:
            version = provisioner.run_migrations(db_name)
            print(f"OK  {db_name} -> v{version}")
        except RuntimeError as exc:
            failed.append(db_name)
            print(f"ERR {db_name}: {exc}", file=sys.stderr)
    if failed:
        print(f"failed: {', '.join(failed)}", file=sys.stderr)
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="canning-erp")
    sub = parser.add_subparsers(dest="command", required=True)

    p_prov = sub.add_parser("provision", help="create tenant DB + migrations + admin user")
    p_prov.add_argument("--slug", required=True, help="[a-z][a-z0-9_]{4,62}")
    p_prov.add_argument("--name", default="", help="legal/display name (defaults to slug)")
    p_prov.add_argument("--admin-email", required=True)
    p_prov.add_argument("--admin-pass", default="", help="prompted if omitted")
    p_prov.add_argument("--locale", default="ru")

    sub.add_parser("migrate-all", help="run tenant migrations for every active tenant")

    args = parser.parse_args(argv)
    if args.command == "provision":
        return cmd_provision(args)
    return cmd_migrate_all(args)


if __name__ == "__main__":
    raise SystemExit(main())
