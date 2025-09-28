import grpc
import spannerproxy__pb2
import spannerproxy_pb2_grpc

class SpannerClient:
    def __init__(self, socket_path="/tmp/spannerproxy.sock"):
        channel = grpc.insecure_channel(f'unix://{socket_path}')
        self.stub = spannerproxy_pb2_grpc.SpannerProxyStub(channel)

    def execute_sql(self, sql):
        req = spannerproxy__pb2.ExecuteSqlRequest(sql=sql)
        return self.stub.ExecuteSql(req)
