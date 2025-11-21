-- Check the status column definition in orders table
-- Run this to see if there's an ENUM constraint preventing ready_for_pickup

USE mode7app;

-- Check column definition
SHOW COLUMNS FROM orders LIKE 'status';

-- Check current status values
SELECT DISTINCT status, COUNT(*) as count 
FROM orders 
GROUP BY status 
ORDER BY count DESC;

-- If status is an ENUM, you may need to alter it:
-- ALTER TABLE orders MODIFY COLUMN status VARCHAR(50) NOT NULL DEFAULT 'pending';

