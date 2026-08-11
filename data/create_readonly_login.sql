-- SQL Script to create a DB-level read-only login and user for NL2SQL path safety
-- Defense-in-depth: Prevents LLM generated SQL from performing INSERT/UPDATE/DELETE/DROP operations.

USE [AdvRAG_DB];
GO

-- 1. Create SQL Server Login at instance level if not exists
-- Note: CHECK_POLICY = OFF is used for POC convenience to avoid password expiration errors.
-- For production deployments, set CHECK_POLICY = ON and enforce password complexity.
IF NOT EXISTS (SELECT * FROM sys.server_principals WHERE name = 'rag_readonly')
BEGIN
    CREATE LOGIN [rag_readonly] WITH PASSWORD = 'ReadOnlyPassword123!', CHECK_POLICY = OFF;
    PRINT 'Server login rag_readonly created.';
END
GO

-- 2. Create User in AdvRAG_DB mapped to the login
IF NOT EXISTS (SELECT * FROM sys.database_principals WHERE name = 'rag_readonly')
BEGIN
    CREATE USER [rag_readonly] FOR LOGIN [rag_readonly];
    PRINT 'Database user rag_readonly created in AdvRAG_DB.';
END
GO

-- 3. Grant db_datareader role (SELECT permissions only)
ALTER ROLE [db_datareader] ADD MEMBER [rag_readonly];
PRINT 'Granted db_datareader permissions to rag_readonly.';
GO
