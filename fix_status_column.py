"""
Fix the status column in orders table to allow 'ready_for_pickup'
This script checks if status is an ENUM and converts it to VARCHAR if needed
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

def fix_status_column():
    """Check and fix the status column if it's an ENUM"""
    conn = get_db_connection()
    if not conn:
        return False
    
    cursor = conn.cursor(dictionary=True)
    
    try:
        # Check current column definition
        print("Checking status column definition...")
        cursor.execute("SHOW COLUMNS FROM orders LIKE 'status'")
        column_info = cursor.fetchone()
        
        if column_info:
            column_type = column_info['Type']
            print(f"Current status column type: {column_type}")
            
            # Check if it's an ENUM
            if 'enum' in column_type.lower():
                print("\n⚠️  Status column is an ENUM! This may prevent 'ready_for_pickup' from being saved.")
                print("Converting to VARCHAR(50)...")
                
                cursor.execute("""
                    ALTER TABLE orders 
                    MODIFY COLUMN status VARCHAR(50) NOT NULL DEFAULT 'pending'
                """)
                conn.commit()
                print("✅ Status column converted to VARCHAR(50)")
            else:
                print("✅ Status column is already VARCHAR - no changes needed")
        else:
            print("❌ Could not find status column")
            
        # Verify by checking current statuses
        print("\nChecking current status values in database...")
        cursor.execute("SELECT DISTINCT status, COUNT(*) as count FROM orders GROUP BY status")
        statuses = cursor.fetchall()
        
        print("\nCurrent status values:")
        for row in statuses:
            print(f"  '{row['status']}': {row['count']} orders")
            
        # Try to insert/update with ready_for_pickup to test
        print("\nTesting if 'ready_for_pickup' can be used...")
        cursor.execute("SELECT id FROM orders LIMIT 1")
        test_order = cursor.fetchone()
        
        if test_order:
            test_id = test_order['id']
            # Get current status
            cursor.execute("SELECT status FROM orders WHERE id = %s", (test_id,))
            current = cursor.fetchone()
            old_status = current['status'] if current else None
            
            # Try to update
            try:
                cursor.execute("UPDATE orders SET status = 'ready_for_pickup' WHERE id = %s", (test_id,))
                conn.commit()
                print("✅ Successfully updated test order to 'ready_for_pickup'")
                
                # Restore original status
                if old_status:
                    cursor.execute("UPDATE orders SET status = %s WHERE id = %s", (old_status, test_id))
                    conn.commit()
                    print(f"✅ Restored original status: '{old_status}'")
            except Error as e:
                print(f"❌ Failed to set 'ready_for_pickup': {e}")
                conn.rollback()
        
    except Error as e:
        print(f"Error: {e}")
        return False
    finally:
        cursor.close()
        conn.close()
    
    return True

if __name__ == "__main__":
    print("=" * 60)
    print("Fix Status Column for Ready for Pickup")
    print("=" * 60)
    print()
    
    success = fix_status_column()
    
    if success:
        print("\n✅ Check complete!")
    else:
        print("\n❌ Check failed. Please review the errors above.")

