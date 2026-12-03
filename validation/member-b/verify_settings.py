from config.settings import *
DATABASES['default'].update(NAME='postgres', USER='postgres', PASSWORD='', PORT='55439')
DATABASES['default']['TEST'] = {'NAME': 'postgres'}
DEBUG = True
