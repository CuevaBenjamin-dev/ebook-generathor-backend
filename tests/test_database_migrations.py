from sqlalchemy import create_engine, inspect, text

from app.database import _ensure_ebook_type_column


def test_existing_ebooks_receive_cloud_persistence_columns(tmp_path):
    database_path = tmp_path / "legacy.db"
    test_engine = create_engine(f"sqlite:///{database_path}")
    with test_engine.begin() as connection:
        connection.execute(text("CREATE TABLE ebooks (id VARCHAR PRIMARY KEY, user_topic VARCHAR NOT NULL)"))
        connection.execute(text("INSERT INTO ebooks (id, user_topic) VALUES ('one', 'Tema existente')"))

    _ensure_ebook_type_column(test_engine)

    columns = {column["name"] for column in inspect(test_engine).get_columns("ebooks")}
    indexes = {index["name"] for index in inspect(test_engine).get_indexes("ebooks")}
    with test_engine.connect() as connection:
        ebook_type = connection.execute(text("SELECT ebook_type FROM ebooks WHERE id = 'one'")).scalar_one()
    assert "ebook_type" in columns
    assert "research_json" in columns
    assert "ix_ebooks_ebook_type" in indexes
    assert ebook_type == "standard"
