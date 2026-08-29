import os
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Set Celery eager mode for tests to run synchronously
os.environ['CELERY_TASK_ALWAYS_EAGER'] = 'True'
os.environ['CELERY_TASK_EAGER_PROPAGATES'] = 'True'

from worker.celery_app import celery_app
celery_app.conf.update(task_always_eager=True)
