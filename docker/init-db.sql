SELECT 'CREATE DATABASE study_assistant_test'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'study_assistant_test')\gexec
