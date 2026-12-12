"""Módulo de Backup Atômico e Restauração Consistente do Longevidade Hub.

Garante backups atômicos em repouso mesmo com o banco SQLite em operação
utilizando a SQLite Online Backup API (`sqlite3.Connection.backup()`).
Empacota em arquivo ZIP:
1. O banco de dados SQLite consistente (`longevity.sqlite3`);
2. As fotografias de avaliações físicas e anexos (`photos/`);
3. Manifesto estruturado (`manifest.json`) com metadados, contagens e hashes SHA-256 de integridade.

Fornece também funções de verificação e restauração segura com validação
obrigatória via `PRAGMA integrity_check`.
"""

from __future__ import annotations

from contextlib import ExitStack
from datetime import datetime, timezone
import hashlib
import json
import os
import re
from pathlib import Path, PurePosixPath, PureWindowsPath
import sqlite3
import tempfile
from typing import Any, Dict, List, Optional
import zipfile

from longevidade.version import __version__
from longevidade.sync_lock import file_sync_lock


class BackupError(Exception):
    """Exceção base para erros durante backup ou restauração."""


class BackupIntegrityError(BackupError):
    """Lançada quando a verificação de hash SHA-256 ou PRAGMA integrity_check falha."""


def _safe_relative_path(value: object) -> str:
    if not isinstance(value, str) or not value or '\\' in value or ':' in value:
        raise BackupIntegrityError('Caminho inválido no manifesto de backup.')
    posix = PurePosixPath(value)
    windows = PureWindowsPath(value)
    if posix.is_absolute() or windows.is_absolute() or windows.drive or any(
        not part or part.endswith(('.', ' ')) for part in value.split('/')
    ):
        raise BackupIntegrityError('Caminho inseguro no manifesto de backup.')
    return value


def _validate_manifest_paths(manifest: dict, names: list[str]) -> None:
    if names.count('manifest.json') != 1:
        raise BackupIntegrityError('Manifesto duplicado ou ausente no backup.')
    database = _safe_relative_path(manifest.get('database', {}).get('arcname'))
    if not database.startswith('database/') or names.count(database) != 1:
        raise BackupIntegrityError('Arquivo de banco inválido ou duplicado no backup.')
    seen: set[str] = set()
    for photo in manifest.get('photos', []):
        arc = _safe_relative_path(photo.get('arcname'))
        relative = _safe_relative_path(photo.get('relative_path'))
        if arc != f'photos/{relative}' or names.count(arc) != 1 or relative.casefold() in seen:
            raise BackupIntegrityError('Foto inválida ou duplicada no backup.')
        seen.add(relative.casefold())
    if not all(isinstance(manifest["database"].get(key), int) for key in ("user_version", "tables_count")):
        raise BackupIntegrityError("Metadados do banco inválidos no manifesto.")


def retention_candidates(directory: Path | str, keep: int) -> list[Path]:
    """Lista backups antigos; não remove nenhum arquivo."""
    if keep < 1:
        raise ValueError('A retenção deve preservar pelo menos um backup.')
    root = Path(directory)
    if not root.is_dir():
        return []
    backups = sorted(
        (p for p in root.iterdir() if p.is_file() and not p.is_symlink()
         and re.fullmatch(r'longevity_backup_\d{8}_\d{6}(?:_\d{6})?\.zip', p.name)),
        key=lambda p: p.name, reverse=True,
    )
    return backups[keep:]


def _calculate_sha256(file_path: Path) -> str:
    """Calcula o hash SHA-256 de um arquivo."""
    hasher = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


def _copy_and_hash(source, target=None) -> str:
    digest = hashlib.sha256()
    while chunk := source.read(1024 * 1024):
        digest.update(chunk)
        if target is not None:
            target.write(chunk)
    return digest.hexdigest()


def _verify_photo_links(database: Path, photos: list[dict]) -> None:
    """Match the assessment service's <assessment_id>/<stored_filename> layout."""
    expected = {photo["relative_path"]: photo["sha256"] for photo in photos}
    conn = sqlite3.connect(database)
    try:
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='physical_assessment_photos'").fetchone():
            return
        for assessment_id, stored_filename, sha256, parent in conn.execute("""
            SELECT photo.assessment_id, photo.stored_filename, photo.sha256, assessment.id
            FROM physical_assessment_photos AS photo
            LEFT JOIN physical_assessments AS assessment ON photo.assessment_id = assessment.id
        """):
            relative = _safe_relative_path(f"{assessment_id}/{stored_filename}")
            if parent is None or expected.get(relative) != sha256:
                raise BackupIntegrityError("Foto ausente ou divergente do vínculo registrado no banco.")
    finally:
        conn.close()


def _run_sqlite_integrity_check(db_path: Path) -> str:
    """Executa PRAGMA integrity_check em um banco SQLite."""
    conn = sqlite3.connect(db_path, timeout=30.0)
    try:
        cursor = conn.execute("PRAGMA integrity_check;")
        row = cursor.fetchone()
        return str(row[0]) if row else "unknown"
    finally:
        conn.close()


def create_backup(
    db_path: Path | str,
    output_zip: Path | str,
    photos_dir: Optional[Path | str] = None,
    notes: Optional[str] = None,
) -> Path:
    """Cria um backup atômico e consistente empacotado em arquivo ZIP.

    Args:
        db_path: Caminho para o banco de dados longevity.sqlite3 de origem.
        output_zip: Caminho de destino para o arquivo .zip gerado.
        photos_dir: Diretório opcional contendo fotos de avaliações corporais.
        notes: Notas textuais opcionais a serem incluídas no manifesto.

    Returns:
        Path do arquivo ZIP criado.
    """
    src_db = Path(db_path)
    if not src_db.exists():
        raise FileNotFoundError(f"Banco de dados de origem não encontrado em '{src_db}'")

    dest_zip_path = Path(output_zip)
    dest_zip_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix=".longevidade_backup_", dir=dest_zip_path.parent) as tmp_dir:
        tmp_path = Path(tmp_dir)
        temp_db = tmp_path / "longevity.sqlite3"

        # 1. Backup atômico online do SQLite
        src_conn = sqlite3.connect(src_db, timeout=30.0)
        dest_conn = sqlite3.connect(temp_db, timeout=30.0)
        try:
            src_conn.backup(dest_conn)
        finally:
            dest_conn.close()
            src_conn.close()

        # 2. Valida integridade do snapshot temporário
        integrity = _run_sqlite_integrity_check(temp_db)
        if integrity.lower() != "ok":
            raise BackupIntegrityError(f"Falha no integrity_check do snapshot do banco: {integrity}")

        db_sha256 = _calculate_sha256(temp_db)
        db_size = temp_db.stat().st_size

        # Obtém versão do schema e contagem de tabelas
        conn = sqlite3.connect(temp_db)
        try:
            ver_row = conn.execute("PRAGMA user_version;").fetchone()
            user_version = ver_row[0] if ver_row else 0
            tables_count = conn.execute(
                "SELECT count(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';"
            ).fetchone()[0]
        finally:
            conn.close()

        # 3. Mapeia arquivos de fotos se existirem
        files_manifest: List[Dict[str, Any]] = []
        effective_photos_dir: Optional[Path] = None
        if photos_dir is not None:
            effective_photos_dir = Path(photos_dir)
        else:
            # Procura pastas comuns no diretório pai do banco
            candidate1 = src_db.parent / "physical_assessments"
            candidate2 = src_db.parent / "photos"
            if candidate1.exists() and candidate1.is_dir():
                effective_photos_dir = candidate1
            elif candidate2.exists() and candidate2.is_dir():
                effective_photos_dir = candidate2

        temp_zip = tmp_path / "backup.zip"
        with zipfile.ZipFile(temp_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            # Adiciona o banco de dados
            zf.write(temp_db, arcname="database/longevity.sqlite3")

            # Adiciona as fotos
            if effective_photos_dir and effective_photos_dir.exists():
                for root, _, files in os.walk(effective_photos_dir):
                    for file in files:
                        file_path = Path(root) / file
                        rel_path = file_path.relative_to(effective_photos_dir).as_posix()
                        if file_path.is_symlink():
                            continue
                        arc_name = f"photos/{rel_path}"
                        with file_path.open("rb") as source, zf.open(arc_name, mode="w", force_zip64=True) as target:
                            sha = _copy_and_hash(source, target)
                        files_manifest.append({
                            "arcname": arc_name,
                            "relative_path": rel_path,
                            "sha256": sha,
                            "size_bytes": zf.getinfo(arc_name).file_size,
                        })

            # Monta o manifesto
            manifest = {
                "format_version": "1.0",
                "application_version": __version__,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "notes": notes,
                "database": {
                    "arcname": "database/longevity.sqlite3",
                    "original_name": src_db.name,
                    "sha256": db_sha256,
                    "size_bytes": db_size,
                    "user_version": user_version,
                    "tables_count": tables_count,
                    "integrity_check": integrity,
                },
                "photos_count": len(files_manifest),
                "photos": files_manifest,
            }

            zf.writestr("manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False))
            _validate_manifest_paths(manifest, zf.namelist())

        _verify_photo_links(temp_db, files_manifest)
        with temp_zip.open("r+b") as archive:
            os.fsync(archive.fileno())
        temp_zip.replace(dest_zip_path)

    return dest_zip_path


def _stage_archive(path: Path, db: Path, photos: Path | None = None) -> dict:
    if not path.is_file():
        raise FileNotFoundError(f"Arquivo de backup não encontrado em '{path}'")
    try:
        with zipfile.ZipFile(path) as archive:
            manifest = json.loads(archive.read("manifest.json"))
            _validate_manifest_paths(manifest, archive.namelist())
            database = manifest["database"]
            with archive.open(database["arcname"]) as source, db.open("xb") as target:
                digest = _copy_and_hash(source, target)
            if digest != database["sha256"]:
                raise BackupIntegrityError("Incompatibilidade de hash SHA-256 no banco.")
            if _run_sqlite_integrity_check(db).lower() != "ok":
                raise BackupIntegrityError("Integridade do SQLite comprometida.")
            for item in manifest.get("photos", []):
                with archive.open(item["arcname"]) as source:
                    if photos is None:
                        digest = _copy_and_hash(source)
                    else:
                        target_path = photos / item["relative_path"]
                        target_path.parent.mkdir(parents=True, exist_ok=True)
                        with target_path.open("xb") as target:
                            digest = _copy_and_hash(source, target)
                if digest != item["sha256"]:
                    raise BackupIntegrityError("Hash inválido em uma foto do backup.")
            _verify_photo_links(db, manifest.get("photos", []))
            return manifest
    except (zipfile.BadZipFile, sqlite3.DatabaseError, KeyError, TypeError, AttributeError, ValueError) as exc:
        raise BackupIntegrityError("Pacote de backup ou manifesto inválido.") from exc


def verify_backup(zip_path: Path | str) -> Dict[str, Any]:
    """Verify the hashes, the SQLite snapshot and the database/photo links."""
    with tempfile.TemporaryDirectory(prefix="longevidade_verify_") as temp:
        manifest = _stage_archive(Path(zip_path), Path(temp) / "longevity.sqlite3")
    return {
        "status": "valid",
        "manifest": manifest,
        "verified_at": datetime.now(timezone.utc).isoformat(),
    }


def create_verified_backup(db_path: Path, notes: str) -> Path:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    archive = db_path.parent / "backups" / f"longevity_backup_{timestamp}.zip"
    create_backup(db_path, archive, notes=notes)
    verify_backup(archive)
    return archive


def _restore_result(db: Path, manifest: dict) -> dict:
    return {
        "status": "success",
        "restored_at": datetime.now(timezone.utc).isoformat(),
        "database_restored": str(db),
        "user_version": manifest["database"]["user_version"],
        "tables_count": manifest["database"]["tables_count"],
        "photos_restored": len(manifest.get("photos", [])),
        "manifest": manifest,
    }


def restore_package(zip_path: Path | str, destination: Path | str) -> dict:
    """Stage the complete restore next to a new destination and publish it once."""
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with file_sync_lock(destination.parent / ".longevidade_restore.lock"):
        if os.path.lexists(destination):
            raise BackupError("A restauração exige um diretório de destino ainda inexistente.")
        with tempfile.TemporaryDirectory(prefix=".longevidade_restore_", dir=destination.parent) as temp:
            staged = Path(temp) / "package"
            staged.mkdir()
            manifest = _stage_archive(Path(zip_path), staged / "longevity.sqlite3", staged / "physical_assessments")
            staged.rename(destination)
    return _restore_result(destination / "longevity.sqlite3", manifest)


def _publish_file(staged: Path, destination: Path) -> None:
    # rename on Windows and a hard link on POSIX both refuse an existing file.
    if os.name == "nt":
        staged.rename(destination)
    else:
        os.link(staged, destination)


def restore_backup(
    zip_path: Path | str,
    target_db_path: Path | str,
    target_photos_dir: Optional[Path | str] = None,
    verify_first: bool = True,
) -> Dict[str, Any]:
    """Restore to explicit paths, publishing the database after all photographs."""
    dest_db = Path(target_db_path)
    photos_dest = Path(target_photos_dir) if target_photos_dir is not None else dest_db.parent / "physical_assessments"
    dest_db.parent.mkdir(parents=True, exist_ok=True)
    # Keep the argument for callers of the original API. Publication always
    # verifies the bytes being restored, including when verify_first was False.
    with file_sync_lock(dest_db.parent / ".longevidade_restore.lock"), ExitStack() as stack:
        if os.path.lexists(dest_db):
            raise BackupError("A restauração exige um caminho de banco ainda inexistente.")
        staged_db_dir = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix=".longevidade_restore_", dir=dest_db.parent)))
        photos_dest.parent.mkdir(parents=True, exist_ok=True)
        staged_photos = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix=".longevidade_restore_", dir=photos_dest.parent)))
        staged_db = staged_db_dir / "longevity.sqlite3"
        manifest = _stage_archive(Path(zip_path), staged_db, staged_photos)
        destinations = []
        for item in manifest.get("photos", []):
            relative = item["relative_path"]
            destination = photos_dest / relative
            if not destination.resolve().is_relative_to(photos_dest.resolve()) or os.path.lexists(destination):
                raise BackupError("A restauração exige destino isolado para todas as fotos.")
            destinations.append((staged_photos / relative, destination))

        published: list[Path] = []
        sidecars: list[tuple[Path, Path]] = []
        try:
            for staged, destination in destinations:
                destination.parent.mkdir(parents=True, exist_ok=True)
                _publish_file(staged, destination)
                published.append(destination)
            for suffix in ("-wal", "-shm", "-journal"):
                sidecar = dest_db.with_name(dest_db.name + suffix)
                if sidecar.is_file():
                    held = staged_db_dir / ("orphan" + suffix)
                    sidecar.rename(held)
                    sidecars.append((held, sidecar))
            _publish_file(staged_db, dest_db)
        except BaseException:
            for held, sidecar in reversed(sidecars):
                _publish_file(held, sidecar)
            for destination in reversed(published):
                destination.unlink()
            raise

    return _restore_result(dest_db, manifest)


if __name__ == "__main__":
    import argparse
    import sys

    parser = argparse.ArgumentParser(description="Utilitário de Backup e Restauração do Longevidade Hub")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # Subcomando create
    create_p = subparsers.add_parser("create", help="Cria um novo backup atômico")
    create_p.add_argument("--db", default="data/longevity.sqlite3", help="Caminho do banco SQLite (padrão: data/longevity.sqlite3)")
    create_p.add_argument("--output", help="Caminho do arquivo ZIP de saída (padrão: data/backups/longevity_backup_YYYYMMDD_HHMMSS.zip)")
    create_p.add_argument("--photos", help="Diretório de fotos")
    create_p.add_argument("--notes", help="Notas descritivas opcionais")

    # Subcomando verify
    verify_p = subparsers.add_parser("verify", help="Verifica a integridade de um arquivo de backup")
    verify_p.add_argument("zip_path", help="Caminho do arquivo ZIP")

    # Subcomando restore
    restore_p = subparsers.add_parser("restore", help="Restaura um backup verificado")
    restore_p.add_argument("zip_path", help="Caminho do arquivo ZIP")
    restore_destination = restore_p.add_mutually_exclusive_group()
    restore_destination.add_argument("--into", help="Diretório novo para publicar banco e fotos em uma única operação")
    restore_destination.add_argument("--db", help="Caminho de destino do banco SQLite")
    restore_p.add_argument("--photos", help="Diretório de destino para fotos")

    retention_p = subparsers.add_parser("retention", help="Lista backups antigos para retenção; não remove por padrão")
    retention_p.add_argument("--dir", default="data/backups", help="Diretório dos backups")
    retention_p.add_argument("--keep", type=int, required=True, help="Número mínimo de backups a preservar")
    retention_p.add_argument("--apply", action="store_true", help="Remove os arquivos listados")

    args = parser.parse_args()

    if args.command == "create":
        db_path = Path(args.db)
        if not db_path.exists():
            print(f"[ERRO] Banco de dados não encontrado em {db_path}", file=sys.stderr)
            sys.exit(1)
        if args.output:
            out_zip = Path(args.output)
        else:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            out_zip = Path("data/backups") / f"longevity_backup_{ts}.zip"

        print(f"Iniciando backup online consistente de '{db_path}'...")
        res_zip = create_backup(db_path, out_zip, photos_dir=args.photos, notes=args.notes)
        print(f"Backup concluído com sucesso: {res_zip}")
        print(f"Tamanho: {res_zip.stat().st_size:,} bytes")

    elif args.command == "verify":
        res = verify_backup(args.zip_path)
        print(f"Verificação concluída com sucesso: {res['status']}")
        print(json.dumps(res["manifest"], indent=2, ensure_ascii=False))

    elif args.command == "restore":
        if args.into and args.photos:
            restore_p.error("--photos é compatível apenas com o modo de caminhos explícitos")
        res = (
            restore_package(args.zip_path, args.into)
            if args.into else restore_backup(args.zip_path, args.db or "data/longevity.sqlite3", target_photos_dir=args.photos)
        )
        print("Restauração concluída com sucesso:")
        print(json.dumps(res, indent=2, ensure_ascii=False))

    elif args.command == "retention":
        candidates = retention_candidates(args.dir, args.keep)
        for candidate in candidates:
            print(candidate)
            if args.apply:
                candidate.unlink()
        print(f"{len(candidates)} backup(s) {'removido(s)' if args.apply else 'elegível(eis); simulação sem exclusão' }.")

