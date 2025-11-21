-- ========================================
-- Database Migration: Add Rider Support to Orders Table
-- ========================================
-- Run this SQL script in your MySQL database to add rider functionality

USE mode7app;

-- Add rider_id column to orders table
ALTER TABLE orders 
ADD COLUMN IF NOT EXISTS rider_id INT NULL;

-- Add delivery_status column
ALTER TABLE orders 
ADD COLUMN IF NOT EXISTS delivery_status VARCHAR(20) NULL DEFAULT 'pending';

-- Add proof_of_delivery column
ALTER TABLE orders 
ADD COLUMN IF NOT EXISTS proof_of_delivery VARCHAR(255) NULL;

-- Add delivery_updated_at column
ALTER TABLE orders 
ADD COLUMN IF NOT EXISTS delivery_updated_at TIMESTAMP NULL;

-- Add foreign key constraint for rider_id
-- Note: Remove IF NOT EXISTS if your MySQL version doesn't support it
ALTER TABLE orders 
ADD CONSTRAINT fk_orders_rider 
FOREIGN KEY (rider_id) REFERENCES users(id) ON DELETE SET NULL;

-- Add indexes for better query performance
CREATE INDEX IF NOT EXISTS idx_orders_rider_id ON orders(rider_id);
CREATE INDEX IF NOT EXISTS idx_orders_delivery_status ON orders(delivery_status);

-- Verify the changes
DESCRIBE orders;

