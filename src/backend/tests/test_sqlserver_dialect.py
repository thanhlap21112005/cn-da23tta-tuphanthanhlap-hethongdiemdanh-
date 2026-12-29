from sqlalchemy.dialects import mssql

from backend.app.repositories import faces


class _SessionSpy:
    def __init__(self):
        self.statement = None

    def scalars(self, statement):
        self.statement = statement
        return ()


def test_trained_faces_query_uses_sql_server_boolean_equality():
    session = _SessionSpy()

    assert faces.trained_faces_for_class(session, "buffalo_l", "class-01") == []

    sql = str(session.statement.compile(dialect=mssql.dialect(), compile_kwargs={"literal_binds": True}))
    assert "sinh_vien.face_registered = 1" in sql
    assert "face_registered IS 1" not in sql
