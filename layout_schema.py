import os


DEFAULT_LAYOUT_COLUMNS = (
    "area",
    "zone",
    "aisle",
    "level",
    "position",
    "status",
    "class",
)


def get_layout_columns():
    raw_columns = os.environ.get(
        "WAREHOUSE_LAYOUT_COLUMNS",
        ",".join(DEFAULT_LAYOUT_COLUMNS),
    )
    columns = tuple(column.strip() for column in raw_columns.split(",") if column.strip())
    if len(columns) != len(DEFAULT_LAYOUT_COLUMNS) or len(set(columns)) != len(columns):
        raise ValueError(
            "WAREHOUSE_LAYOUT_COLUMNS must contain seven unique comma-separated names"
        )
    return columns
