from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path
import sqlite3
import zipfile

import pytest

from longevidade.backup import (
    BackupIntegrityError,
    BackupError,
    create_backup,
    restore_backup,
    restore_package,
    verify_backup,
    retention_candidates,
)
from longevidade.db.schema import initialize_db


def test_backup_and_restore_cycle(tmp_path: Path):
    # 1. Cria banco de dados de teste e popula alguns dados
    orig_dir = tmp_path / "original"
    orig_dir.mkdir()
    db_file = orig_dir / "longevity.sqlite3"
    initialize_db(db_file)

    conn = sqlite3.connect(db_file)
    with conn:
        conn.execute("UPDATE user_profile SET name = 'Paciente Backup Teste' WHERE id = 1;")
        conn.execute(
            "INSERT INTO lab_results (collected_at, metric_key, metric_name, value, unit, record_origin) "
            "VALUES ('2026-05-01', 'fasting_glucose', 'Glicemia', 88.0, 'mg/dL', 'patient_lab');"
        )
    conn.close()

    # Cria diretório de fotos sintéticas
    photos_dir = orig_dir / "physical_assessments" / "ass_123"
    photos_dir.mkdir(parents=True)
    photo_file = photos_dir / "front_relaxed.jpg"
    photo_file.write_bytes(b"\xFF\xD8\xFF\xE0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xFF\xDB\x00C\x00dummyphoto")

    # 2. Executa create_backup
    backup_zip = tmp_path / "backups" / "longevidade_backup.zip"
    created_path = create_backup(
        db_path=db_file,
        output_zip=backup_zip,
        photos_dir=orig_dir / "physical_assessments",
        notes="Teste de backup consistente",
    )
    assert created_path.exists()
    assert created_path == backup_zip

    # 3. Executa verify_backup
    verify_res = verify_backup(backup_zip)
    assert verify_res["status"] == "valid"
    manifest = verify_res["manifest"]
    assert manifest["notes"] == "Teste de backup consistente"
    assert manifest["database"]["integrity_check"] == "ok"
    assert manifest["photos_count"] == 1

    # 4. Restaura em um novo local
    restore_dir = tmp_path / "restored"
    target_db = restore_dir / "restored.sqlite3"
    target_photos = restore_dir / "restored_photos"

    restore_res = restore_backup(
        zip_path=backup_zip,
        target_db_path=target_db,
        target_photos_dir=target_photos,
    )
    assert restore_res["status"] == "success"
    assert target_db.exists()

    # Valida que os dados restaurados conferem exatamente
    restored_conn = sqlite3.connect(target_db)
    user_row = restored_conn.execute("SELECT name FROM user_profile WHERE id = 1;").fetchone()
    assert user_row[0] == "Paciente Backup Teste"
    lab_row = restored_conn.execute("SELECT metric_key, value FROM lab_results WHERE metric_key = 'fasting_glucose';").fetchone()
    assert lab_row[0] == "fasting_glucose"
    assert lab_row[1] == 88.0
    restored_conn.close()

    # Valida restauração das fotos
    restored_photo = target_photos / "ass_123" / "front_relaxed.jpg"
    assert restored_photo.exists()
    assert restored_photo.read_bytes() == photo_file.read_bytes()


def test_verify_detects_corrupted_hash(tmp_path: Path):
    db_file = tmp_path / "source.sqlite3"
    initialize_db(db_file)

    backup_zip = tmp_path / "tampered.zip"
    create_backup(db_path=db_file, output_zip=backup_zip)

    # Adultera o manifesto dentro do ZIP trocando o hash esperado
    tampered_zip = tmp_path / "tampered_bad_hash.zip"
    with zipfile.ZipFile(backup_zip, "r") as zin:
        with zipfile.ZipFile(tampered_zip, "w") as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == "manifest.json":
                    manifest = json.loads(data.decode("utf-8"))
                    manifest["database"]["sha256"] = "0" * 64
                    data = json.dumps(manifest).encode("utf-8")
                zout.writestr(item, data)

    with pytest.raises(BackupIntegrityError, match="Incompatibilidade de hash SHA-256"):
        verify_backup(tampered_zip)


def test_restore_cleans_stale_wal_and_shm(tmp_path: Path):
    # Cria banco de origem e gera backup
    orig_dir = tmp_path / "orig"
    orig_dir.mkdir()
    source_db = orig_dir / "longevity.sqlite3"
    initialize_db(source_db)

    conn = sqlite3.connect(source_db)
    with conn:
        conn.execute("UPDATE user_profile SET name = 'Paciente Sem WAL Corrompido' WHERE id = 1;")
    conn.close()

    backup_zip = tmp_path / "backup_clean.zip"
    create_backup(db_path=source_db, output_zip=backup_zip)

    # Cria destino com arquivos residuais/órfãos de WAL e SHM
    dest_dir = tmp_path / "dest"
    dest_dir.mkdir()
    dest_db = dest_dir / "target.sqlite3"
    dest_wal = dest_dir / "target.sqlite3-wal"
    dest_shm = dest_dir / "target.sqlite3-shm"
    dest_wal.write_text("corrupted old wal from crashed process")
    dest_shm.write_text("corrupted old shm from crashed process")

    # Restaura sobre o destino com lixo residual de WAL
    res = restore_backup(zip_path=backup_zip, target_db_path=dest_db)
    assert res["status"] == "success"

    # Confere que os resíduos foram removidos na restauração
    assert not dest_wal.exists()
    assert not dest_shm.exists()

    # Confere que o banco restaurado abre e responde normalmente sem disk I/O error
    restored_conn = sqlite3.connect(dest_db)
    row = restored_conn.execute("SELECT name FROM user_profile WHERE id = 1;").fetchone()
    assert row[0] == "Paciente Sem WAL Corrompido"
    restored_conn.close()


def test_restore_rejects_existing_database_without_changing_it(tmp_path: Path):
    source = tmp_path / 'source.sqlite3'
    initialize_db(source)
    archive = tmp_path / 'backup.zip'
    create_backup(source, archive)
    target = tmp_path / 'existing.sqlite3'
    target.write_bytes(b'original')
    with pytest.raises(BackupError, match='inexistente'):
        restore_backup(archive, target)
    assert target.read_bytes() == b'original'


def test_restore_rejects_photo_path_traversal_before_writing(tmp_path: Path):
    source = tmp_path / 'source.sqlite3'
    initialize_db(source)
    photos = tmp_path / 'photos'
    photos.mkdir()
    (photos / 'test.jpg').write_bytes(b'synthetic')
    archive = tmp_path / 'backup.zip'
    create_backup(source, archive, photos_dir=photos)
    malicious = tmp_path / 'malicious.zip'
    with zipfile.ZipFile(archive) as original, zipfile.ZipFile(malicious, 'w') as modified:
        for entry in original.infolist():
            data = original.read(entry.filename)
            if entry.filename == 'manifest.json':
                manifest = json.loads(data)
                manifest['photos'][0]['relative_path'] = '../outside.jpg'
                data = json.dumps(manifest).encode()
            modified.writestr(entry, data)
    target = tmp_path / 'isolated' / 'restored.sqlite3'
    with pytest.raises(BackupIntegrityError, match='Caminho inseguro'):
        restore_backup(malicious, target)
    assert not target.exists()
    assert not (tmp_path / 'outside.jpg').exists()


def test_retention_lists_only_standard_backups_without_deleting(tmp_path: Path):
    names = ['longevity_backup_20260101_010101.zip', 'longevity_backup_20260201_010101.zip', 'longevity_backup_20260301_010101.zip']
    for name in names:
        (tmp_path / name).write_bytes(b'backup')
    (tmp_path / 'custom.zip').write_bytes(b'other')
    assert [p.name for p in retention_candidates(tmp_path, 2)] == names[:1]
    assert all((tmp_path / name).exists() for name in names)
    with pytest.raises(ValueError):
        retention_candidates(tmp_path, 0)


def test_restore_package_with_photo_link_retries_cleanly_after_interruption(tmp_path: Path, monkeypatch):
    from longevidade import backup

    source = tmp_path / "original" / "longevity.sqlite3"
    initialize_db(source)
    photo = source.parent / "physical_assessments" / "assessment" / "test.jpg"
    photo.parent.mkdir(parents=True)
    contents = b"synthetic photograph"
    photo.write_bytes(contents)
    conn = sqlite3.connect(source)
    with conn:
        conn.execute("INSERT INTO physical_assessments (id, assessment_date) VALUES ('assessment', '2026-01-01')")
        conn.execute(
            """INSERT INTO physical_assessment_photos
               (id, assessment_id, angle, stored_filename, relative_path, mime_type, file_size, sha256)
               VALUES ('photo', 'assessment', 'front', 'test.jpg',
                       'data/physical_assessments/assessment/test.jpg', 'image/jpeg', ?, ?)""",
            (len(contents), sha256(contents).hexdigest()),
        )
    conn.close()
    archive = tmp_path / "copies" / "backup.zip"
    create_backup(source, archive)
    first_hash = sha256(archive.read_bytes()).hexdigest()
    photo.write_bytes(b"changed after registration")
    with pytest.raises(BackupIntegrityError, match="vínculo"):
        create_backup(source, archive)
    assert sha256(archive.read_bytes()).hexdigest() == first_hash

    destination = tmp_path / "recovery" / "isolated"
    copy = backup._copy_and_hash

    def interrupt_photo(source, target=None):
        if source.name.startswith("photos/"):
            raise InterruptedError("interrupção ao preparar fotos")
        return copy(source, target)

    with monkeypatch.context() as interrupted:
        interrupted.setattr(backup, "_copy_and_hash", interrupt_photo)
        with pytest.raises(InterruptedError):
            restore_package(archive, destination)
    assert not destination.exists()
    assert not list(destination.parent.glob(".longevidade_restore_*"))

    result = restore_package(archive, destination)
    restored = destination / "longevity.sqlite3"
    assert sha256(restored.read_bytes()).hexdigest() == result["manifest"]["database"]["sha256"]
    assert (destination / "physical_assessments/assessment/test.jpg").read_bytes() == contents
    assert backup._run_sqlite_integrity_check(restored) == "ok"
    with pytest.raises(BackupError, match="inexistente"):
        restore_package(archive, destination)

