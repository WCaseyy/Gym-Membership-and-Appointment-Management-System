from django.core.management.base import CommandError
from django.db import connection


def require_evaluation_database():
    name = connection.settings_dict['NAME']
    if connection.vendor != 'postgresql' or not (
        name.startswith('gym_f_') or name.startswith('test_gym_f_')
    ):
        raise CommandError('Evaluation writes require native PostgreSQL and a gym_f_* database.')
    return name
