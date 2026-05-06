import oracledb
def oracle_healthcheck(dsn, user, password):
    try:
        with oracledb.connect(user=user, password=password, dsn=dsn) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1 FROM dual")
                return True
    except Exception as e:
        print("Oracle healthcheck failed:", e)
        return False

print(oracle_healthcheck("localhost:1521/XEPDB1", "system", "oracle"))
