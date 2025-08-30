## Celery configuration file

broker_url = 'amqp://guest:guest@localhost:5672//'
# backend_url = 'redis://localhost:6379/0'

task_serializer = 'json'
result_serializer = 'json'
accept_content = ['json']

timezone = 'Europe/Moscow'
enable_utc = True

# task_annotations = {'tasks.add': {'rate_limit': '10/s'}}