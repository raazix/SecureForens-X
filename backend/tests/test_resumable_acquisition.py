import pytest
from app.models import AcquisitionJob

def test_acquisition_job_resumable_fields():
    job = AcquisitionJob(
        id="job1",
        transfer_id="transfer1",
        bytes_transferred=1024,
        chunk_size=8388608,
        chunks_completed=1,
        transfer_status="PAUSED",
        resumed_from_offset=0
    )
    
    assert job.transfer_id == "transfer1"
    assert job.bytes_transferred == 1024
    assert job.chunk_size == 8388608
    assert job.chunks_completed == 1
    assert job.transfer_status == "PAUSED"
    assert job.resumed_from_offset == 0
