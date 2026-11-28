"""CLI administrativo local para contas do Portal do Personal Trainer."""
from __future__ import annotations

import argparse
import getpass

from backend.app.routers.personal_auth import (
    create_trainer_account,
    delete_trainer_account,
    list_trainer_accounts,
    reset_trainer_password,
    update_trainer_account,
)


def _prompt_password(prompt: str) -> str:
    password = getpass.getpass(prompt)
    if len(password) < 12 or password != getpass.getpass("Confirme a senha: "):
        raise SystemExit("Senha menor que 12 caracteres ou confirmação diferente; operação cancelada.")
    return password


def main() -> None:
    parser = argparse.ArgumentParser(description="Gerencia contas do Portal do Personal Trainer.")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="Lista contas cadastradas.")

    p_create = sub.add_parser("create", help="Cria uma conta de Personal Trainer.")
    p_create.add_argument("username")
    p_create.add_argument("--name", required=True)
    p_create.add_argument("--no-force-change", action="store_true")

    p_reset = sub.add_parser("reset-password", help="Redefine a senha de um Personal Trainer.")
    p_reset.add_argument("username")
    p_reset.add_argument("--no-force-change", action="store_true")

    p_enable = sub.add_parser("enable", help="Ativa uma conta.")
    p_enable.add_argument("username")

    p_disable = sub.add_parser("disable", help="Desativa uma conta e revoga sessões.")
    p_disable.add_argument("username")

    p_delete = sub.add_parser("delete", help="Remove uma conta e revoga sessões.")
    p_delete.add_argument("username")

    args = parser.parse_args()
    if args.command == "list":
        accounts = list_trainer_accounts()
        if not accounts:
            print("Nenhuma conta de personal cadastrada.")
            return
        for acc in accounts:
            acc_status = "ativo" if acc["is_active"] else "inativo"
            print(f"{acc['username']} ({acc['name']}) - {acc_status} - last_login={acc['last_login']}")
        return

    if args.command == "create":
        password = _prompt_password(f"Senha inicial para '{args.username}' (mínimo 12 caracteres): ")
        acc = create_trainer_account(
            args.username,
            args.name,
            password,
            must_change_password=not args.no_force_change,
        )
        print(f"Conta criada: {acc['username']} ({acc['name']})")
        return

    if args.command == "reset-password":
        password = _prompt_password(f"Nova senha para '{args.username}' (mínimo 12 caracteres): ")
        acc = reset_trainer_password(
            args.username,
            password,
            must_change_password=not args.no_force_change,
        )
        print(f"Senha redefinida para: {acc['username']}")
        return

    if args.command == "enable":
        acc = update_trainer_account(args.username, is_active=True)
        print(f"Conta ativada: {acc['username']}")
        return

    if args.command == "disable":
        acc = update_trainer_account(args.username, is_active=False)
        print(f"Conta desativada: {acc['username']}")
        return

    if args.command == "delete":
        if not delete_trainer_account(args.username):
            raise SystemExit(f"Conta '{args.username}' não encontrada.")
        print(f"Conta removida: {args.username}")


if __name__ == "__main__":
    main()
