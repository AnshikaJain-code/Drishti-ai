# Backend authentication and initial administrator setup

Configure `JWT_SECRET_KEY` in the backend environment before enabling login.
Generate it locally with:

```sh
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

Keep the value in the deployment secret manager or an untracked local `.env`;
do not commit it. The API accepts `HS256`, `HS384`, or `HS512` as configured by
`JWT_ALGORITHM`; configure at least 32, 48, or 64 random bytes respectively.
`ACCESS_TOKEN_EXPIRE_MINUTES` controls access-token expiry. Changing the signing
key invalidates existing access tokens.

Public registration (`POST /api/v1/users/`) creates WORKER accounts only.
There is no public ADMIN registration or role-change endpoint. To provision the
first administrator:

1. Apply the authentication migration.
2. Register the intended administrator through the normal worker registration
   flow so the password is stored as an Argon2 hash.
3. Use a trusted database administrator session and a parameterized statement
   to promote that exact account. For example, in `psql`:

   ```sql
   \set admin_email 'admin@example.com'
   BEGIN;
   UPDATE users
   SET role = 'ADMIN'
   WHERE email = :'admin_email' AND role = 'WORKER';
   -- Verify exactly one row was updated before committing.
   COMMIT;
   ```

4. Verify the account through the protected administrator endpoint. Do not
   create or store a plaintext password in SQL, logs, shell history, or source
   control.

Existing accounts are migrated with a nullable `password_hash` and cannot log
in while it is `NULL`. Provision their credentials through a trusted,
out-of-band workflow: collect the new password securely, hash it with
`app.core.security.hash_password`, and store only that hash using a
parameterized database operation. No password-provisioning or password-reset
endpoint is exposed by this milestone.

Subsequent administrator accounts should be provisioned by an existing
administrator through the same controlled operational process. Access tokens
contain only the account subject; authorization reads the current active status
and role from the database, so role changes take effect on the next request.

There is no expert-to-task assignment or tenant-scoping mechanism yet. This is
an intentionally broad MVP access model, not least-privilege expert access:
any active EXPERT account can access all tasks and associated evidence in the
submitted, under-review, and completed workflow states. Workers remain
restricted to tasks assigned to their own account. Add expert/task scoping
before relying on this model for deployments that require reviewer isolation.
