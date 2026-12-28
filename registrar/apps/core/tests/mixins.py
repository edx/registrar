"""
Mixins that provide common tests and utilities
"""
import os

import requests
from guardian.shortcuts import assign_perm
from user_tasks.models import UserTaskStatus

from ..jobs import get_job_status
from ..permissions import ORGANIZATION_READ_ENROLLMENTS
from .factories import OrganizationFactory, ProgramFactory, UserFactory


class BaseTaskTestMixin:
    """ Mixin for common task testing utility functions, and program_not_found """
    job_id = "6fee9384-f7f7-496f-a607-ee9f59201ee0"
    mock_base = None
    mock_function = None

    @classmethod
    def setUpTestData(cls):  # pylint: disable=missing-function-docstring
        super().setUpTestData()
        cls.user = UserFactory()
        org = OrganizationFactory(name='STEM Institute')
        cls.program = ProgramFactory(managing_organization=org)

    def spawn_task(self, program_key=None, **kwargs):
        """
        Overridden in children.
        """

    def full_mock_path(self):
        return self.mock_base + self.mock_function

    def assert_succeeded(self, expected_contents, expected_text, job_id=None):
        """
        Assert that the task identified by `job_id` succeeded
        and that its contents are equal to `expected_contents`.

        If `job_id` is None, use `self.job_id`.
        """
        status = get_job_status(self.user, job_id or self.job_id)
        self.assertEqual(status.state, UserTaskStatus.SUCCEEDED)
        self.assertEqual(status.text, expected_text)
        result_response = requests.get(status.result)
        self.assertIn(result_response.text, expected_contents)

    def assert_failed(self, sub_message, job_id=None):
        """
        Assert that the task identified by `job_id` failed
        and that it contains `sub_message` in its failure reason.

        If `job_id` is None, use `self.job_id`.
        """
        task_status = UserTaskStatus.objects.get(task_id=(job_id or self.job_id))
        self.assertEqual(task_status.state, UserTaskStatus.FAILED)
        error_artifact = task_status.artifacts.filter(name='Error').first()
        self.assertIn(sub_message, error_artifact.text)

    def test_program_not_found(self):
        task = self.spawn_task(program_key="program-nonexistant")  # pylint: disable=assignment-from-no-return
        task.wait()
        self.assert_failed("Bad program key")


class EnrollmentReadTaskTestMixin(BaseTaskTestMixin):
    """ Mixin for testing tasks whose user must be able to read enrollments """

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        assign_perm(ORGANIZATION_READ_ENROLLMENTS, cls.user, cls.program.managing_organization)

    def assert_permission_denied_without_read_access(self, mock_lms_function):
        """
        Assert that the task fails, without calling `mock_lms_function`,
        when run for a user who cannot read the program's enrollments.
        """
        self.user = UserFactory()
        self.spawn_task().wait()
        self.assert_failed("User does not have permission to read enrollments")
        mock_lms_function.assert_not_called()


class S3MockEnvVarsMixin:
    """
    Used to mock s3 env variables to prevent moto from mutating real infrastructure
    """
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # required to prevent moto from mutating real infrastructure
        os.environ['AWS_ACCESS_KEY_ID'] = 'testing'
        os.environ['AWS_SECRET_ACCESS_KEY'] = 'testing'
        os.environ['AWS_SECURITY_TOKEN'] = 'testing'
        os.environ['AWS_SESSION_TOKEN'] = 'testing'
