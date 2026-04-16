from app.db import _split_sql_statements


def test_split_sql_statements_strips_comments_and_splits():
    sql = """
    -- header
    CREATE TABLE IF NOT EXISTS a (id INT);
    CREATE TABLE IF NOT EXISTS b (id INT);
    """
    stmts = _split_sql_statements(sql)
    assert len(stmts) == 2
    assert "CREATE TABLE IF NOT EXISTS a" in stmts[0]
    assert "CREATE TABLE IF NOT EXISTS b" in stmts[1]
