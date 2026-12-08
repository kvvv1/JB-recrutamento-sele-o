-- Execute only with the application stopped, when reverting to the legacy code.
-- Keeps all candidate fields, ticket dates, audit operations and recovery files.
SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('dbo.registration_form') AND name='IX_registration_cpf_normalizado')
    DROP INDEX IX_registration_cpf_normalizado ON dbo.registration_form;
IF COL_LENGTH('dbo.registration_form','cpf_normalizado') IS NOT NULL
    ALTER TABLE dbo.registration_form DROP COLUMN cpf_normalizado;
IF COL_LENGTH('dbo.registration_form','rs_version') IS NOT NULL
    ALTER TABLE dbo.registration_form DROP COLUMN rs_version;
COMMIT;
