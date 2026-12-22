from app.validator.sql_validator import SQLValidator

validator = SQLValidator()


ALLOWED_TABLES = {
    "dbt_databricks_hi.gold_text2sql.sales_transaction",
}


def test_valid_query():
    sql = """
        SELECT
        community,
        AVG(deal_price_wan) AS avg_transaction_price
        FROM dbt_databricks_hi.gold_text2sql.sales_transaction
        WHERE city = 'Beijing'
        GROUP BY community
        ORDER BY avg_transaction_price DESC
        LIMIT 10
    """

    result = validator.validate(sql)

    assert result.valid
    assert not result.errors
    assert (
            "dbt_databricks_hi.gold_text2sql.sales_transaction"
            in result.referenced_tables
        )

def test_reject_non_allowlisted_table():
    sql = """
        SELECT community
        FROM another_catalog.some_schema.some_table
        LIMIT 10
    """

    result = validator.validate(sql)

    assert not result.valid
    assert any("not allowlisted" in e for e in result.errors)

def test_reject_select_star():
    sql = """
        SELECT *
        FROM dbt_databricks_hi.gold_text2sql.sales_transaction
        LIMIT 10
    """

    result = validator.validate(sql)

    assert not result.valid
    assert any("SELECT *" in e for e in result.errors)

def test_reject_excessive_limit():
    sql = """
        SELECT community
        FROM dbt_databricks_hi.gold_text2sql.sales_transaction
        LIMIT 100000
    """

    result = validator.validate(sql)

    assert not result.valid
    assert any("exceeds maximum" in e for e in result.errors)

def test_reject_multiple_statements():
    sql = """
        SELECT community
        FROM dbt_databricks_hi.gold_text2sql.sales_transaction
        LIMIT 10;

        DROP TABLE dbt_databricks_hi.gold_text2sql.sales_transaction
    """

    result = validator.validate(sql)

    assert not result.valid

def test_reject_delete():
    sql = """
        DELETE FROM dbt_databricks_hi.gold_text2sql.sales_transaction
    """

    result = validator.validate(sql)

    assert not result.valid


def test_reject_cross_join():
    sql = """
    SELECT
        a.community
    FROM dbt_databricks_hi.gold_text2sql.community_profile a
    CROSS JOIN dbt_databricks_hi.gold_text2sql.community_poi_summary b
    LIMIT 10
    """

    result = validator.validate(sql)

    assert not result.valid
    assert any(
        "CROSS JOIN" in error
        for error in result.errors
    )


def test_reject_join_without_condition():
    sql = """
    SELECT
        a.community
    FROM dbt_databricks_hi.gold_text2sql.community_profile a
    JOIN dbt_databricks_hi.gold_text2sql.community_poi_summary b
    LIMIT 10
    """

    result = validator.validate(sql)

    assert not result.valid
    assert any(
        "ON or USING" in error
        for error in result.errors
    )


def test_reject_join_on_true():
    sql = """
    SELECT
        a.community
    FROM dbt_databricks_hi.gold_text2sql.community_profile a
    JOIN dbt_databricks_hi.gold_text2sql.community_poi_summary b
    ON 1 = 1
    LIMIT 10
    """

    result = validator.validate(sql)

    assert not result.valid
    assert any(
        "direct equality" in error
        for error in result.errors
    )


def test_reject_join_with_or():
    sql = """
    SELECT
        a.community
    FROM dbt_databricks_hi.gold_text2sql.community_profile a
    JOIN dbt_databricks_hi.gold_text2sql.community_poi_summary b
    ON a.community_id = b.community_id
       OR 1 = 1
    LIMIT 10
    """

    result = validator.validate(sql)

    assert not result.valid
    assert any(
        "OR is not allowed" in error
        for error in result.errors
    )


def test_allow_equi_join():
    sql = """
    SELECT
        a.community,
        b.poi_count
    FROM dbt_databricks_hi.gold_text2sql.community_profile a
    JOIN dbt_databricks_hi.gold_text2sql.community_poi_summary b
      ON a.community_id = b.community_id
    LIMIT 10
    """

    result = validator.validate(sql)

    assert result.valid, result.errors


def test_reject_explode():
    sql = """
    SELECT
        EXPLODE(SEQUENCE(1, 100000))
    FROM dbt_databricks_hi.gold_text2sql.community_profile
    LIMIT 10
    """

    result = validator.validate(sql)

    assert not result.valid
    assert any(
        "EXPLODE" in error or "SEQUENCE" in error
        for error in result.errors
    )

if __name__ == "__main__":
    tests = [
        test_valid_query,
        test_reject_non_allowlisted_table,
        test_reject_select_star,
        test_reject_excessive_limit,
        test_reject_multiple_statements,
        test_reject_delete,
        test_reject_cross_join,
        test_reject_join_without_condition,
        test_reject_join_on_true,
        test_reject_join_with_or,
        test_allow_equi_join,
        test_reject_explode,
    ]

for test in tests:
    test()
    print(f"PASS: {test.__name__}")

print("All validator tests passed.")