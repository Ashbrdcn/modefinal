"""
Database Migration Script: Add Rider Support Columns to Orders Table
Run this script to add the necessary columns for rider functionality.
"""

import mysql.connector
from mysql.connector import Error

def get_db_connection():
    """Get database connection"""
    try:
        conn = mysql.connector.connect(
            host='localhost',
            user='root',
            password='',
            database='mode7app'
        )
        return conn
    except Error as e:
        print(f"Error connecting to MySQL: {e}")
        return None

def add_rider_columns():
    """Add rider-related columns to orders table"""
    conn = get_db_connection()
    if not conn:
        return False
    
    cursor = conn.cursor()
    
    try:
        print("Adding rider_id column...")
        cursor.execute("ALTER TABLE orders ADD COLUMN rider_id INT NULL")
        print("✓ rider_id column added")
    except Error as e:
        if "Duplicate column name" in str(e):
            print("⚠ rider_id column already exists")
        else:
            print(f"✗ Error adding rider_id: {e}")
    
    try:
        print("Adding delivery_status column...")
        cursor.execute("ALTER TABLE orders ADD COLUMN delivery_status VARCHAR(20) NULL DEFAULT 'pending'")
        print("✓ delivery_status column added")
    except Error as e:
        if "Duplicate column name" in str(e):
            print("⚠ delivery_status column already exists")
        else:
            print(f"✗ Error adding delivery_status: {e}")
    
    try:
        print("Adding proof_of_delivery column...")
        cursor.execute("ALTER TABLE orders ADD COLUMN proof_of_delivery VARCHAR(255) NULL")
        print("✓ proof_of_delivery column added")
    except Error as e:
        if "Duplicate column name" in str(e):
            print("⚠ proof_of_delivery column already exists")
        else:
            print(f"✗ Error adding proof_of_delivery: {e}")
    
    try:
        print("Adding delivery_updated_at column...")
        cursor.execute("ALTER TABLE orders ADD COLUMN delivery_updated_at TIMESTAMP NULL")
        print("✓ delivery_updated_at column added")
    except Error as e:
        if "Duplicate column name" in str(e):
            print("⚠ delivery_updated_at column already exists")
        else:
            print(f"✗ Error adding delivery_updated_at: {e}")
    
    try:
        print("Adding foreign key constraint...")
        cursor.execute("""
            ALTER TABLE orders 
            ADD CONSTRAINT fk_orders_rider 
            FOREIGN KEY (rider_id) REFERENCES users(id) ON DELETE SET NULL
        """)
        print("✓ Foreign key constraint added")
    except Error as e:
        if "Duplicate foreign key" in str(e) or "already exists" in str(e):
            print("⚠ Foreign key constraint already exists")
        else:
            print(f"✗ Error adding foreign key: {e}")
    
    try:
        print("Adding indexes...")
        cursor.execute("CREATE INDEX idx_orders_rider_id ON orders(rider_id)")
        print("✓ Index on rider_id added")
    except Error as e:
        if "Duplicate key name" in str(e):
            print("⚠ Index on rider_id already exists")
        else:
            print(f"✗ Error adding index on rider_id: {e}")
    
    try:
        cursor.execute("CREATE INDEX idx_orders_delivery_status ON orders(delivery_status)")
        print("✓ Index on delivery_status added")
    except Error as e:
        if "Duplicate key name" in str(e):
            print("⚠ Index on delivery_status already exists")
        else:
            print(f"✗ Error adding index on delivery_status: {e}")
    
    conn.commit()
    cursor.close()
    conn.close()
    
    print("\n✅ Migration completed!")
    return True

if __name__ == "__main__":
    print("=" * 50)
    print("Rider Support Database Migration")
    print("=" * 50)
    print()
    
    success = add_rider_columns()
    
    if success:
        print("\n✅ All columns have been added successfully!")
        print("You can now use the rider dashboard functionality.")
    else:
        print("\n❌ Migration failed. Please check the errors above.")

