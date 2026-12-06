import logging
from backend.database.session import SessionLocal
from backend.database.models import Job
from bioinformatics.similarity.blast_engine import BlastEngine

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("worker")

def execute_analysis(job, db):
    """
    Executes the actual biological analysis based on the job type.
    """
    # Simplified example
    pass

def worker_loop():
    logger.info("Worker loop is deprecated. Use run_job directly.")

def run_job(job_id: str):
    db = SessionLocal()
    try:
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            return

        logger.info(f"Processing job {job_id}")
        job.status = "running"
        db.commit()

        # Execute actual biological analysis
        execute_analysis(job, db)

        job.status = "completed"
        db.commit()
        logger.info(f"Job {job_id} completed")
    except Exception as e:
        logger.error(f"Job {job_id} failed: {e}")
        if 'job' in locals() and job:
            job.status = "failed"
            job.error_message = str(e)
            db.commit()
    finally:
        db.close()
