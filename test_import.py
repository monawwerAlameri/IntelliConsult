import sys
sys.path.insert(0, '')
try:
    from app import create_app
    app = create_app()
    print('App created OK')
    with app.test_request_context():
        from flask import url_for
        print(url_for('admin.users'))
        print(url_for('admin.consultations'))
        print(url_for('admin.ai_logs'))
        print(url_for('admin.reports'))
        print(url_for('chat.index'))
        print('All routes OK')
except Exception as e:
    print(f'ERROR: {e}')
    import traceback
    traceback.print_exc()
