SET XACT_ABORT ON;
SET LOCK_TIMEOUT 10000;
GO
IF COL_LENGTH('dbo.registration_form','cpf_normalizado') IS NULL
    ALTER TABLE dbo.registration_form ADD cpf_normalizado AS
        CONVERT(varchar(20),REPLACE(REPLACE(REPLACE(LTRIM(RTRIM(cpf)),'.',''),'-',''),' ','')) PERSISTED;
GO
IF COL_LENGTH('dbo.registration_form','rs_version') IS NULL
    ALTER TABLE dbo.registration_form ADD rs_version rowversion;
GO
IF COL_LENGTH('dbo.registration_form','formulario_pessoas_inspiram') IS NULL
    ALTER TABLE dbo.registration_form ADD formulario_pessoas_inspiram nvarchar(255) NULL;
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('dbo.registration_form') AND name='IX_registration_cpf_normalizado')
    CREATE INDEX IX_registration_cpf_normalizado ON dbo.registration_form(cpf_normalizado,id);
GO
IF OBJECT_ID('dbo.rs_form_operations','U') IS NULL
BEGIN
    CREATE TABLE dbo.rs_form_operations (
        id bigint IDENTITY(1,1) NOT NULL PRIMARY KEY,
        request_id varchar(36) NOT NULL UNIQUE,
        registration_id int NOT NULL,
        cpf varchar(20) NOT NULL,
        actor nvarchar(128) NOT NULL,
        action nvarchar(50) NOT NULL,
        payload_hash char(64) NOT NULL,
        before_json nvarchar(max) NULL,
        after_json nvarchar(max) NULL,
        response_json nvarchar(max) NOT NULL,
        created_at datetime NOT NULL
    );
    CREATE INDEX IX_rs_form_history ON dbo.rs_form_operations(registration_id,created_at);
END;
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('dbo.log_salvamentos') AND name='IX_log_cpf_data')
    CREATE INDEX IX_log_cpf_data ON dbo.log_salvamentos(cpf,data_hora DESC);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('dbo.registration_form_history') AND name='IX_history_cpf_version')
    CREATE INDEX IX_history_cpf_version ON dbo.registration_form_history(cpf,version DESC);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('dbo.registration_form') AND name='IX_registration_created_id')
    CREATE INDEX IX_registration_created_id ON dbo.registration_form(created_at DESC,id DESC);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('dbo.tickets') AND name='IX_tickets_id')
    CREATE UNIQUE INDEX IX_tickets_id ON dbo.tickets(id);
GO
IF COL_LENGTH('dbo.tickets','created_at_dt') IS NULL
    ALTER TABLE dbo.tickets ADD created_at_dt datetime NULL, called_at_dt datetime NULL, concluded_at_dt datetime NULL;
