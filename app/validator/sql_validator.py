
from dataclasses import dataclass, field
from typing import Iterable
from app.schema.allowlist import ALLOWLIST

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError


@dataclass
class ValidationResult:
    valid: bool
    errors: list[str] = field(default_factory=list)
    referenced_tables: list[str] = field(default_factory=list)
    normalized_sql: str | None = None


class SQLValidator:
    """
    First-stage SQL security validator.

    Rules:
    - Exactly one SQL statement
    - SELECT / UNION queries only
    - Fully qualified table names only
    - All physical tables must be in the allowlist
    - No SELECT *
    - Every query must have a bounded LIMIT
    """

    def __init__(
        self,
        allowed_tables: list[dict] = ALLOWLIST,
        max_limit: int = 1000,
        max_joins=3
    ):
        self.allowed_tables = self.build_allowed_tables(
            allowed_tables
        )
        self.max_limit = max_limit
        self.max_joins = max_joins

    @staticmethod
    def _normalize_table_name(name: str) -> str:
        return ".".join(
            part.strip().strip("`").lower()
            for part in name.split(".")
        )

    @staticmethod
    def build_allowed_tables(allowlist: list[dict]) -> set[str]:
        return {
            ".".join([
                item["catalog"],
                item["schema"],
                item["table"],
            ]).lower()
            for item in allowlist
        }

    @staticmethod
    def _get_table_name(table: exp.Table) -> str:
        """
        Return catalog.schema.table.
        Reject implicit database/catalog resolution.
        """
        catalog = table.catalog
        schema = table.db
        name = table.name

        if not catalog or not schema or not name:
            raise ValueError(
                f"Table must be fully qualified: {table.sql()}"
            )

        return ".".join([catalog, schema, name])

    @staticmethod
    def _is_select_query(tree: exp.Expression) -> bool:
        """
        Allow SELECT and set operations such as UNION.
        Reject other root statement types.
        """
        return isinstance(
            tree,
            (exp.Select, exp.Union, exp.Intersect, exp.Except),
        )

    @staticmethod
    def _get_cte_names(tree: exp.Expression) -> set[str]:
        """
        Collect CTE names so references to CTEs are not
        mistaken for physical tables.
        """
        return {
            cte.alias_or_name.lower()
            for cte in tree.find_all(exp.CTE)
            if cte.alias_or_name
        }

    def _validate_tables(
        self,
        tree: exp.Expression,
        errors: list[str],
    ) -> list[str]:

        referenced_tables = []
        cte_names = self._get_cte_names(tree)

        for table in tree.find_all(exp.Table):

            # Skip references to CTEs.
            if (
                not table.catalog
                and not table.db
                and table.name.lower() in cte_names
            ):
                continue

            try:
                full_name = self._get_table_name(table)
            except ValueError as exc:
                errors.append(str(exc))
                continue

            normalized = self._normalize_table_name(full_name)
            referenced_tables.append(normalized)

            if normalized not in self.allowed_tables:
                errors.append(
                    f"Table is not allowlisted: {full_name}"
                )

        return sorted(set(referenced_tables))

    @staticmethod
    def _validate_no_select_star(
        tree: exp.Expression,
        errors: list[str],
    ) -> None:

        for select in tree.find_all(exp.Select):
            for projection in select.expressions:

                # SELECT *
                if isinstance(projection, exp.Star):
                    errors.append("SELECT * is not allowed.")

                # SELECT t.*
                elif (
                    isinstance(projection, exp.Column)
                    and projection.is_star
                ):
                    errors.append(
                        "Qualified SELECT * is not allowed."
                    )

    def _validate_limit(
        self,
        tree: exp.Expression,
        errors: list[str],
    ) -> None:

        limit = tree.args.get("limit")

        # LIMIT is optional.
        if limit is None:
            return

        limit_value = limit.expression

        if not isinstance(limit_value, exp.Literal):
            errors.append("LIMIT must be a numeric constant.")
            return

        if limit_value.is_string:
            errors.append("LIMIT must be a numeric constant.")
            return

        try:
            value = int(limit_value.this)
        except (TypeError, ValueError):
            errors.append("Invalid LIMIT value.")
            return

        if value <= 0:
            errors.append("LIMIT must be greater than zero.")
        elif value > self.max_limit:
            errors.append(
                f"LIMIT {value} exceeds maximum "
                f"allowed value {self.max_limit}."
            )

    @staticmethod
    def _relation_aliases(relation):
        """
        Get the visible name of a relation.

        Examples:
            table_a a -> {"a"}
            table_b   -> {"table_b"}
            (SELECT ...) sub -> {"sub"}
        """
        if relation is None:
            return set()

        alias = relation.alias_or_name

        if alias:
            return {alias.lower()}

        return set()

    @staticmethod
    def _has_cross_table_equality(
        condition,
        left_aliases,
        right_aliases,
    ):
        """
        Require at least one direct equality:
            left_alias.column = right_alias.column

        Unqualified columns are rejected for this check.
        """
        for equality in condition.find_all(exp.EQ):

            left = equality.this
            right = equality.expression

            if not (
                isinstance(left, exp.Column)
                and isinstance(right, exp.Column)
            ):
                continue

            left_table = left.table.lower()
            right_table = right.table.lower()

            if not left_table or not right_table:
                continue

            if (
                left_table in left_aliases
                and right_table in right_aliases
            ):
                return True

            if (
                right_table in left_aliases
                and left_table in right_aliases
            ):
                return True

        return False


    def _validate_joins(self, tree, errors):

        # Step 1: Reject explicit CROSS JOIN independently
        # of FROM/JOIN clause traversal.
        for join in tree.find_all(exp.Join):
            kind = str(
                join.args.get("kind") or ""
            ).upper()

            if kind == "CROSS":
                errors.append("CROSS JOIN is not allowed.")

        # Step 2: Continue with other JOIN validations
        for select in tree.find_all(exp.Select):

            from_clause = (
                select.args.get("from")
                or select.args.get("from_")
            )

            joins = select.args.get("joins") or []
            if from_clause is None:
                continue

            left_aliases = self._relation_aliases(
                from_clause.this
            )

            if len(joins) > self.max_joins:
                errors.append(
                    f"Too many JOIN operations: {len(joins)}. "
                    f"Maximum allowed is {self.max_joins}."
                )

            for join in joins:

                kind = str(
                    join.args.get("kind") or ""
                ).upper()

                # Already handled above
                if kind == "CROSS":
                    continue

                right_relation = join.this
                right_aliases = self._relation_aliases(
                    right_relation
                )

                method = str(
                    join.args.get("method") or ""
                ).upper()

                if method == "NATURAL":
                    errors.append(
                        "NATURAL JOIN is not allowed."
                    )
                    left_aliases.update(right_aliases)
                    continue

                condition = join.args.get("on")
                using = join.args.get("using")

                # SQLGlot parses JOIN without ON as ON TRUE.
                no_effective_condition = (
                    condition is None
                    or (
                        isinstance(condition, exp.Boolean)
                        and condition.this is True
                    )
                )

                if no_effective_condition and not using:
                    errors.append("JOIN must specify ON or USING.")
                    left_aliases.update(right_aliases)
                    continue

                if condition is not None and any(
                    isinstance(node, exp.Or)
                    for node in condition.walk()
                ):
                    errors.append(
                        "OR is not allowed in JOIN conditions."
                    )
                    left_aliases.update(right_aliases)
                    continue

                if condition is not None:
                    if not self._has_cross_table_equality(
                        condition,
                        left_aliases,
                        right_aliases,
                    ):
                        errors.append(
                            "JOIN condition must contain a direct "
                            "equality between columns from the "
                            "left and right relations."
                        )

                left_aliases.update(right_aliases)


    DANGEROUS_FUNCTIONS = {
        "EXPLODE",
        "POSEXPLODE",
        "INLINE",
        "STACK",
        "UNNEST",
        "VARIANT_EXPLODE",
        "SEQUENCE",
        "RANGE",
        "REFLECT",
        "JAVA_METHOD",
        "CALL_FUNCTION",
    }

    def _validate_dangerous_functions(
        self,
        tree,
        errors,
    ):
        for node in tree.walk():

            if not isinstance(node, exp.Func):
                continue

            function_name = node.sql_name().upper()

            if function_name in self.DANGEROUS_FUNCTIONS:
                errors.append(
                    f"Function {function_name} is not allowed."
                )



    def validate(self, sql: str) -> ValidationResult:

        errors = []

        if not sql or not sql.strip():
            return ValidationResult(
                valid=False,
                errors=["SQL is empty."],
            )

        # Parse SQL using Databricks dialect.
        try:
            statements = sqlglot.parse(
                sql,
                read="databricks",
            )
        except ParseError as exc:
            return ValidationResult(
                valid=False,
                errors=[f"SQL parse error: {exc}"],
            )

        # Reject multiple statements.
        statements = [
            statement
            for statement in statements
            if statement is not None
        ]

        if len(statements) != 1:
            return ValidationResult(
                valid=False,
                errors=["Exactly one SQL statement is allowed."],
            )

        tree = statements[0]

        # Only SELECT-style query roots.
        if not self._is_select_query(tree):
            return ValidationResult(
                valid=False,
                errors=[
                    "Only SELECT queries are allowed."
                ],
            )

        # Table-level authorization.
        referenced_tables = self._validate_tables(
            tree,
            errors,
        )

        self._validate_joins(
            tree,
            errors,
        )

        self._validate_dangerous_functions(
            tree,
            errors,
        )

        # Prevent SELECT *.
        self._validate_no_select_star(
            tree,
            errors,
        )

        # Bound result size.
        self._validate_limit(
            tree,
            errors,
        )

        return ValidationResult(
            valid=len(errors) == 0,
            errors=errors,
            referenced_tables=referenced_tables,
            normalized_sql=(
                tree.sql(dialect="databricks")
                if not errors
                else None
            ),
        )
