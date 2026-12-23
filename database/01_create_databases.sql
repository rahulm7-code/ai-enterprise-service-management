USE [master];
GO

-- Create the application development database.
IF DB_ID(N'ServiceFlowAI') IS NULL
BEGIN
    EXEC(N'CREATE DATABASE [ServiceFlowAI]');
    PRINT 'ServiceFlowAI created successfully.';
END
ELSE
    PRINT 'ServiceFlowAI already exists.';
GO

-- Create the isolated integration testing database.
IF DB_ID(N'ServiceFlowAI_Test') IS NULL
BEGIN
    EXEC(N'CREATE DATABASE [ServiceFlowAI_Test]');
    PRINT 'ServiceFlowAI_Test created successfully.';
END
ELSE
    PRINT 'ServiceFlowAI_Test already exists.';
GO

-- Verify database creation.
SELECT
    name,
    state_desc,
    compatibility_level
FROM sys.databases
WHERE name IN (N'ServiceFlowAI', N'ServiceFlowAI_Test')
ORDER BY name;
GO