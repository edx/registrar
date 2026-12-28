"""
This module contains common celery task definitions
as well as shared utility functions to be used in tasks.
"""
from celery import shared_task
from celery.utils.log import get_task_logger
from django.contrib.auth import get_user_model
from user_tasks.models import UserTaskArtifact
from user_tasks.tasks import UserTask

from .auth_checks import get_api_permissions_by_program
from .jobs import post_job_failure
from .models import Program
from .permissions import API_READ_ENROLLMENTS


log = get_task_logger(__name__)


@shared_task(bind=True)
def debug_task(self, *args, **kwargs):
    """
    A task for debugging.  Will dump the context of the task request
    to the log as a DEBUG message.
    """
    log.debug('Request: %(request)r', {'request': self.request})


# pylint: disable=unused-argument
@shared_task(base=UserTask, bind=True)
def debug_user_task(self, user_id, text):
    """
    A user task for debugging.  Creates user artifact containing given text.
    """
    UserTaskArtifact.objects.create(status=self.status, text=text)


def get_program(job_id, program_key):
    """
    Load a Program by key. Fails job and returns None if key invalid.
    """
    try:
        return Program.objects.get(key=program_key)
    except Program.DoesNotExist:
        post_job_failure(job_id, f"Bad program key: {program_key}")
        return None


def get_program_for_enrollment_read(job_id, user_id, program_key):
    """
    Load a Program by key, for a job that reads its enrollment or grade data.

    Fails job and returns None if key invalid, or if the user who owns the job
    may not read the program's enrollments. The API checks this before starting
    a job; it is checked again here so that jobs do not rely on their caller.
    """
    program = get_program(job_id, program_key)
    if not program:
        return None
    user = get_user_model().objects.get(id=user_id)
    if API_READ_ENROLLMENTS not in get_api_permissions_by_program(user, program):
        post_job_failure(
            job_id,
            f"User does not have permission to read enrollments of program: {program_key}"
        )
        return None
    return program
