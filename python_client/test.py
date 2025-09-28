from spanner_client import SpannerClient

client = SpannerClient()
result = client.execute_sql("SELECT 1")
print(result)
