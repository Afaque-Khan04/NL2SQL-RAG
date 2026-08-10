-- SQL Script to create AdvRAG_DB database in SQL Server 2022
-- Execute this script in SSMS or sqlcmd

IF NOT EXISTS (SELECT * FROM sys.databases WHERE name = 'AdvRAG_DB')
BEGIN
    CREATE DATABASE [AdvRAG_DB];
    PRINT 'Database AdvRAG_DB created successfully.';
END
ELSE
BEGIN
    PRINT 'Database AdvRAG_DB already exists.';
END
GO
