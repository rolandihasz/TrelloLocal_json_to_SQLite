import json
import sqlite3
import argparse
import sys
from pathlib import Path

def create_schema(cursor):
    # 1. MEMBERS
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS members (
            id TEXT PRIMARY KEY,
            username TEXT,
            full_name TEXT,
            initials TEXT,
            avatar_url TEXT
        )
    ''')

    # 2. BOARDS
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS boards (
            id TEXT PRIMARY KEY,
            node_id TEXT,
            name TEXT NOT NULL,
            description TEXT,
            closed BOOLEAN DEFAULT 0,
            url TEXT,
            short_url TEXT,
            date_last_activity TEXT,
            date_last_view TEXT,
            id_member_creator TEXT,
            FOREIGN KEY (id_member_creator) REFERENCES members(id)
        )
    ''')
    
    # 3. LISTS
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS lists (
            id TEXT PRIMARY KEY,
            board_id TEXT NOT NULL,
            name TEXT NOT NULL,
            closed BOOLEAN DEFAULT 0,
            position REAL,
            FOREIGN KEY (board_id) REFERENCES boards(id) ON DELETE CASCADE
        )
    ''')
    
    # 4. LABELS
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS labels (
            id TEXT PRIMARY KEY,
            board_id TEXT NOT NULL,
            name TEXT,
            color TEXT,
            FOREIGN KEY (board_id) REFERENCES boards(id) ON DELETE CASCADE
        )
    ''')

    # 5. CARDS
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS cards (
            id TEXT PRIMARY KEY,
            board_id TEXT NOT NULL,
            list_id TEXT NOT NULL,
            name TEXT NOT NULL,
            description TEXT,
            closed BOOLEAN DEFAULT 0,
            due_date TEXT,
            due_complete BOOLEAN DEFAULT 0,
            position REAL,
            short_url TEXT,
            FOREIGN KEY (board_id) REFERENCES boards(id) ON DELETE CASCADE,
            FOREIGN KEY (list_id) REFERENCES lists(id) ON DELETE CASCADE
        )
    ''')
    
    # 6. CARD_LABELS
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS card_labels (
            card_id TEXT NOT NULL,
            label_id TEXT NOT NULL,
            PRIMARY KEY (card_id, label_id),
            FOREIGN KEY (card_id) REFERENCES cards(id) ON DELETE CASCADE,
            FOREIGN KEY (label_id) REFERENCES labels(id) ON DELETE CASCADE
        )
    ''')

    # 7. ATTACHMENTS
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS attachments (
            id TEXT PRIMARY KEY,
            card_id TEXT NOT NULL,
            name TEXT,
            url TEXT,
            preview_url TEXT,
            date_uploaded TEXT,
            FOREIGN KEY (card_id) REFERENCES cards(id) ON DELETE CASCADE
        )
    ''')

    # 8. ACTIONS
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS actions (
            id TEXT PRIMARY KEY,
            id_member_creator TEXT,
            type TEXT NOT NULL,
            date TEXT NOT NULL,
            board_id TEXT,
            list_id TEXT,
            card_id TEXT,
            text_data TEXT,
            raw_data TEXT,
            FOREIGN KEY (id_member_creator) REFERENCES members(id),
            FOREIGN KEY (board_id) REFERENCES boards(id) ON DELETE CASCADE,
            FOREIGN KEY (list_id) REFERENCES lists(id) ON DELETE CASCADE,
            FOREIGN KEY (card_id) REFERENCES cards(id) ON DELETE CASCADE
        )
    ''')

def import_trello_json(json_path, db_path):
    print(f"Reading {json_path}...")
    try:
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:
        print(f"Error reading JSON file: {e}")
        return

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    create_schema(cursor)
    
    # 1. Insert Members
    members = data.get('members', [])
    for m in members:
        cursor.execute('''
            INSERT OR REPLACE INTO members (id, username, full_name, initials, avatar_url)
            VALUES (?, ?, ?, ?, ?)
        ''', (m.get('id'), m.get('username'), m.get('fullName'), m.get('initials'), m.get('avatarUrl')))

    # 2. Insert Board
    board_id = data.get('id')
    if board_id:
        cursor.execute('''
            INSERT OR REPLACE INTO boards (
                id, node_id, name, description, closed, url, short_url, 
                date_last_activity, date_last_view, id_member_creator
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            board_id, data.get('nodeId'), data.get('name'), data.get('desc'),
            bool(data.get('closed')), data.get('url'), data.get('shortUrl'),
            data.get('dateLastActivity'), data.get('dateLastView'), data.get('idMemberCreator')
        ))
    
    # 4. Insert Labels
    labels = data.get('labels', [])
    for label in labels:
        cursor.execute('''
            INSERT OR REPLACE INTO labels (id, board_id, name, color)
            VALUES (?, ?, ?, ?)
        ''', (label.get('id'), label.get('idBoard'), label.get('name'), label.get('color')))
        
    # 3. Insert Lists
    lists = data.get('lists', [])
    for lst in lists:
        cursor.execute('''
            INSERT OR REPLACE INTO lists (id, board_id, name, closed, position)
            VALUES (?, ?, ?, ?, ?)
        ''', (lst.get('id'), lst.get('idBoard'), lst.get('name'), bool(lst.get('closed')), lst.get('pos')))
        
    # 5 & 6. Insert Cards and Card Labels
    cards = data.get('cards', [])
    for card in cards:
        card_id = card.get('id')
        cursor.execute('''
            INSERT OR REPLACE INTO cards (
                id, board_id, list_id, name, description, closed, 
                due_date, due_complete, position, short_url
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            card_id, card.get('idBoard'), card.get('idList'), card.get('name'), card.get('desc'),
            bool(card.get('closed')), card.get('due'), bool(card.get('dueComplete')), 
            card.get('pos'), card.get('shortUrl')
        ))
        
        card_labels = card.get('idLabels', [])
        for label_id in card_labels:
            cursor.execute('''
                INSERT OR IGNORE INTO card_labels (card_id, label_id)
                VALUES (?, ?)
            ''', (card_id, label_id))

    # 7 & 8. Insert Actions and Attachments
    actions = data.get('actions', [])
    attachment_count = 0
    for action in actions:
        action_id = action.get('id')
        member_creator_id = action.get('idMemberCreator')
        action_type = action.get('type')
        date = action.get('date')
        
        action_data = action.get('data', {})
        raw_data = json.dumps(action_data)
        
        # Extract related entity IDs safely
        act_board_id = action_data.get('board', {}).get('id')
        act_list_id = action_data.get('list', {}).get('id')
        act_card_id = action_data.get('card', {}).get('id')
        
        text_data = None
        if action_type == 'commentCard':
            text_data = action_data.get('text')
            
        if action_type == 'addAttachmentToCard':
            att = action_data.get('attachment', {})
            if att and act_card_id:
                cursor.execute('''
                    INSERT OR REPLACE INTO attachments (id, card_id, name, url, preview_url, date_uploaded)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (att.get('id'), act_card_id, att.get('name'), att.get('url'), att.get('previewUrl'), date))
                attachment_count += 1
                
        cursor.execute('''
            INSERT OR REPLACE INTO actions (
                id, id_member_creator, type, date, board_id, list_id, card_id, text_data, raw_data
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (action_id, member_creator_id, action_type, date, act_board_id, act_list_id, act_card_id, text_data, raw_data))

    conn.commit()
    conn.close()
    
    print(f"Successfully imported:")
    print(f"- {len(members)} members")
    print(f"- {1 if board_id else 0} board")
    print(f"- {len(lists)} lists")
    print(f"- {len(labels)} labels")
    print(f"- {len(cards)} cards")
    print(f"- {len(actions)} actions")
    print(f"- {attachment_count} attachments")
    print(f"Data saved to {db_path}!")

def main():
    parser = argparse.ArgumentParser(description="Import Trello JSON export to a comprehensive SQLite database.")
    parser.add_argument("input_json", help="Path to the Trello JSON export file.")
    parser.add_argument("-d", "--database", default="trello_data.db", help="Path to the output SQLite database file (default: trello_data.db).")
    
    args = parser.parse_args()
    
    input_path = Path(args.input_json)
    if not input_path.is_file():
        print(f"Error: Input file '{args.input_json}' not found.")
        sys.exit(1)
        
    import_trello_json(args.input_json, args.database)

if __name__ == "__main__":
    main()
