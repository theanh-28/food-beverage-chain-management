from app.db.executor import SqlExecutor

def test_executor_rejects_paths_outside_repository():
    try:
        SqlExecutor().execute_file("../../outside.sql")
    except ValueError:
        pass
    else:
        raise AssertionError("path traversal was accepted")
