import sqlite3
import csv
import os

db_path = r"C:\Users\Workstation\trello_full.db"
out_dir = r"C:\Users\Workstation\trello_csv_export"

os.makedirs(out_dir, exist_ok=True)
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Get a list of all tables
cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
tables = cursor.fetchall()

for table_name in tables:
    table_name = table_name[0]
    cursor.execute(f"SELECT * FROM {table_name}")
    rows = cursor.fetchall()
    
    # Get column names
    col_names = [description[0] for description in cursor.description]
    
    csv_path = os.path.join(out_dir, f"{table_name}.csv")
    with open(csv_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(col_names)
        writer.writerows(rows)
        
    print(f"Exported {table_name}.csv ({len(rows)} rows)")

conn.close()
print(f"All CSVs successfully exported to: {out_dir}")
