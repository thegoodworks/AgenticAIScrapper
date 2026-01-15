from src.storage.sqlite_storage import SQLiteStorage


def main():
    db = SQLiteStorage('data/app.db')
    db.init_tables()
    print('Initialized DB at data/app.db')

if __name__ == '__main__':
    main()
