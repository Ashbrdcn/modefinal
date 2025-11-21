-- ========================================
-- Simple Database Migration: Add Rider Support
-- ========================================
-- If the above script doesn't work, use this simpler version
-- Run each ALTER TABLE statement separately if needed

USE mode7app;

-- Add rider_id column
ALTER TABLE orders ADD COLUMN rider_id INT NULL;

-- Add delivery_status column  
ALTER TABLE orders ADD COLUMN delivery_status VARCHAR(20) NULL DEFAULT 'pending';

-- Add proof_of_delivery column
ALTER TABLE orders ADD COLUMN proof_of_delivery VARCHAR(255) NULL;

-- Add delivery_updated_at column
ALTER TABLE orders ADD COLUMN delivery_updated_at TIMESTAMP NULL;

-- Add foreign key (may fail if constraint already exists)
ALTER TABLE orders 
ADD FOREIGN KEY (rider_id) REFERENCES users(id) ON DELETE SET NULL;

-- Add indexes
CREATE INDEX idx_orders_rider_id ON orders(rider_id);
CREATE INDEX idx_orders_delivery_status ON orders(delivery_status);

