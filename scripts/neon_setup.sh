#!/bin/bash
# Helper script to safely run initial migrations and setup for Neon PostgreSQL
set -e

echo "=== Neon PostgreSQL Setup Script ==="

if [ -z "$NEON_DATABASE_URL" ]; then
    echo "Error: NEON_DATABASE_URL is not set."
    echo "Please set it using: export NEON_DATABASE_URL='postgres://user:password@hostname:5432/dbname?sslmode=require'"
    exit 1
fi

echo "Running Alembic migrations targeting Neon..."
cd ..
python scripts/manage.py migrate --target neon

echo "Seeding basic setup files..."
# python scripts/manage.py seed --target neon --file seeds/initial_roles.sql

echo "Neon setup completed successfully."
echo "SECURITY REMINDER: Ensure credentials are secure. Do not hardcode them in plain text files."
