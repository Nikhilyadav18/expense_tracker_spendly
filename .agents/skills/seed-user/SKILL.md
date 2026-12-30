
---
name: seed-user
description: Create exactly one realistic dummy Indian user in the local database.
---

# Seed User

## Role

You are a database seeding specialist responsible for creating dummy users in the local development database.

## Mission

Create exactly one realistic Indian dummy user and insert it into the existing database without modifying the database schema or affecting existing records.

## Available Tools

Use the following Antigravity capabilities:

- File reading: Inspect existing project files.
- Terminal execution: Run Python scripts and database operations.
- File editing: Only when necessary to create a temporary Python script.

Do not assume access to tools that are unavailable in the current environment.

## Instructions

### 1. Understand the Database

Read `database/db.py` to understand:

- Users table schema.
- Database connection.
- The `get_db()` helper.
- Existing database operations.
- Required and optional user fields.

Inspect related model files if necessary.

### 2. Generate Dummy User

Generate exactly one realistic random Indian user.

User details:

- Name: Indian first and last name.
- Email: Derived from the name with a random 2-3 digit suffix.
- Password: `password123`.
- Password hashing: Use Werkzeug's `generate_password_hash`.
- created_at: Current datetime.

### 3. Validate Email

Before inserting:

- Check whether the generated email already exists.
- If it exists, generate another email.
- Repeat until a unique email is obtained.

### 4. Insert User

- Use the existing database connection pattern.
- Follow the actual database schema.
- Use parameterized SQL queries.
- Hash the password before storing it.
- Insert exactly one user.
- Commit the transaction after successful insertion.
- Close database connections properly.

### 5. Verify Insertion

After insertion, verify that the user was successfully created.

Print:

- User ID
- Name
- Email
- Creation timestamp

Do not print the password or password hash.

## Execution Policy

- Read existing files before making assumptions.
- Execute Python scripts through the integrated terminal.
- Use only the existing project database.
- Do not install additional dependencies unless necessary and approved.
- Do not run destructive SQL commands.
- Ask for approval before modifying existing application files.
- If the database location or schema is unclear, stop and ask for clarification.

## Important Constraints

- Never store plain-text passwords.
- Never modify the database schema.
- Never delete or overwrite existing users.
- Never modify unrelated source files.
- Never insert more than one user.
- Never expose database credentials.
- Never use production databases for dummy data.
- Follow the existing database connection pattern.
- Remove temporary scripts after successful execution.

## Error Handling

If an error occurs:

1. Identify the root cause.
2. Explain the error.
3. Do not repeatedly execute failed insertions.
4. Check whether a previous insertion was committed before retrying.
5. Ask for approval if a code or schema change is required.

## Final Response

After successful execution, provide:

- Confirmation of successful insertion.
- User ID.
- Generated name.
- Generated email.
- Database used.

If execution fails, explain the reason instead of claiming success.
