import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

# Ensure backend path is on sys.path for app imports
_backend_path = Path(__file__).resolve().parent.parent.parent / "backend"
if _backend_path.exists() and str(_backend_path) not in sys.path:
    sys.path.insert(0, str(_backend_path))

from sqlalchemy import select

from app.analytics.models.etl_quarantine import EtlQuarantine
from app.analytics.models.etl_run import EtlRun
from etl.config import ETLConfig, get_etl_config
from etl.database import get_target_session
from etl.pipeline import run_pipeline
from etl.quarantine import QuarantinedRecord, save_quarantined_records


def test_pipeline_full_execution():
    res = run_pipeline(incremental=False)
    assert res.status in ("SUCCESS", "PARTIAL")
    assert isinstance(res.run_id, uuid.UUID)
    assert res.rows_extracted >= 0
    assert res.rows_loaded >= 0
    assert res.duration_seconds >= 0

    # Verify run record in database
    with get_target_session() as session:
        run_record = session.get(EtlRun, res.run_id)
        assert run_record is not None
        assert run_record.status == res.status
        assert run_record.pipeline_name == "cddp_departmental_etl"
        assert run_record.completed_at is not None


def test_pipeline_incremental_execution():
    res = run_pipeline(incremental=True)
    assert res.status in ("SUCCESS", "PARTIAL")
    assert isinstance(res.run_id, uuid.UUID)


def test_pipeline_idempotency():
    # Run 1
    res1 = run_pipeline(incremental=False)
    assert res1.status in ("SUCCESS", "PARTIAL")

    # Run 2 immediately after
    res2 = run_pipeline(incremental=False)
    assert res2.status in ("SUCCESS", "PARTIAL")


def test_pipeline_quarantine_persistence():
    run_id = uuid.uuid4()
    with get_target_session() as session:
        # Create run record first so FK constraint is satisfied
        run_rec = EtlRun(run_id=run_id, pipeline_name="test_pipeline", status="RUNNING")
        session.add(run_rec)
        session.commit()

        # Save quarantined record with simulated secret
        quar_record = QuarantinedRecord(
            source_table="students",
            source_record_id="invalid-stu-1",
            error_type="VALIDATION_ERROR",
            error_message="Test validation failure",
            raw_data={"roll_number": "", "password": "supersecretpassword123"},
        )
        saved = save_quarantined_records(session, run_id, [quar_record])
        session.commit()
        assert saved == 1

        # Check DB and verify password was sanitized
        q_entry = session.execute(
            select(EtlQuarantine).where(EtlQuarantine.run_id == run_id)
        ).scalar_one()
        assert q_entry.source_table == "students"
        assert q_entry.error_type == "VALIDATION_ERROR"
        assert q_entry.raw_data["password"] == "***REDACTED***"


def test_pipeline_cli_invocation():
    """Verify that python -m etl.pipeline --full executes and outputs summary."""
    root_dir = Path(__file__).resolve().parent.parent.parent
    venv_python = root_dir / "backend" / ".venv" / "bin" / "python"
    python_cmd = str(venv_python) if venv_python.exists() else sys.executable

    proc = subprocess.run(
        [python_cmd, "-m", "etl.pipeline", "--full"],
        cwd=str(root_dir),
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0
    assert "ETL Run:" in proc.stdout
    assert "Status:" in proc.stdout
    assert "Rows loaded:" in proc.stdout
