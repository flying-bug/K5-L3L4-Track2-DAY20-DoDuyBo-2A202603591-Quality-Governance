from lib.db import STATUSES


def check(rows):
    """Nhận các hàng mẫu trong phạm vi Q03–Q05.
    Trả success boolean của GX Checkpoint.
    Xét cả số tiền sai kiểu và khóa ghép.
    Hai hàng trùng một khóa tạo 1 nhóm lỗi.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch3 s20–s31.
    """
    import great_expectations as gx
    import great_expectations.expectations as gxe
    import pandas as pd

    frame = pd.DataFrame([{
        "order_id": row.get("order_id"), "source_seq": row.get("source_seq"),
        "customer_id": row.get("customer_id"), "status": row.get("status"),
        # Giữ kiểu nguồn như cờ amount_is_integer của Q04: chuỗi hay bool không phải số tiền.
        "amount_is_integer": type(row.get("amount_vnd")) is int,
        "amount_num": row.get("amount_vnd") if type(row.get("amount_vnd")) is int else None,
    } for row in rows])
    context = gx.get_context(mode="ephemeral")
    batch = (context.data_sources.add_pandas("lab").add_dataframe_asset("scope")
             .add_batch_definition_whole_dataframe("all"))
    suite = context.suites.add(gx.ExpectationSuite(name="q03_q05"))
    for expectation in (
        gxe.ExpectColumnValuesToNotBeNull(column="customer_id"),                       # Q03
        gxe.ExpectColumnValuesToNotMatchRegex(column="customer_id", regex=r"^\s*$"),  # Q03
        gxe.ExpectColumnValuesToBeInSet(column="amount_is_integer", value_set=[True]), # Q04
        gxe.ExpectColumnValuesToNotBeNull(column="amount_num"),                        # Q04
        gxe.ExpectColumnValuesToBeBetween(column="amount_num", min_value=0),           # Q04
        gxe.ExpectColumnValuesToNotBeNull(column="status"),                            # Q04
        gxe.ExpectColumnValuesToBeInSet(column="status", value_set=list(STATUSES)),   # Q04
        gxe.ExpectCompoundColumnsToBeUnique(column_list=["order_id", "source_seq"]),   # Q05
    ):
        suite.add_expectation(expectation)
    validation = context.validation_definitions.add(
        gx.ValidationDefinition(name="q03_q05", data=batch, suite=suite))
    checkpoint = context.checkpoints.add(gx.Checkpoint(name="q03_q05", validation_definitions=[validation]))
    return bool(checkpoint.run(batch_parameters={"dataframe": frame}).success)
